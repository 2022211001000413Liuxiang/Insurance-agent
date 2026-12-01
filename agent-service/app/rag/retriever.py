import httpx
from langchain_milvus import Milvus

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.rag.models import ParentChunk
from app.rag.respository import ParentChunkRepository

logger = get_logger(__name__)

# 应用侧重排：直接调硅基流动的 rerank 接口。
# 走这条路是为了绕开 Milvus 服务端的 credential 配置（user.yaml 的 YAML 缩进问题）。
# 以后把 user.yaml 配好，可以切回 Function(FunctionType.RERANK) 的写法，
# 让重排由 Milvus 内部完成，省一次网络往返。
RERANK_URL = "https://api.siliconflow.cn/v1/rerank"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"


async def rerank(query: str, documents: list[str], top_n: int) -> list[int]:
    """对候选文档重排，返回按相关性降序排列的原始下标。"""
    if not documents:
        return []
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            RERANK_URL,
            headers={"Authorization": f"Bearer {settings.embedding.api_key}"},
            json={
                "model": RERANK_MODEL,
                "query": query,
                "documents": documents,
                "top_n": min(top_n, len(documents)),
            },
        )
        resp.raise_for_status()
        return [item["index"] for item in resp.json()["results"]]


class ParentChunkRetriever:
    def __init__(self, vector_store: Milvus):
        self.vector_store = vector_store  # 不能加逗号，否则会变成单元素元组
        logger.info("RAG Retriever初始化完成")

    async def retrieve(self, query: str, k: int, product_id: int) -> list[ParentChunk]:
        # 1.混合检索（稠密 + BM25 稀疏），多召回一些留给重排
        fetch_k = max(k * 3, 10)
        child_chunks = await self.vector_store.asimilarity_search(
            query=query,
            k=fetch_k,
            expr=f"product_id == {product_id}",
            ranker_type="weighted",
            ranker_params={"weights": [0.4, 0.6]},
        )
        if not child_chunks:
            logger.warning(f"产品 {product_id} 没有召回到任何条款片段")
            return []

        # 2.应用侧重排，取前 k 条
        try:
            order = await rerank(
                query,
                [child.page_content for child in child_chunks],
                top_n=k,
            )
            child_chunks = [child_chunks[i] for i in order]
        except Exception as exc:
            # 重排失败就退回原始顺序，别让整个检索挂掉
            logger.warning(f"重排失败，退回向量检索顺序：{exc}")
            child_chunks = child_chunks[:k]

        # 3.提取 parent_id，按召回顺序去重
        parent_ids = list(
            dict.fromkeys(
                child.metadata["parent_id"] for child in child_chunks
            )
        )
        if not parent_ids:
            return []

        # 4.根据 parent_id 批量查询父块
        async with AsyncSessionFactory() as session:
            repository = ParentChunkRepository(session)
            parent_chunks = await repository.list_by_ids(parent_ids)

        # 5.按子块召回顺序组装父文档
        parent_chunk_map = {str(parent.id): parent for parent in parent_chunks}
        return [
            parent_chunk_map[parent_id]
            for parent_id in parent_ids
            if parent_id in parent_chunk_map
        ]
