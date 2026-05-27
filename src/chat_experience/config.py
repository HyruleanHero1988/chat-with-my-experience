from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["dev", "prod"] = "dev"
    data_source: Literal["local", "s3"] = "local"
    local_journals_dir: Path = Path("Work Journals")
    local_vector_store_dir: Path = Path("chroma_db")

    s3_bucket_name: str | None = None
    s3_prefix: str = ""

    openai_api_key: str | None = None
    embedding_model: str = "text-embedding-3-small"
    answer_model: str = "gpt-4o-mini"
    filter_model: str = "gpt-4o-mini"

    enable_llm_filter: bool = True
    min_similarity_k: int = 6
    chunk_size: int = 1000
    chunk_overlap: int = 120
    ingestion_batch_size: int = 100
    ingestion_log_every: int = 50
    ingestion_reset_collection: bool = True

    basic_auth_username: str = Field(default="admin")
    basic_auth_password: str = Field(default="change-me")

    disclaimer: str = (
        "This chatbot is trained on my professional work journals. Answers are generated from "
        "my notes and may not be exhaustive. My full resume and LinkedIn profile contain "
        "additional details."
    )


settings = AppSettings()

