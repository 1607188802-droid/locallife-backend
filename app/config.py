# app/config.py
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Redis 配置
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))

    # JWT 配置
    SECRET_KEY: str = os.getenv("SECRET_KEY", "locallife-secret-key")

    class Config:
        env_file = ".env"


settings = Settings()