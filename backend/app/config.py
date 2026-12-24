"""Application configuration loaded from environment variables."""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


# Resolve workspace root (two levels up from backend/app/config.py -> repo root)
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings for Twiggy Genie backend."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Twiggy Genie API"
    app_version: str = "1.0.0"

    database_url: str = f"sqlite:///{(REPO_ROOT / 'twiggy_genie.db').as_posix()}"
    secret_key: str = "dev-insecure-secret-key-replace-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440
    confirmation_token_ttl_minutes: int = 10

    # 1.0 = real-time minutes for order status transitions
    order_sim_speed_multiplier: float = 1.0

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    dataset_dir: str = str(REPO_ROOT / "twiggy_genie_v1")

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_dataset_dir(self) -> Path:
        """Return absolute path to the dataset folder."""
        path = Path(self.dataset_dir)
        if not path.is_absolute():
            path = REPO_ROOT / path
        return path


settings = Settings()
