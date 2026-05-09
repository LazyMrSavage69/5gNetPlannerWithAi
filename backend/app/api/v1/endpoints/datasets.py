from __future__ import annotations

import csv
import gzip
import io
import json
import math
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db_session
from app.models.dataset import Dataset
from app.models.rf_measurement import RFMeasurement
from app.models.user import User

router = APIRouter()


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _to_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _safe_band(raw: str | None) -> str:
    if not raw:
        return "n78"
    band = str(raw).strip().lower()
    allowed = {"n1", "n3", "n28", "n78", "n258", "n260"}
    return band if band in allowed else "n78"


def _freq_ghz_from_band(band: str) -> float:
    return {
        "n1": 2.1,
        "n3": 1.8,
        "n28": 0.7,
        "n78": 3.5,
        "n258": 26.0,
        "n260": 39.0,
    }.get(band.lower(), 3.5)


def _uma_rsrp_prediction(distance_m: float, freq_ghz: float, tx_power_dbm: float = 46.0, antenna_gain_dbi: float = 15.0) -> float:
    d3d = max(float(distance_m), 10.0)
    pathloss_db = 32.4 + (21.0 * math.log10(d3d)) + (20.0 * math.log10(max(freq_ghz, 0.1)))
    return tx_power_dbm + antenna_gain_dbi - 2.0 - pathloss_db


def _open_csv_stream(upload: UploadFile) -> tuple[io.TextIOBase, bool]:
    upload.file.seek(0)
    is_gz = (upload.filename or "").endswith(".gz")
    if is_gz:
        gz = gzip.GzipFile(fileobj=upload.file, mode="rb")
        return io.TextIOWrapper(gz, encoding="utf-8", newline=""), True
    return io.TextIOWrapper(upload.file, encoding="utf-8", newline=""), False


async def _create_dataset(session: AsyncSession, name: str, source_url: str, kind: str) -> Dataset:
    row = Dataset(name=name, source_url=source_url, type=kind)
    session.add(row)
    await session.flush()
    return row


async def _enrich_measurements(session: AsyncSession, dataset_id: uuid.UUID) -> tuple[int, int]:
    await session.execute(
        text(
            """
            UPDATE rf_measurements m
            SET distance_to_tower = ST_DistanceSphere(
                ST_SetSRID(ST_MakePoint(m.gps_lon, m.gps_lat), 4326),
                ST_SetSRID(ST_MakePoint(m.tower_lon, m.tower_lat), 4326)
            )
            WHERE m.dataset_id = :dataset_id
            """
        ),
        {"dataset_id": dataset_id},
    )

    await session.execute(
        text(
            """
            UPDATE rf_measurements m
            SET tower_density = sub.cnt
            FROM (
                SELECT a.id, COUNT(b.id)::float AS cnt
                FROM rf_measurements a
                LEFT JOIN rf_measurements b
                  ON ST_DWithin(
                       ST_SetSRID(ST_MakePoint(a.tower_lon, a.tower_lat), 4326)::geography,
                       ST_SetSRID(ST_MakePoint(b.tower_lon, b.tower_lat), 4326)::geography,
                       1000
                  )
                WHERE a.dataset_id = :dataset_id
                GROUP BY a.id
            ) sub
            WHERE m.id = sub.id
            """
        ),
        {"dataset_id": dataset_id},
    )

    try:
        await session.execute(
            text(
                """
                UPDATE rf_measurements m
                SET building_height_mean = b.avg_h
                FROM (
                    SELECT a.id, COALESCE(AVG(bl.height_m), 0)::float AS avg_h
                    FROM rf_measurements a
                    LEFT JOIN buildings bl
                      ON ST_DWithin(
                           bl.geom::geography,
                           ST_SetSRID(ST_MakePoint(a.gps_lon, a.gps_lat), 4326)::geography,
                           100
                      )
                    WHERE a.dataset_id = :dataset_id
                    GROUP BY a.id
                ) b
                WHERE m.id = b.id
                """
            ),
            {"dataset_id": dataset_id},
        )
    except Exception:
        await session.execute(
            text(
                """
                UPDATE rf_measurements
                SET building_height_mean = COALESCE(building_height_mean, 0)
                WHERE dataset_id = :dataset_id
                """
            ),
            {"dataset_id": dataset_id},
        )

    rows = (
        (
            await session.execute(
                select(
                    RFMeasurement.id,
                    RFMeasurement.distance_to_tower,
                    RFMeasurement.frequency_band,
                    RFMeasurement.measured_rsrp,
                ).where(RFMeasurement.dataset_id == dataset_id)
            )
        )
        .all()
    )

    enriched = 0
    updates = []
    for item in rows:
        freq = _freq_ghz_from_band(item[2] or "n78")
        predicted = _uma_rsrp_prediction(_to_float(item[1], 10.0), freq)
        residual = _to_float(item[3]) - predicted
        updates.append(
            {
                "id": item[0],
                "physics_predicted_rsrp": float(predicted),
                "residual": float(residual),
            }
        )
        enriched += 1

    for row in updates:
        await session.execute(
            update(RFMeasurement)
            .where(RFMeasurement.id == row["id"])
            .values(
                physics_predicted_rsrp=row["physics_predicted_rsrp"],
                residual=row["residual"],
            )
        )

    return len(rows), enriched


@router.post("/ingest/opencellid")
async def ingest_opencellid(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _ = current_user
    if not (file.filename or "").endswith((".csv", ".csv.gz")):
        raise HTTPException(status_code=400, detail="Upload must be .csv or .csv.gz")

    dataset = await _create_dataset(
        session,
        name=f"OpenCelliD NR {datetime.now(timezone.utc).isoformat()}",
        source_url="https://opencellid.org/downloads.php",
        kind="opencellid",
    )

    stream, _is_gz = _open_csv_stream(file)
    reader = csv.DictReader(stream)

    accepted = 0
    skipped = 0
    batch: list[dict[str, Any]] = []
    for row in reader:
        radio = str(row.get("radio", "")).strip().upper()
        if radio != "NR":
            skipped += 1
            continue

        lat = _to_float(row.get("lat"), 999.0)
        lon = _to_float(row.get("lon"), 999.0)
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            skipped += 1
            continue

        measured = _to_float(row.get("averageSignal"), -140.0)
        batch.append(
            {
                "dataset_id": dataset.id,
                "source_type": "opencellid",
                "radio": "NR",
                "mcc": _to_int(row.get("mcc")),
                "mnc": _to_int(row.get("net") or row.get("mnc")),
                "tac_lac": _to_int(row.get("area") or row.get("tac") or row.get("lac")),
                "cell_id": str(row.get("cell") or row.get("cellid") or "").strip() or None,
                "frequency_band": "n78",
                "gps_lat": lat,
                "gps_lon": lon,
                "tower_lat": lat,
                "tower_lon": lon,
                "measured_rsrp": measured,
                "rsrq": -14.0,
                "snr": 5.0,
                "ue_speed": 0.0,
            }
        )
        accepted += 1

        if len(batch) >= 5000:
            await session.execute(insert(RFMeasurement), batch)
            await session.flush()
            batch.clear()

    if batch:
        await session.execute(insert(RFMeasurement), batch)
        await session.flush()

    total_rows, enriched_rows = await _enrich_measurements(session, dataset.id)
    await session.commit()

    return {
        "status": "ok",
        "dataset_id": str(dataset.id),
        "accepted_rows": accepted,
        "skipped_rows": skipped,
        "enriched_rows": enriched_rows,
        "total_dataset_rows": total_rows,
    }


@router.post("/ingest/drivetest")
async def ingest_drive_test(
    file: UploadFile = File(...),
    column_mapping: str = Form(...),
    default_frequency_band: str = Form(default="n78"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    _ = current_user
    mapping = json.loads(column_mapping)
    required = [
        "gps_lat",
        "gps_lon",
        "tower_lat",
        "tower_lon",
        "measured_rsrp",
        "rsrq",
        "snr",
        "ue_speed",
        "frequency_band",
    ]
    missing = [key for key in required if key not in mapping]
    if missing:
        raise HTTPException(status_code=422, detail=f"Missing mapping keys: {missing}")

    dataset = await _create_dataset(
        session,
        name=f"DriveTest {datetime.now(timezone.utc).isoformat()}",
        source_url="uploaded://drivetest",
        kind="drivetest",
    )

    stream, _is_gz = _open_csv_stream(file)
    reader = csv.DictReader(stream)

    accepted = 0
    skipped = 0
    batch: list[dict[str, Any]] = []
    for row in reader:
        gps_lat = _to_float(row.get(mapping["gps_lat"]), 999.0)
        gps_lon = _to_float(row.get(mapping["gps_lon"]), 999.0)
        tower_lat = _to_float(row.get(mapping["tower_lat"]), 999.0)
        tower_lon = _to_float(row.get(mapping["tower_lon"]), 999.0)

        if not (
            -90.0 <= gps_lat <= 90.0
            and -180.0 <= gps_lon <= 180.0
            and -90.0 <= tower_lat <= 90.0
            and -180.0 <= tower_lon <= 180.0
        ):
            skipped += 1
            continue

        batch.append(
            {
                "dataset_id": dataset.id,
                "source_type": "drivetest",
                "radio": "NR",
                "mcc": None,
                "mnc": None,
                "tac_lac": None,
                "cell_id": None,
                "frequency_band": _safe_band(row.get(mapping["frequency_band"]) or default_frequency_band),
                "gps_lat": gps_lat,
                "gps_lon": gps_lon,
                "tower_lat": tower_lat,
                "tower_lon": tower_lon,
                "measured_rsrp": _to_float(row.get(mapping["measured_rsrp"]), -120.0),
                "rsrq": _to_float(row.get(mapping["rsrq"]), -14.0),
                "snr": _to_float(row.get(mapping["snr"]), 5.0),
                "ue_speed": _to_float(row.get(mapping["ue_speed"]), 0.0),
            }
        )
        accepted += 1

        if len(batch) >= 5000:
            await session.execute(insert(RFMeasurement), batch)
            await session.flush()
            batch.clear()

    if batch:
        await session.execute(insert(RFMeasurement), batch)
        await session.flush()

    total_rows, enriched_rows = await _enrich_measurements(session, dataset.id)
    await session.commit()

    return {
        "status": "ok",
        "dataset_id": str(dataset.id),
        "accepted_rows": accepted,
        "skipped_rows": skipped,
        "enriched_rows": enriched_rows,
        "total_dataset_rows": total_rows,
    }
