from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DataPulse API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    # Must be provided via DATABASE_URL environment variable or backend/.env
    database_url: str
    frontend_origin: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
