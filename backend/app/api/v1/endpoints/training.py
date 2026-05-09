from __future__ import annotations

import json
import tempfile
import time
from typing import Any

import httpx
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from minio import Minio
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
try:
    from xgboost import XGBRegressor
except Exception:  # pragma: no cover
    XGBRegressor = None  # type: ignore[assignment]

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db_session
from app.models.rf_measurement import RFMeasurement
from app.models.training_run import TrainingRun
from app.models.user import User

router = APIRouter()

_FEATURES = [
    "physics_predicted_rsrp",
    "distance_to_tower",
    "tower_density",
    "frequency_band",
    "building_height_mean",
    "ue_speed",
    "rsrq",
    "snr",
]


def _minio_client() -> Minio:
    return Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=settings.minio_secure,
    )


def _encode_band(value: str) -> float:
    mapping = {"n1": 1.0, "n3": 2.0, "n28": 3.0, "n78": 4.0, "n258": 5.0, "n260": 6.0}
    return mapping.get(str(value).lower(), 4.0)


@router.post("/hybrid")
async def train_hybrid_model(
    _current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    if XGBRegressor is None:
        raise HTTPException(status_code=503, detail="xgboost is not installed on backend runtime")
    rows = (
        (
            await session.execute(
                select(
                    RFMeasurement.physics_predicted_rsrp,
                    RFMeasurement.distance_to_tower,
                    RFMeasurement.tower_density,
                    RFMeasurement.frequency_band,
                    RFMeasurement.building_height_mean,
                    RFMeasurement.ue_speed,
                    RFMeasurement.rsrq,
                    RFMeasurement.snr,
                    RFMeasurement.residual,
                ).where(RFMeasurement.residual.is_not(None))
            )
        )
        .all()
    )

    if len(rows) < 100:
        raise HTTPException(status_code=422, detail="Not enough enriched RF measurements to train hybrid model")

    x = np.asarray(
        [
            [
                float(item[0] or 0.0),
                float(item[1] or 0.0),
                float(item[2] or 0.0),
                float(_encode_band(item[3] or "n78")),
                float(item[4] or 0.0),
                float(item[5] or 0.0),
                float(item[6] or -14.0),
                float(item[7] or 5.0),
            ]
            for item in rows
        ],
        dtype=float,
    )
    y = np.asarray([float(item[8] or 0.0) for item in rows], dtype=float)

    idx = np.arange(len(y))
    np.random.default_rng(20260423).shuffle(idx)
    split = int(len(idx) * 0.8)
    train_idx = idx[:split]
    test_idx = idx[split:]

    x_train, y_train = x[train_idx], y[train_idx]
    x_test, y_test = x[test_idx], y[test_idx]

    model = XGBRegressor(
        n_estimators=700,
        learning_rate=0.05,
        max_depth=5,
        subsample=0.9,
        colsample_bytree=0.9,
        objective="reg:squarederror",
        random_state=20260423,
    )
    model.fit(x_train, y_train, eval_set=[(x_test, y_test)], verbose=False)

    pred = model.predict(x_test)
    mae = float(mean_absolute_error(y_test, pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, pred)))
    r2 = float(r2_score(y_test, pred))

    ts = int(time.time())
    object_name = f"hybrid_v{ts}.json"
    metadata_name = f"hybrid_v{ts}.meta.json"

    with tempfile.NamedTemporaryFile(suffix=".json", delete=True) as tmp:
        model.save_model(tmp.name)
        tmp.seek(0)
        payload = tmp.read()

    metadata = {
        "feature_names": _FEATURES,
        "means": {name: float(np.mean(x_train[:, i])) for i, name in enumerate(_FEATURES)},
        "stds": {name: float(max(np.std(x_train[:, i]), 1e-6)) for i, name in enumerate(_FEATURES)},
        "version": f"v{ts}",
    }
    metadata_bytes = json.dumps(metadata).encode("utf-8")

    client = _minio_client()
    if not client.bucket_exists(settings.minio_bucket_models):
        client.make_bucket(settings.minio_bucket_models)

    from io import BytesIO

    client.put_object(
        settings.minio_bucket_models,
        object_name,
        BytesIO(payload),
        len(payload),
        content_type="application/json",
    )
    client.put_object(
        settings.minio_bucket_models,
        metadata_name,
        BytesIO(metadata_bytes),
        len(metadata_bytes),
        content_type="application/json",
    )

    run = TrainingRun(
        model_name="hybrid_xgboost",
        train_size=int(x_train.shape[0]),
        test_size=int(x_test.shape[0]),
        mae=mae,
        rmse=rmse,
        r2=r2,
        model_object_name=f"{settings.minio_bucket_models}/{object_name}",
    )
    session.add(run)
    await session.commit()

    try:
        async with httpx.AsyncClient(timeout=45.0) as http:
            await http.post(
                f"{settings.ai_engine_url}/internal/model/reload",
                json={
                    "bucket": settings.minio_bucket_models,
                    "object_name": object_name,
                    "metadata_object_name": metadata_name,
                },
            )
    except Exception:
        pass

    return {
        "status": "ok",
        "metrics": {
            "mae": mae,
            "rmse": rmse,
            "r2": r2,
            "train_size": int(x_train.shape[0]),
            "test_size": int(x_test.shape[0]),
        },
        "model_object": f"{settings.minio_bucket_models}/{object_name}",
    }
