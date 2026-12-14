"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    secret_key: str = ""
    database_url: str = "sqlite:///./data/closetmuse.db"
    storage_dir: str = "./storage"
    cors_origins: str = "http://127.0.0.1:5500,http://localhost:5500"
    public_base_url: str = "http://127.0.0.1:8000"
    access_token_minutes: int = 30
    refresh_token_days: int = 14
    max_upload_mb: int = 8
    rules_path: str = "../data/rules.json"

    @field_validator("app_env")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        """Validate the supported application environments."""
        if value not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test or production")
        return value

    def validate_startup(self) -> None:
        """Reject missing secrets outside test mode."""
        if self.app_env != "test" and len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY is required and must contain at least 32 characters")

    @property
    def allowed_origins(self) -> list[str]:
        """Return exact CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def base_directory(self) -> Path:
        """Return the server directory that owns relative paths."""
        return Path(__file__).resolve().parent.parent

    @property
    def resolved_database_url(self) -> str:
        """Resolve SQLite database URLs relative to the server folder."""
        if self.database_url.startswith("sqlite:///"):
            suffix = self.database_url.removeprefix("sqlite:///")
            if suffix != ":memory:":
                path = (self.base_directory / suffix).resolve()
                path.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{path.as_posix()}"
        return self.database_url

    @property
    def storage_path(self) -> Path:
        """Return the absolute private storage directory."""
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = self.base_directory / path
        path.mkdir(parents=True, exist_ok=True)
        return path.resolve()

    @property
    def rules_file(self) -> Path:
        """Return the absolute shared rules file path."""
        path = Path(self.rules_path)
        if not path.is_absolute():
            path = self.base_directory / path
        return path.resolve()


settings = Settings()
