from sqlalchemy import Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDTimestampMixin


class TrainingRun(Base, UUIDTimestampMixin):
    __tablename__ = "training_runs"

    model_name: Mapped[str] = mapped_column(String(64), nullable=False, default="hybrid_xgboost")
    train_size: Mapped[int] = mapped_column(Integer, nullable=False)
    test_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    r2: Mapped[float] = mapped_column(Float, nullable=False)
    model_object_name: Mapped[str] = mapped_column(String(512), nullable=False)
