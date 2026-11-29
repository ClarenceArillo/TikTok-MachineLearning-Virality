"""Versioned experiment configuration."""
from dataclasses import asdict, dataclass
from pathlib import Path
import json


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Config:
    dataset: str = "dataset/train-00000-of-00010.parquet"
    output: str = "outputs/run"
    model: str = "models/virality.joblib"
    validation_start: str = "2025-05-01T00:00:00Z"
    test_start: str = "2025-06-01T00:00:00Z"
    percentile: float = 0.95
    minimum_cohort: int = 1000
    seed: int = 42
    max_training_rows: int | None = None
    training_threads: int = 4

    def __post_init__(self):
        if not 0.5 < self.percentile < 1:
            raise ValueError("percentile must be between 0.5 and 1")
        if self.minimum_cohort < 20:
            raise ValueError("minimum_cohort must be at least 20")
        if self.max_training_rows is not None and self.max_training_rows < 100:
            raise ValueError("max_training_rows must be at least 100")
        if not 1 <= self.training_threads <= 32:
            raise ValueError("training_threads must be between 1 and 32")

    @classmethod
    def load(cls, path=None):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8"))) if path else cls()

    def to_dict(self):
        return asdict(self)


def resolve(path):
    candidate = Path(path)
    return candidate if candidate.is_absolute() else ROOT / candidate
