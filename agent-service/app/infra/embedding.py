"""Embedding 模型封装（硅基流动 bge-m3，走 OpenAI 兼容协议）"""

from functools import lru_cache

from langchain_openai import OpenAIEmbeddings

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingNotConfiguredError(RuntimeError):
    """EMBEDDING_API_KEY 未填写时抛出"""


# 1. 构造 LangChain 的 Embeddings 对象
#    拿到后可以直接传给 MilvusVectorStore(embedding=...)、splitter 流水线等任何 LangChain 组件
@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    cfg = settings.embedding
    if not cfg.is_ready:
        raise EmbeddingNotConfiguredError(
            "未配置 EMBEDDING_API_KEY，请在 agent-service/.env 里填入硅基流动的 API Key"
        )
    logger.info(f"Embedding 模型初始化：{cfg.model}（{cfg.dim} 维）@ {cfg.base_url}")
    return OpenAIEmbeddings(
        model=cfg.model,
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        chunk_size=cfg.batch_size,
        # 讲义里 OllamaEmbeddings 会传 dimensions=1024 裁维度，这里不能照抄：
        # bge-m3 维度固定 1024，硅基流动的接口也不接受 dimensions 参数。
        # 建 collection 时需要的维度，单独从 settings.embedding.dim 取。
        # 必须关闭：开启后 langchain 会用 tiktoken 按 OpenAI 的分词规则切分文本，
        # 而 bge-m3 用的不是这套分词器，且硅基流动不接受切好的 token 数组，会直接 400
        check_embedding_ctx_length=False,
        timeout=cfg.timeout,
        max_retries=2,
    )


# 2. 文本预处理：空串会让 bge-m3 报错，替换成一个空格
def _normalize(texts: list[str]) -> list[str]:
    return [t if t and t.strip() else " " for t in texts]


# 3. 维度校验：防止 EMBEDDING_DIM 配错，等到写进 Milvus 才炸
def _check_dim(vectors: list[list[float]]) -> list[list[float]]:
    expected = settings.embedding.dim
    for vec in vectors:
        if len(vec) != expected:
            raise ValueError(
                f"向量维度不一致：模型返回 {len(vec)} 维，但 EMBEDDING_DIM 配的是 {expected}。"
                f"请核对 .env 中的 EMBEDDING_MODEL 与 EMBEDDING_DIM 是否匹配"
            )
    return vectors


# 4. 批量向量化（同步）——入库时用这个
def embed_documents(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    return _check_dim(get_embeddings().embed_documents(_normalize(texts)))


# 5. 单条向量化（同步）——查询时用这个
def embed_query(text: str) -> list[float]:
    return _check_dim([get_embeddings().embed_query(_normalize([text])[0])])[0]


# 6. 批量向量化（异步）——FastAPI 接口里用这个
async def aembed_documents(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    return _check_dim(await get_embeddings().aembed_documents(_normalize(texts)))


# 7. 单条向量化（异步）
async def aembed_query(text: str) -> list[float]:
    return _check_dim([await get_embeddings().aembed_query(_normalize([text])[0])])[0]


# 8. 自检：真实调一次，把 Key、模型名、维度一次性验完
async def check_embedding() -> None:
    vector = await aembed_query("保险的健康告知是什么意思")
    logger.info(f"Embedding 自检通过 ✅️ | {settings.embedding.model} | {len(vector)} 维")


# 9. 清缓存，改完 .env 又不想重启进程时用
def reset_embeddings() -> None:
    get_embeddings.cache_clear()


if __name__ == "__main__":
    import asyncio

    asyncio.run(check_embedding())
