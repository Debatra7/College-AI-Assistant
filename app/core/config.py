"""Core configuration module for College AI Assistant.

Provides a Pydantic Settings model and a cached accessor.
"""

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env file.

    Attributes correspond to various runtime settings such as database URL,
    secret keys, upload directories, and LLM configuration.
    """

    app_name: str = Field(
        "College AI Assistant",
        validation_alias=AliasChoices("APP_NAME", "app_name"),
    )
    environment: str = Field(
        "development",
        validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"),
    )
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/college"
    secret_key: str = Field(
        "change-this-secret-key",
        validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET_KEY"),
    )
    access_token_expire_minutes: int = 60
    log_level: str = "INFO"
    upload_dir: str = "app/data/storage"
    max_upload_size_mb: int = 10
    vector_index_path: str = "app/data/vector_index/index.faiss"
    vector_metadata_path: str = "app/data/vector_index/metadata.json"
    vector_numpy_path: str = "app/data/vector_index/vectors.npz"
    knowledge_base_path: str = "app/data/knowledge_base"
    knowledge_upload_path: str = "app/data/knowledge_base/uploads"
    llm_provider: str = "retrieval_only"
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    retrieval_top_k: int = Field(4, validation_alias=AliasChoices("RETRIEVAL_TOP_K"))
    retrieval_min_score: float = Field(
        0.15, validation_alias=AliasChoices("RETRIEVAL_MIN_SCORE")
    )
    admin_email: str = Field(
        "admin@college.edu", validation_alias=AliasChoices("ADMIN_EMAIL")
    )
    admin_password: str = Field(
        "admin123", validation_alias=AliasChoices("ADMIN_PASSWORD")
    )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance.

    The LRU cache ensures the settings are read once per process.
    """
    return Settings()
