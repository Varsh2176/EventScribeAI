from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parent.parent

_INSECURE_JWT_SECRETS = {
    "eventscribe-local-dev-secret-change-in-production",
    "change-this-to-a-long-random-secret-in-production",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_provider: str = "mock"
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "openai/gpt-oss-120b"
    groq_concurrency_cap: int = 2
    groq_max_retries: int = 3

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    vector_store: str = "faiss"

    data_dir: str = str(BACKEND_ROOT / "data")
    sqlite_path: str = str(BACKEND_ROOT / "data" / "eventscribe.db")

    jwt_secret: str = "eventscribe-local-dev-secret-change-in-production"
    jwt_expire_minutes: int = 1440
    eventscribe_env: str = "production"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def demo_seed_enabled(self) -> bool:
        return self.eventscribe_env.strip().lower() == "development"

    def require_secure_jwt(self) -> None:
        """Allow the local placeholder only when demo seeding is explicitly enabled."""
        if self.demo_seed_enabled:
            return
        secret = (self.jwt_secret or "").strip()
        if len(secret) < 32 or secret in _INSECURE_JWT_SECRETS:
            raise RuntimeError(
                "JWT_SECRET must be a unique value of at least 32 characters. "
                "Set EVENTSCRIBE_ENV=development only on a local machine."
            )

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = (BACKEND_ROOT / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def db_file(self) -> Path:
        p = Path(self.sqlite_path)
        if not p.is_absolute():
            p = (BACKEND_ROOT / p).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def uploads_dir(self) -> Path:
        p = self.data_path / "uploads"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def exports_dir(self) -> Path:
        p = self.data_path / "exports"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def vectors_dir(self) -> Path:
        p = self.data_path / "vectors"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def charts_dir(self) -> Path:
        p = self.data_path / "charts"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
