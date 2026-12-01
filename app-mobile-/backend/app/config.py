import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "UM6P Attendance Management System"
    API_V1_STR: str = "/api"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    SECRET_KEY: str = "um6p-secret-key-super-secure-jwt-2026"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    
    # Database configuration (PostgreSQL 16)
    DATABASE_URL: str = "postgresql+psycopg://postgres@127.0.0.1:5432/um6p_attendance"
    
    # Gemini AI API Key for OCR Vision Agent
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    
    # CORS policy
    CORS_ORIGINS: str = "*"
    
    class Config:
        env_file = [".env", "backend/.env"]
        extra = "ignore"

settings = Settings()
