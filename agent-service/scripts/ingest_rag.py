"""RAG 知识库构建脚本。

把全部上架产品的保险条款灌进知识库：
    条款 PDF → MinerU 解析 → LLM 规整 Markdown → 父子块切分
    → 子块入 Milvus（稠密 + BM25 稀疏向量）
    → 父块入 PostgreSQL（parent_chunks 表）

用法（工作目录必须是 agent-service）：
    uv run python -m scripts.ingest_rag
    uv run python scripts/ingest_rag.py
"""

import asyncio
import sys
from pathlib import Path

# 以脚本方式直接运行时，Python 只把 scripts/ 加进 sys.path，
# 这里手动把项目根目录补上，否则 import app.* 会失败
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import APP_ROOT, settings
from app.core.logging import configure_logging, get_logger
from app.infra.database import AsyncSessionFactory, close_database
from app.modules.product.models import Product
from app.modules.product.service import ProductService

logger = get_logger(__name__)

# 条款 PDF 所在目录，与 RAGPipeline._parse_and_optimize 里的路径保持一致
KB_DIR = APP_ROOT / "data" / "raw" / "kb"


async def fetch_products() -> list[Product]:
    """查询全部上架产品，查完立即释放数据库连接。

    ingest 是长耗时操作（解析 PDF + 调大模型），不能一直占着连接，
    所以 expunge_all 让对象脱离 session，之后只读已加载字段。
    """
    async with AsyncSessionFactory() as session:
        products = await ProductService(session).list_products()
        session.expunge_all()
        return products


async def main() -> None:
    configure_logging(settings.logging.level)

    if not settings.rag.mineru_token:
        logger.error(
            "未配置 MINERU_TOKEN，条款 PDF 无法解析。"
            "请在 agent-service/.env 里补充 MINERU_TOKEN 后重试"
        )
        return

    # 延迟导入：app.rag 在导入时会初始化 Embedding / VectorStore / Pipeline / Retriever，
    # 入库和检索共用同一套单例，避免重复建连接
    from app.rag import close_rag, pipeline

    products = await fetch_products()
    logger.info(f"共查询到 {len(products)} 个上架产品")
    if not products:
        logger.warning("没有可处理的产品，脚本结束")
        return

    succeeded: list[str] = []
    failed: list[tuple[str, str]] = []
    missing: list[str] = []

    try:
        for index, product in enumerate(products, start=1):
            prefix = f"[{index}/{len(products)}]"

            # 条款文件不存在就直接跳过，省得 MinerU 白跑一趟再报错
            clause_file = KB_DIR / product.clause_name
            if not clause_file.exists():
                logger.warning(f"{prefix} 跳过：条款文件不存在 -> {clause_file}")
                missing.append(product.name)
                continue

            logger.info(f"{prefix} 开始处理：{product.name} | {product.clause_name}")
            try:
                await pipeline.ingest(product)
                succeeded.append(product.name)
                logger.info(f"{prefix} 完成：{product.name}")
            except Exception as exc:
                # 单个产品失败不阻断后续，最后统一汇报
                logger.error(f"{prefix} 失败：{product.name} -> {exc}")
                failed.append((product.name, str(exc)))
    finally:
        close_rag()
        await close_database()

    logger.info(
        f"知识库构建结束：成功 {len(succeeded)} 个，"
        f"跳过 {len(missing)} 个，失败 {len(failed)} 个"
    )
    for name in missing:
        logger.warning(f"  缺条款文件：{name}")
    for name, reason in failed:
        logger.warning(f"  失败项：{name} -> {reason}")


if __name__ == "__main__":
    # Windows 上 asyncpg / psycopg 不支持 ProactorEventLoop，
    # 必须显式指定 SelectorEventLoop，否则连不上 PostgreSQL
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    asyncio.run(main(), loop_factory=loop_factory)
