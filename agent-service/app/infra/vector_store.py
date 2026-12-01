"""Milvus VectorStore 单例，检索和入库共用同一个实例。"""

from functools import lru_cache

from langchain_milvus import BM25BuiltInFunction, Milvus

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.embedding import get_embeddings

logger = get_logger(__name__)

# 与 notebooks / scripts 保持一致
COLLECTION_NAME = "insurance_collection"


@lru_cache(maxsize=1)
def get_vector_store() -> Milvus:
    """构造 Milvus VectorStore。

    注意：Collection 不会在这里创建，LangChain 是懒加载的，
    真正建库发生在第一次 add_documents 时。只读场景下要求库已存在。
    """
    logger.info(f"初始化 VectorStore：{COLLECTION_NAME} @ {settings.rag.milvus_url}")
    return Milvus(
        embedding_function=get_embeddings(),
        collection_name=COLLECTION_NAME,
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )
