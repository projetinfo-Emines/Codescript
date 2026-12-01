"""
Configuration module for the Local AI Agent Daemon and Invitation System.
Loads and validates settings from environment variables and .env file.
"""

from typing import Optional
from urllib.parse import quote_plus
from pydantic import Field, AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with PostgreSQL, IMAP, SMTP, and Ollama parameters."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database Configuration
    DATABASE_URL: Optional[str] = None
    DB_USER: str = Field(default="postgres", validation_alias=AliasChoices("DB_USER", "POSTGRES_USER"))
    DB_PASSWORD: str = Field(default="root", validation_alias=AliasChoices("DB_PASSWORD", "POSTGRES_PASSWORD"))
    DB_HOST: str = Field(default="localhost", validation_alias=AliasChoices("DB_HOST", "POSTGRES_HOST"))
    DB_PORT: int = Field(default=5432, validation_alias=AliasChoices("DB_PORT", "POSTGRES_PORT"))
    DB_NAME: str = Field(default="projet_info", validation_alias=AliasChoices("DB_NAME", "POSTGRES_DB"))

    # IMAP Configuration
    IMAP_SERVER: str = "imap.gmail.com"
    IMAP_PORT: int = 993
    EMAIL_ACCOUNT: str = Field(
        default="",
        validation_alias=AliasChoices("EMAIL_ACCOUNT", "IMAP_USER", "IMAP_ACCOUNT"),
    )
    EMAIL_PASSWORD: str = Field(
        default="",
        validation_alias=AliasChoices("EMAIL_PASSWORD", "IMAP_PASSWORD"),
    )
    IMAP_FOLDER: str = "INBOX"
    IMAP_USE_SSL: bool = True

    # SMTP Configuration (Pass Dispatch)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = Field(
        default="",
        validation_alias=AliasChoices("SMTP_USER", "SENDER_EMAIL"),
    )
    SMTP_PASSWORD: str = Field(
        default="",
        validation_alias=AliasChoices("SMTP_PASSWORD", "APP_PASSWORD"),
    )
    SENDER_NAME: str = "Direction du Capital Humain - OCP"
    SENDER_EMAIL: Optional[str] = None
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 30

    # Local Ollama AI Engine Configuration
    OLLAMA_HOST: str = Field(
        default="http://localhost:11434",
        validation_alias=AliasChoices("OLLAMA_HOST", "OLLAMA_BASE_URL"),
    )
    OLLAMA_MODEL: str = "qwen2.5:1.5b"
    OLLAMA_TIMEOUT_SECONDS: int = 60

    # Agent Daemon & Output Settings
    POLL_INTERVAL_SECONDS: int = 15
    PDF_OUTPUT_DIR: str = "./generated_passes"
    ROSTER_STORAGE_DIR: str = "./received_rosters"
    LOG_LEVEL: str = "INFO"
    ORGANIZATION_NAME: str = "GROUPE OCP"
    CCI_CENTER_NAME: str = "Centre de Compétences Industrielles (CCI)"

    @property
    def effective_sender_email(self) -> str:
        """Resolve sender email address from SMTP_USER or SENDER_EMAIL."""
        return self.SENDER_EMAIL or self.SMTP_USER or self.EMAIL_ACCOUNT or "formation@ocp.ma"

    @property
    def sqlalchemy_database_uri(self) -> str:
        """Construct PostgreSQL connection URI for SQLAlchemy with psycopg driver."""
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
            return self.DATABASE_URL

        safe_password = quote_plus(self.DB_PASSWORD)
        return (
            f"postgresql+psycopg://{self.DB_USER}:{safe_password}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    @property
    def maintenance_database_uri(self) -> str:
        """Construct PostgreSQL connection URI for the default maintenance 'postgres' database."""
        safe_password = quote_plus(self.DB_PASSWORD)
        return (
            f"postgresql+psycopg://{self.DB_USER}:{safe_password}"
            f"@{self.DB_HOST}:{self.DB_PORT}/postgres"
        )


# Global singleton instance
settings = Settings()
