from __future__ import annotations

import argparse
import csv
from pathlib import Path
from statistics import mean, median
from typing import Any

import httpx
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.calibration_profile import CalibrationProfile
from app.models.dataset import Dataset

SOURCES = {
    "opencellid": {
        "url": "https://opencellid.org/downloads.php",
        "type": "antenna-locations",
    },
    "5gkpi": {
        "url": "https://www.kaggle.com/datasets",
        "type": "kpi-measurements",
    },
    "traffic": {
        "url": "https://zenodo.org/records/5g-traffic",
        "type": "traffic-patterns",
    },
}


def _sync_db_url() -> str:
    return settings.database_url.replace("+asyncpg", "+psycopg2")


def _read_csv_rows(path: Path, limit: int = 20000) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8", newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        rows = []
        for idx, row in enumerate(reader):
            rows.append(row)
            if idx + 1 >= limit:
                break
        return rows


def _calibrate_from_rows(source: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        return {"sample_count": 0}
    if source == "5gkpi":
        rsrp_vals = [float(r[col]) for r in rows for col in r.keys() if col.lower() == "rsrp" and r.get(col)]
        sinr_vals = [float(r[col]) for r in rows for col in r.keys() if col.lower() == "sinr" and r.get(col)]
        return {
            "sample_count": len(rows),
            "median_rsrp": median(rsrp_vals) if rsrp_vals else None,
            "avg_sinr": mean(sinr_vals) if sinr_vals else None,
            "recommended_pathloss_offset_db": float(
                np.clip((((median(rsrp_vals) + 90.0) if rsrp_vals else 0.0) * -0.05), -8.0, 8.0)
            ),
        }
    if source == "traffic":
        density = [
            float(r[col])
            for r in rows
            for col in r.keys()
            if col.lower() in {"traffic", "traffic_density", "load"} and r.get(col)
        ]
        avg_density = mean(density) if density else 0.5
        return {
            "sample_count": len(rows),
            "avg_density": avg_density,
            "recommended_interference_scale": float(np.clip(0.8 + avg_density * 0.4, 0.6, 1.8)),
            "recommended_mobility_speed_factor": float(np.clip(0.9 + avg_density * 0.3, 0.5, 1.7)),
        }
    lat_vals = [float(r[col]) for r in rows for col in r.keys() if col.lower() in {"lat", "latitude"} and r.get(col)]
    lon_vals = [float(r[col]) for r in rows for col in r.keys() if col.lower() in {"lon", "longitude"} and r.get(col)]
    return {
        "sample_count": len(rows),
        "lat_bounds": [min(lat_vals), max(lat_vals)] if lat_vals else None,
        "lon_bounds": [min(lon_vals), max(lon_vals)] if lon_vals else None,
    }


def ingest_dataset(source: str, file_path: str | None) -> None:
    source_key = source.lower()
    if source_key not in SOURCES:
        raise ValueError(f"Unsupported source '{source}'. Supported: {', '.join(SOURCES)}")

    rows: list[dict[str, Any]] = []
    if file_path:
        rows = _read_csv_rows(Path(file_path))
    else:
        # Lightweight mode: validate source accessibility
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(SOURCES[source_key]["url"])
            resp.raise_for_status()

    calibration = _calibrate_from_rows(source_key, rows)
    with Session(create_engine(_sync_db_url(), future=True)) as session:
        dataset = Dataset(
            name=source_key,
            source_url=SOURCES[source_key]["url"],
            type=SOURCES[source_key]["type"],
        )
        session.add(dataset)
        params = {
            "pathloss_offset_db": float(calibration.get("recommended_pathloss_offset_db", 0.0) or 0.0),
            "interference_scale": float(calibration.get("recommended_interference_scale", 1.0) or 1.0),
            "mobility_speed_factor": float(calibration.get("recommended_mobility_speed_factor", 1.0) or 1.0),
        }
        session.add(
            CalibrationProfile(
                project_id=None,
                scenario_name=None,
                source=f"dataset:{source_key}",
                parameters=params,
                error_metrics={"sample_count": int(calibration.get("sample_count", 0))},
                active=True,
            )
        )
        session.commit()

    print(f"Ingested source={source_key}")
    print(f"Calibration summary={calibration}")


def main() -> None:
    parser = argparse.ArgumentParser(description="5G Net Planner management CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Ingest external datasets")
    ingest.add_argument("--source", required=True, help="Dataset source name")
    ingest.add_argument("--file", required=False, help="Optional local CSV file path")

    args = parser.parse_args()
    if args.command == "ingest":
        ingest_dataset(args.source, args.file)


if __name__ == "__main__":
    main()
