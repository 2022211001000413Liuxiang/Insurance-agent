from decimal import Decimal

from langchain.tools import tool
from fastapi.encoders import jsonable_encoder
from langgraph.config import get_stream_writer
from langgraph.prebuilt import ToolRuntime

from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.insurance_plan.schemas import InsurancePlanCreate, InsuranceAgentContext
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.product.models import Product
from app.modules.product.service import ProductService

logger = get_logger(__name__)


@tool
async def query_candidate_products(
    categories: list[str] | None = None,
    premium_min: Decimal | None = None,
    limit_per_category: int = 5
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    如果用户提到了具体产品名称但你不确定它的 id，不要传 categories，直接调用本工具，
    会返回全部在售产品列表，你可以从中找到对应产品的 id。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。不传则返回全部在售产品。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。不传 categories 时不生效。
    """
    try:
        async with AsyncSessionFactory() as session:
            # 1.初始化Service
            service = ProductService(session)
            # 2.调用Service，得到候选产品
            products: list[Product] = await service.list_candidates(
                categories,
                premium_min,
                limit_per_category
            )
            # 3.返回给AI，最好把Product处理成json返回
            return jsonable_encoder(products)
    except Exception as e:
        logger.exception("查询候选产品失败")
        return {
            "error": f"查询产品失败：{e}。请告知用户稍后重试，不要重复调用本工具。"
        }


@tool
async def save_insurance_plan(
        plan:InsurancePlanCreate,
        runtime:ToolRuntime[InsuranceAgentContext],
)->dict[str,str]:
    """
       保存当前用户的保险推荐方案。
       当你查询完候选产品后，根据用户画像、候选产品生成保险组合方案，保存到数据库
       """
    try:
        async with AsyncSessionFactory() as session:
            service = InsurancePlanService(session)
            plan_id = await service.create_plan(
                user_id=runtime.context.user_id,
                data=plan
            )
            return{
                "plan_id": str(plan_id),
                "message":"保险方案保存成功",
            }
    except Exception as e:
        logger.exception("保存保险方案失败")
        return {
            "plan_id": "",
            "message": f"保险方案保存失败：{e}。请告知用户稍后重试，不要重复调用本工具。",
        }


@tool
async def query_product_clause(
    query: str,
    product_id: int,
    k: int = 5,
) -> str:
    """查询指定保险产品的条款原文。回答保险条款相关问题前必须先调用本工具。

    注意：product_id 必须先通过 query_candidate_products 查询产品列表获得，不要猜测或编造。

    Args:
        query: 需要从保险条款中查询的问题，尽量具体，比如“等待期是多久”。
        product_id: 保险产品ID。
        k: 返回的条款片段数量，默认5。
    """
    try:
        # retriever 是 app.rag 的模块级单例
        from app.rag import retriever

        logger.info(f"条款检索：product_id={product_id} | {query}")
        chunks = await retriever.retrieve(
            query=query,
            k=k,
            product_id=product_id,
        )
        if not chunks:
            return f"产品 {product_id} 的条款中没有检索到与「{query}」相关的内容。"

        #把model转换成字典数据
        sources ={
            #给文档编号
            f"ref-{i:03d}":{
                "product_id":chunk.product_id,
                "clause_name":chunk.clause_name,
                "section_path":chunk.section_path,
                "content":chunk.content
            }
            for i,chunk in enumerate(chunks,start=1)
        }
        #旁路通道，与返回值给llm的数据隔离开，防止污染上下文，返回给前端看
        writer =get_stream_writer()
        writer({"type":"additional_info","data":sources})

        # 给 LLM：可读文本 + 编号，方便它在回答里标注
        return "\n\n".join(
            f"[ref-{i:03d}] 【{' > '.join(chunk.section_path)}】\n{chunk.content}"
            for i, chunk in enumerate(chunks, start=1)
        )
    except Exception as e:
        logger.exception("查询保险条款失败")
        return f"查询保险条款失败：{e}。请告知用户稍后重试，不要重复调用本工具。"

