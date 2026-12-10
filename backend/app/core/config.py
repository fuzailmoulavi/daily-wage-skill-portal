"""Application settings loaded from environment variables with sensible MVP defaults."""

from dataclasses import dataclass
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = BASE_DIR / "mini_portal.db"


def _parse_csv(raw_value: str) -> list[str]:
    """Split a comma-separated configuration string into stripped non-empty items."""
    return [item.strip() for item in raw_value.split(",") if item.strip()]


@dataclass(frozen=True)
class MatchingWeights:
    """Weights for the explainable linear matching score formula."""

    skill: float = float(os.getenv("WEIGHT_SKILL", "0.35"))
    location: float = float(os.getenv("WEIGHT_LOCATION", "0.25"))
    availability: float = float(os.getenv("WEIGHT_AVAILABILITY", "0.20"))
    experience: float = float(os.getenv("WEIGHT_EXPERIENCE", "0.10"))
    wage: float = float(os.getenv("WEIGHT_WAGE", "0.10"))


@dataclass(frozen=True)
class Settings:
    """Runtime settings for database, API, CORS, and matching engine."""

    app_name: str = os.getenv("APP_NAME", "Local Job & Skill Matching Portal")
    api_v1_prefix: str = os.getenv("API_V1_PREFIX", "/api/v1")
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}",
    )
    cors_origins: tuple[str, ...] = tuple(
        _parse_csv(
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            )
        )
    )
    matching_weights: MatchingWeights = MatchingWeights()

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database backend is SQLite."""
        return self.database_url.startswith("sqlite")


settings = Settings()
