# app/core/config.py
from pydantic_settings import BaseSettings  # ← CAMBIO AQUÍ
from typing import Optional

class Settings(BaseSettings):
    # Base de datos
    database_url: str = "postgresql://user:password@localhost:5432/taskmanagement"

    # JWT
    secret_key: str = "your-super-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Email (para invitaciones)
    smtp_server: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None

    # App
    app_name: str = "Task Management API"
    debug: bool = True
    environment: str = "development"  # ← AGREGAR ESTA LÍNEA

    class Config:
        env_file = ".env"

settings = Settings()