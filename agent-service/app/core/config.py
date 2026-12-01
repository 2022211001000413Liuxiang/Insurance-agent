import os
from pathlib import Path

from pydantic import Field, computed_field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

# 以当前文件为基准，找向上2级的父目录，也就是项目的根目录
APP_ROOT = Path(__file__).resolve().parents[2]

# 运行环境：development / production
# 通过系统环境变量 APP_ENV 指定，未设置时默认 development
APP_ENV = os.getenv("APP_ENV", "development")

# 先读 .env 作为公共默认值，再用 .env.{APP_ENV} 覆盖。
# pydantic-settings 里多个 env_file 是「后者优先」，所以环境专属文件放最后。
# 文件不存在时会被静默忽略，不会报错。
ENV_FILES = (
    APP_ROOT / ".env",
    APP_ROOT / f".env.{APP_ENV}",
)


class EnvSettings(BaseSettings):
    """公共settings，配置.env文件位置"""

    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",  # settings中未定义的字段被忽略
    )


class AppSettings(EnvSettings):
    """应用相关设置"""

    name: str = Field(alias="APP_NAME")
    host: str = Field(alias="APP_HOST", default="127.0.0.1")
    port: int = Field(alias="APP_PORT", default=8001)
    debug: bool = Field(alias="APP_DEBUG", default=True, description="是否开启FastAPI的DEBUG模式")


class DatabaseSettings(EnvSettings):
    """数据库相关设置"""

    host: str = Field(alias="DB_HOST", default="localhost")
    port: int = Field(alias="DB_PORT", default=5432)
    name: str = Field(alias="DB_NAME", default="insurance")
    user: str = Field(alias="DB_USER", default="insurance")
    password: str = Field(alias="DB_PASSWORD", default="insurance123")
    echo: bool = Field(alias="DB_ECHO", default=False)
    pool_size: int = Field(alias="DB_POOL_SIZE", default=5)
    max_overflow: int = Field(alias="DB_MAX_OVERFLOW", default=10)
    pool_timeout: int = Field(alias="DB_POOL_TIMEOUT", default=30)
    pool_recycle: int = Field(alias="DB_POOL_RECYCLE", default=1800)

    def build_url(self, scheme: str) -> str:
        return PostgresDsn.build(
            scheme=scheme,
            host=self.host,
            port=self.port,
            username=self.user,
            password=self.password,
            path=self.name,
        ).encoded_string()

    @computed_field
    @property
    def url(self) -> str:
        return self.build_url("postgresql+asyncpg")

    @computed_field
    @property
    def checkpoint_url(self) -> str:
        return self.build_url("postgresql")


class LLMSettings(EnvSettings):
    """模型相关配置"""

    api_key: str = Field(alias="DEEPSEEK_API_KEY")
    chat_model: str = Field(alias="CHAT_MODEL", default="deepseek-v4-flash")


class EmbeddingSettings(EnvSettings):
    """Embedding 模型配置（硅基流动，走 OpenAI 兼容协议）"""

    api_key: str = Field(alias="EMBEDDING_API_KEY", default="")
    base_url: str = Field(alias="EMBEDDING_BASE_URL", default="https://api.siliconflow.cn/v1")
    model: str = Field(alias="EMBEDDING_MODEL", default="BAAI/bge-m3")
    dim: int = Field(alias="EMBEDDING_DIM", default=1024, description="向量维度，建 collection 时要用")
    batch_size: int = Field(alias="EMBEDDING_BATCH_SIZE", default=32, description="单次请求的最大条数")
    timeout: float = Field(alias="EMBEDDING_TIMEOUT", default=30.0)

    @property
    def is_ready(self) -> bool:
        """API Key 是否已填写"""
        return bool(self.api_key.strip())


class LoggingSettings(EnvSettings):
    """日志相关配置"""

    level: str = Field(alias="LOGGING_LEVEL", default="INFO")  # DEBUG、INFO、WARNING、ERROR、CRITICAL


class RAGSettings(EnvSettings):
    """RAG相关配置"""
    mineru_token:str = Field(alias="MINERU_TOKEN", default="sk-HyhjEqXMMLJwpTs3FXC4v3qE9zWtuLYgzFrJxE8jQyyiiAh9")
    milvus_host:str = Field(alias="MILVUS_HOST",default="127.0.0.1")
    milvus_port: int = Field(alias="MILVUS_PORT",default=19530)

    @computed_field
    @property
    def milvus_url(self) -> str:
        """Milvus 连接地址，写法与讲义中的 settings.rag.milvus_url 一致"""
        return f"http://{self.milvus_host}:{self.milvus_port}"


class Settings(BaseSettings):
    app: AppSettings = Field(default_factory=AppSettings)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    rag: RAGSettings = Field(default_factory=RAGSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)

# 项目启动直接初始化
settings = Settings()
