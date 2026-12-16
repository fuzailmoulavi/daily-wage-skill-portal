"""Application settings loaded from environment variables with Slide 10 & 12 defaults."""

from dataclasses import dataclass
import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = BASE_DIR / "mini_portal.db"


def _parse_csv(raw_value: str) -> list[str]:
    """Split a comma-separated configuration string into stripped non-empty items."""
    return [item.strip() for item in raw_value.split(",") if item.strip()]


@dataclass(frozen=True)
class DailyWageWeights:
    """Slide 10 default weights for daily-wage matching (sum = 1.00)."""

    skill: float = float(os.getenv("WEIGHT_SKILL", "0.35"))
    distance: float = float(os.getenv("WEIGHT_DISTANCE", "0.20"))
    wage: float = float(os.getenv("WEIGHT_WAGE", "0.20"))
    experience: float = float(os.getenv("WEIGHT_EXPERIENCE", "0.15"))
    availability: float = float(os.getenv("WEIGHT_AVAILABILITY", "0.10"))


@dataclass(frozen=True)
class ProfessionalWeights:
    """Slide 12 default weights for professional project matching (sum = 1.00)."""

    qualification: float = 0.25
    specialization: float = 0.25
    experience: float = 0.20
    portfolio: float = 0.15
    location: float = 0.05
    fee: float = 0.05
    availability: float = 0.05


@dataclass(frozen=True)
class Settings:
    """Runtime settings for database, JWT auth, CORS, rate limits, and matching."""

    app_name: str = os.getenv("APP_NAME", "Local Worker — Skill-Matching Portal")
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
    jwt_secret_key: str = os.getenv(
        "JWT_SECRET_KEY",
        "local-worker-dev-secret-change-in-production-2026",
    )
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))
    daily_wage_weights: DailyWageWeights = DailyWageWeights()
    professional_weights: ProfessionalWeights = ProfessionalWeights()

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database backend is SQLite."""
        return self.database_url.startswith("sqlite")


settings = Settings()
