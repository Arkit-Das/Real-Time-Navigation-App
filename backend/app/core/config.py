from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    backend_cors_origins: str = "*"

    maptiler_key: str = ""
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "navigate"

    traffic_refresh_seconds: int = 45
    default_city_lat: float = 19.0760
    default_city_lon: float = 72.8777


    @property
    def cors_origins(self) -> list[str]:
        if not self.backend_cors_origins:
            return ["*"]
        return [
            item.strip()
            for item in self.backend_cors_origins.split(",")
            if item.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
