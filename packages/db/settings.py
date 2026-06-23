from __future__ import annotations
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "docker-local"
    log_level: str = "INFO"
    service_name: str = "apex"

    redis_url: str = "redis://redis:6379/0"
    redis_stream: str = "signals"
    redis_group: str = "embedding-workers"

    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "candidate_signals"

    postgres_dsn: str = "postgresql://apex:apex@postgres:5432/apex"
    candidate_url: str = "http://candidate:8001"

    openai_api_key: str = ""
    openai_embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536
    aiml_api_key: str = ""
    aiml_base_url: str = "https://api.aimlapi.com/v1"

    cohere_api_key: str = ""
    cohere_rerank_model: str = "rerank-v3.5"

    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    search_top_k: int = 20


settings = Settings()