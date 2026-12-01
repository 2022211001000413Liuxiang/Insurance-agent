import asyncio
import sys
# # Windows 上 psycopg 不支持 ProactorEventLoop，必须在创建循环前切换
# if sys.platform == "win32":
#     asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager
from fastapi import FastAPI,Request
from starlette.responses import JSONResponse

from app.agents.insurance_advisor import init_insurance_agent
from app.core.exceptions import ApplicationError
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infra.checkpointer import (close_checkpointer,init_checkpointer)
from app.infra.embedding import check_embedding
import uvicorn

from app.modules.chat_thread.exception import ChatThreadNotFoundError
from app.modules.product.router import router as product_router
from app.modules.chat_thread.router import router as chat_thread_router
from app.modules.chat.router import router as chat_router

# 初始化日志系统
configure_logging(settings.logging.level)
logger = get_logger(__name__)

async def check_embedding_ready() -> None:
    """Embedding 就绪检查：没填 Key 只告警不阻断启动，填了就真实调用验一次"""
    if not settings.embedding.is_ready:
        logger.warning("未配置 EMBEDDING_API_KEY，向量化能力不可用（在 .env 里填好后重启即可）")
        return
    try:
        await check_embedding()
    except Exception as exc:
        logger.warning(f"Embedding 自检失败，请检查 API Key / 模型名 / 网络：{exc}")

#生命周期管理
@asynccontextmanager
async def lifespan(app:FastAPI):
    logger.info(f"[{settings.app.name}]应用启动中")
    from app.infra.database import check_database,close_database
    from app.rag import close_rag
    try:
        await check_database()
        await check_embedding_ready()
        checkpointer =await init_checkpointer()
        app.state.agent =init_insurance_agent(checkpointer)
        yield
    finally:
        logger.info("应用关闭中..")
        #关闭rag资源
        close_rag()
        #关闭checkpointer连接池
        await close_checkpointer()
        #关闭sqlalchemy连接池
        await close_database()
app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan
)
app.include_router(product_router)
app.include_router(chat_thread_router)
app.include_router(chat_router)

@app.exception_handler(ApplicationError)
async def handle_exception(request:Request,exc:ApplicationError)->JSONResponse:
    logger.error(f"处理异常，请求路径{request.url},异常信息:{exc}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code":exc.code,
            "message":exc.message,
        }
    )
@app.get("/health", summary="健康检测接口")
async def health_check() -> dict[str, str]:
    logger.info("执行健康检查")
    return {"status": "ok"}




if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=True,
        loop="asyncio:SelectorEventLoop" if sys.platform=="win32" else "auto"
    )