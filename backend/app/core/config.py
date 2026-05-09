from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "5G Net Planner API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173,http://0.0.0.0:3000,http://0.0.0.0:5173,http://localhost:8080,http://127.0.0.1:8080,http://localhost:4173,http://127.0.0.1:4173,http://localhost:8000,http://127.0.0.1:8000"

    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    database_url: str = "postgresql+asyncpg://netplanner:netplanner@localhost:5432/netplanner"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_secure: bool = False
    minio_bucket_datasets: str = "datasets"
    minio_bucket_models: str = "model-weights"
    ai_engine_url: str = "http://ai-engine:8001"
    free5gc_mode: str = "auto"
    free5gc_kpi_url: str = "http://free5gc:8000/metrics"
    ueransim_config_url: str = "http://ueransim:8081/config"
    ueransim_control_url: str = "http://ueransim:8081/control"
    free5gc_timeout_seconds: float = 12.0


settings = Settings()
