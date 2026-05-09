from __future__ import annotations

import io
import json
import os
import pickle
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psycopg2
from minio import Minio
from scipy.spatial import cKDTree
from shapely.geometry import Point
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
try:
    from xgboost import XGBRegressor
except Exception:  # pragma: no cover
    XGBRegressor = None  # type: ignore[assignment]

EARTH_RADIUS_M = 6_371_000.0
HYBRID_MODEL_BUCKET = os.getenv("HYBRID_MODEL_BUCKET", "model-weights")
HYBRID_MODEL_PREFIX = os.getenv("HYBRID_MODEL_PREFIX", "hybrid-rsrp")


def _haversine_m(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    lat1r = np.radians(lat1)
    lon1r = np.radians(lon1)
    lat2r = np.radians(lat2)
    lon2r = np.radians(lon2)
    dlat = lat2r - lat1r
    dlon = lon2r - lon1r
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1r) * np.cos(lat2r) * np.sin(dlon / 2.0) ** 2
    c = 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))
    return EARTH_RADIUS_M * c


def _geo_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    pivot = float(df["gps_lon"].median())
    train = df[df["gps_lon"] <= pivot].copy()
    test = df[df["gps_lon"] > pivot].copy()
    if train.empty or test.empty:
        pivot = float(df["gps_lat"].median())
        train = df[df["gps_lat"] <= pivot].copy()
        test = df[df["gps_lat"] > pivot].copy()
    return train, test


def _threshold_stats(values: np.ndarray, thr: float) -> float:
    return float(np.mean(values > thr) * 100.0)


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
        "pct_above_-85": _threshold_stats(y_pred, -85.0),
        "pct_above_-95": _threshold_stats(y_pred, -95.0),
    }


@dataclass
class HybridArtifacts:
    model: Any
    feature_names: list[str]
    means: dict[str, float]
    stds: dict[str, float]
    version: str
    metadata: dict[str, Any]


class HybridCorrector:
    def __init__(self) -> None:
        self._artifacts: HybridArtifacts | None = None

    @property
    def ready(self) -> bool:
        return self._artifacts is not None

    def _normalize(self, frame: pd.DataFrame) -> pd.DataFrame:
        assert self._artifacts is not None
        out = frame.copy()
        for col in self._artifacts.feature_names:
            mu = self._artifacts.means[col]
            sigma = self._artifacts.stds[col]
            out[col] = (out[col].astype(float) - mu) / max(sigma, 1e-6)
        return out

    def predict_residual(self, features: dict[str, np.ndarray]) -> np.ndarray:
        if not self.ready:
            return np.zeros_like(np.asarray(features["physics_predicted_rsrp"], dtype=float))
        assert self._artifacts is not None
        frame = pd.DataFrame({k: np.asarray(v, dtype=float) for k, v in features.items()})
        normalized = self._normalize(frame[self._artifacts.feature_names])
        return self._artifacts.model.predict(normalized.values)

    def correct_rsrp(self, features: dict[str, np.ndarray]) -> np.ndarray:
        physics = np.asarray(features["physics_predicted_rsrp"], dtype=float)
        residual = self.predict_residual(features)
        return physics + residual

    def load_from_bytes(self, payload: bytes) -> None:
        obj = pickle.loads(payload)
        self._artifacts = HybridArtifacts(**obj)

    def load_from_json_model_bytes(self, model_bytes: bytes, metadata: dict[str, Any]) -> None:
        if XGBRegressor is None:
            raise RuntimeError("xgboost is required for hybrid model reload but is not installed")
        feature_names = list(metadata.get("feature_names") or [])
        if not feature_names:
            feature_names = [
                "physics_predicted_rsrp",
                "distance_to_tower",
                "tower_density",
                "frequency_band",
                "building_height_mean",
                "ue_speed",
                "rsrq",
                "snr",
            ]
        means = {name: float((metadata.get("means") or {}).get(name, 0.0)) for name in feature_names}
        stds = {name: float((metadata.get("stds") or {}).get(name, 1.0)) for name in feature_names}
        version = str(metadata.get("version", f"v{int(time.time())}"))

        model = XGBRegressor()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=True) as tmp:
            tmp.write(model_bytes)
            tmp.flush()
            model.load_model(tmp.name)

        self._artifacts = HybridArtifacts(
            model=model,
            feature_names=feature_names,
            means=means,
            stds=stds,
            version=version,
            metadata=metadata,
        )

    def dump_bytes(self) -> bytes:
        assert self._artifacts is not None
        return pickle.dumps(
            {
                "model": self._artifacts.model,
                "feature_names": self._artifacts.feature_names,
                "means": self._artifacts.means,
                "stds": self._artifacts.stds,
                "version": self._artifacts.version,
                "metadata": self._artifacts.metadata,
            }
        )

    def train(
        self,
        dataset_path: str,
        output_dir: str = "artifacts",
        building_height_provider: callable | None = None,
    ) -> dict[str, Any]:
        if XGBRegressor is None:
            raise RuntimeError("xgboost is required for hybrid training but is not installed")
        df = pd.read_csv(dataset_path)
        required = [
            "gps_lat",
            "gps_lon",
            "tower_lat",
            "tower_lon",
            "frequency_band",
            "physics_predicted_rsrp",
            "measured_rsrp",
            "rsrq",
            "snr",
            "ue_speed",
        ]
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ValueError(f"Missing columns for hybrid training: {missing}")

        dist = _haversine_m(df["gps_lat"].values, df["gps_lon"].values, df["tower_lat"].values, df["tower_lon"].values)
        coords = np.column_stack([df["tower_lat"].values, df["tower_lon"].values])
        tree = cKDTree(coords)
        radius_deg = 0.01
        density = np.array([len(tree.query_ball_point(p, r=radius_deg)) for p in coords], dtype=float)

        if building_height_provider is None:
            bld = self._postgis_building_height(df["gps_lat"].values, df["gps_lon"].values)
        else:
            bld = np.array(
                [float(building_height_provider(lat, lon)) for lat, lon in zip(df["gps_lat"].values, df["gps_lon"].values)],
                dtype=float,
            )

        freq = pd.factorize(df["frequency_band"].astype(str))[0].astype(float)
        residual = df["measured_rsrp"].values.astype(float) - df["physics_predicted_rsrp"].values.astype(float)

        frame = pd.DataFrame(
            {
                "physics_predicted_rsrp": df["physics_predicted_rsrp"].values.astype(float),
                "distance_to_tower": dist,
                "tower_density": density,
                "frequency_band": freq,
                "building_height_mean": bld,
                "ue_speed": df["ue_speed"].values.astype(float),
                "rsrq": df["rsrq"].values.astype(float),
                "snr": df["snr"].values.astype(float),
                "residual": residual,
                "measured_rsrp": df["measured_rsrp"].values.astype(float),
                "gps_lat": df["gps_lat"].values.astype(float),
                "gps_lon": df["gps_lon"].values.astype(float),
            }
        )

        train, test = _geo_split(frame)
        feature_names = [
            "physics_predicted_rsrp",
            "distance_to_tower",
            "tower_density",
            "frequency_band",
            "building_height_mean",
            "ue_speed",
            "rsrq",
            "snr",
        ]

        means = {c: float(train[c].mean()) for c in feature_names}
        stds = {c: float(train[c].std(ddof=0) if train[c].std(ddof=0) > 0 else 1.0) for c in feature_names}

        def normalize(src: pd.DataFrame) -> np.ndarray:
            arr = np.column_stack([(src[c].values.astype(float) - means[c]) / max(stds[c], 1e-6) for c in feature_names])
            return arr

        x_train = normalize(train)
        y_train = train["residual"].values.astype(float)
        x_test = normalize(test)
        y_test = test["residual"].values.astype(float)

        model = XGBRegressor(
            n_estimators=800,
            learning_rate=0.05,
            max_depth=5,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="reg:squarederror",
            random_state=20260421,
        )
        model.fit(
            x_train,
            y_train,
            eval_set=[(x_test, y_test)],
            verbose=False,
        )

        physics_test = test["physics_predicted_rsrp"].values.astype(float)
        measured_test = test["measured_rsrp"].values.astype(float)
        pred_residual = model.predict(x_test)
        corrected = physics_test + pred_residual
        physics_metrics = _metrics(measured_test, physics_test)
        hybrid_metrics = _metrics(measured_test, corrected)

        version = f"v{int(time.time())}"
        metadata = {
            "train_size": int(len(train)),
            "test_size": int(len(test)),
            "physics_metrics": physics_metrics,
            "hybrid_metrics": hybrid_metrics,
        }
        self._artifacts = HybridArtifacts(
            model=model,
            feature_names=feature_names,
            means=means,
            stds=stds,
            version=version,
            metadata=metadata,
        )

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"hybrid_metrics_{version}.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        self._save_plots(out, version, measured_test, physics_test, corrected, pred_residual, test)
        return metadata

    def _postgis_building_height(self, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
        db_url = os.getenv("DATABASE_URL", "")
        if not db_url:
            return np.zeros(len(lats), dtype=float)
        try:
            conn = psycopg2.connect(db_url)
        except Exception:
            return np.zeros(len(lats), dtype=float)

        values: list[float] = []
        try:
            with conn, conn.cursor() as cur:
                for lat, lon in zip(lats, lons):
                    cur.execute(
                        """
                        SELECT COALESCE(AVG(height_m), 0)
                        FROM buildings
                        WHERE ST_DWithin(
                          geom::geography,
                          ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography,
                          100
                        )
                        """,
                        (float(lon), float(lat)),
                    )
                    row = cur.fetchone()
                    values.append(float(row[0] if row and row[0] is not None else 0.0))
        except Exception:
            return np.zeros(len(lats), dtype=float)
        finally:
            conn.close()
        return np.asarray(values, dtype=float)

    def _save_plots(
        self,
        out: Path,
        version: str,
        measured: np.ndarray,
        physics: np.ndarray,
        corrected: np.ndarray,
        residual_pred: np.ndarray,
        test_frame: pd.DataFrame,
    ) -> None:
        fig = plt.figure(figsize=(6, 5))
        plt.scatter(measured, corrected, s=8, alpha=0.5, label="hybrid")
        plt.scatter(measured, physics, s=8, alpha=0.5, label="physics")
        plt.xlabel("Actual RSRP")
        plt.ylabel("Predicted RSRP")
        plt.legend()
        fig.tight_layout()
        fig.savefig(out / f"scatter_{version}.png", dpi=140)
        plt.close(fig)

        fig = plt.figure(figsize=(6, 4))
        plt.hist(measured - corrected, bins=40, alpha=0.8)
        plt.xlabel("Residual (actual - corrected)")
        fig.tight_layout()
        fig.savefig(out / f"residual_hist_{version}.png", dpi=140)
        plt.close(fig)

        fig = plt.figure(figsize=(7, 5))
        spatial_err = np.abs(measured - corrected)
        plt.scatter(test_frame["gps_lon"], test_frame["gps_lat"], c=spatial_err, s=8, cmap="inferno")
        plt.colorbar(label="|error| dB")
        plt.xlabel("Lon")
        plt.ylabel("Lat")
        fig.tight_layout()
        fig.savefig(out / f"spatial_error_{version}.png", dpi=140)
        plt.close(fig)

        assert self._artifacts is not None
        imp = self._artifacts.model.feature_importances_
        fig = plt.figure(figsize=(7, 4))
        plt.bar(self._artifacts.feature_names, imp)
        plt.xticks(rotation=30, ha="right")
        plt.ylabel("Importance")
        fig.tight_layout()
        fig.savefig(out / f"feature_importance_{version}.png", dpi=140)
        plt.close(fig)

    def save_to_minio(self, client: Minio) -> str:
        if not self.ready:
            raise RuntimeError("Hybrid model is not trained or loaded")
        assert self._artifacts is not None
        if not client.bucket_exists(HYBRID_MODEL_BUCKET):
            client.make_bucket(HYBRID_MODEL_BUCKET)
        name = f"{HYBRID_MODEL_PREFIX}/{self._artifacts.version}.pkl"
        payload = self.dump_bytes()
        client.put_object(
            HYBRID_MODEL_BUCKET,
            name,
            io.BytesIO(payload),
            length=len(payload),
            content_type="application/octet-stream",
        )
        return name

    def load_latest_from_minio(self, client: Minio) -> bool:
        if not client.bucket_exists(HYBRID_MODEL_BUCKET):
            return False
        objs = list(client.list_objects(HYBRID_MODEL_BUCKET, prefix=f"{HYBRID_MODEL_PREFIX}/", recursive=True))
        if not objs:
            return False
        latest = sorted(objs, key=lambda x: x.last_modified or 0)[-1]
        resp = client.get_object(HYBRID_MODEL_BUCKET, latest.object_name)
        data = resp.read()
        resp.close()
        resp.release_conn()
        self.load_from_bytes(data)
        return True

    def load_json_from_minio(
        self,
        client: Minio,
        model_object_name: str,
        metadata_object_name: str | None = None,
    ) -> bool:
        if not client.bucket_exists(HYBRID_MODEL_BUCKET):
            return False

        model_resp = client.get_object(HYBRID_MODEL_BUCKET, model_object_name)
        try:
            model_bytes = model_resp.read()
        finally:
            model_resp.close()
            model_resp.release_conn()

        metadata: dict[str, Any] = {}
        if metadata_object_name:
            try:
                meta_resp = client.get_object(HYBRID_MODEL_BUCKET, metadata_object_name)
                try:
                    metadata = json.loads(meta_resp.read().decode("utf-8"))
                finally:
                    meta_resp.close()
                    meta_resp.release_conn()
            except Exception:
                metadata = {}

        self.load_from_json_model_bytes(model_bytes, metadata)
        return True


hybrid_corrector = HybridCorrector()
