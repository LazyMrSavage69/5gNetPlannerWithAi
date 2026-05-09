from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.main import app
from app.models.user import User


@dataclass
class FakeResult:
    scalar_value: object | None = None
    rows: list | None = None
    first_value: object | None = None

    def scalar_one_or_none(self):
        return self.scalar_value

    def all(self):
        return self.rows or []

    def first(self):
        return self.first_value


class FakeSession:
    def __init__(self, results: list[FakeResult]):
        self._results = results

    async def execute(self, *_args, **_kwargs):
        return self._results.pop(0)


def _override_user():
    return User(id=uuid.uuid4(), email="test@example.com", hashed_password="hash")


def test_compute_coverage_returns_task_id(monkeypatch):
    async def override_db():
        yield FakeSession(
            [
                FakeResult(scalar_value=uuid.uuid4()),
            ]
        )

    class DummyTask:
        id = "task-123"

    class DummyTaskLauncher:
        @staticmethod
        def delay(_project_id, _plan_ids):
            return DummyTask()

    monkeypatch.setattr("app.api.v1.endpoints.coverage.compute_coverage_task", DummyTaskLauncher)
    app.dependency_overrides[get_current_user] = _override_user
    app.dependency_overrides[get_db_session] = override_db

    with TestClient(app) as client:
        response = client.post(f"/api/v1/coverage/compute/{uuid.uuid4()}", json=[str(uuid.uuid4())])
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "queued"

    app.dependency_overrides.clear()


def test_coverage_status_has_valid_status(monkeypatch):
    class DummyAsyncResult:
        def __init__(self, *_args, **_kwargs):
            self.status = "SUCCESS"
            self.result = {"avg_sinr_db": 12.3}

        def successful(self):
            return True

        def failed(self):
            return False

    monkeypatch.setattr("app.api.v1.endpoints.coverage.AsyncResult", DummyAsyncResult)
    app.dependency_overrides[get_current_user] = _override_user

    with TestClient(app) as client:
        response = client.get("/api/v1/coverage/status/task-123")
    assert response.status_code == 200
    assert response.json()["status"] in {"PENDING", "PROGRESS", "SUCCESS", "FAILURE"}

    app.dependency_overrides.clear()


def test_heatmap_response_shape():
    geojson = json.dumps({"type": "MultiPoint", "coordinates": [[2.34, 48.85], [2.35, 48.86]]})

    async def override_db():
        yield FakeSession(
            [
                FakeResult(scalar_value=uuid.uuid4()),
                FakeResult(first_value=(geojson, [-80.0, -90.0])),
            ]
        )

    app.dependency_overrides[get_current_user] = _override_user
    app.dependency_overrides[get_db_session] = override_db

    with TestClient(app) as client:
        response = client.get(f"/api/v1/coverage/heatmap/{uuid.uuid4()}?metric=RSRP")
    assert response.status_code == 200
    body = response.json()
    assert body["metric"] == "RSRP"
    assert isinstance(body["points"], list)
    assert isinstance(body["values"], list)
    assert "stats" in body

    app.dependency_overrides.clear()
