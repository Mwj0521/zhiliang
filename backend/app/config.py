# app/config.py
from pathlib import Path
from typing import List, Literal, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    # --- App ---
    APP_NAME: str = "Excel-Chat Backend"
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # --- Paths ---
    DATA_DIR: Path = Path("data")
    UPLOAD_DIR: Path = Path("uploads")
    VECTOR_STORE_DIR: Path = Path("vector_store")  # Chroma persist_directory

    # --- CORS ---
    CORS_ALLOW_ORIGINS: List[str] = Field(default_factory=lambda: ["*"])
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: List[str] = Field(default_factory=lambda: ["*"])
    CORS_ALLOW_HEADERS: List[str] = Field(default_factory=lambda: ["*"])

    # --- LLM / DashScope ---
    DASHSCOPE_API_KEY: Optional[str] = None
    DASHSCOPE_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    DASHSCOPE_MODEL: str = "qwen-max"

    # --- Embeddings / Vector ---
    EMBEDDING_MODEL: str = "text-embedding"  # 你的 DashScopeEmbeddings 对应名称
    CHROMA_COLLECTION_PREFIX: str = "excel_chat_"  # 方便区分环境
    # langchain VectorStoreRetrieverMemory 用法（老/新）
    LC_MEMORY_MODE: Literal["retriever", "vectorstore"] = "retriever"
    RETRIEVAL_K: int = 3
    # 使用会话隔离（通过 metadata filter 的 key）
    MEMORY_SESSION_META_KEY: str = "session_id"

    # --- Legacy endpoints 开关 ---
    ENABLE_LEGACY_UPLOAD: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        # extra="ignore",  # 如果你希望忽略未知环境变量
    )

    def ensure_dirs(self):
        for p in [self.DATA_DIR, self.UPLOAD_DIR, self.VECTOR_STORE_DIR]:
            Path(p).mkdir(parents=True, exist_ok=True)

settings = Settings()
settings.ensure_dirs()

# 也可导出便捷别名（可选）
UPLOAD_DIR = str(settings.UPLOAD_DIR)
VECTOR_STORE_DIR = str(settings.VECTOR_STORE_DIR)
