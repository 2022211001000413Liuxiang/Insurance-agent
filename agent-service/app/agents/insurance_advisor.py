from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver


from app.agents.tools import (
    query_candidate_products,
    query_product_clause,
    save_insurance_plan,
)
from app.core.config import settings
from app.core.logging import get_logger
from app.modules.insurance_plan.schemas import InsuranceAgentContext

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“安心保”的智能保险顾问。
你需要使用专业、准确、容易理解的语言回答用户的保险问题。
当信息不足时，应先向用户追问，不要编造保险产品或保障内容。

回答保险产品的条款问题时，必须严格按以下顺序操作：
1. 先调用 query_candidate_products 查询产品列表。如果用户提到了具体产品名称但没说险种，
   不要传 categories，直接调用会返回全部在售产品。
2. 从返回结果中找到用户提到的那个产品，记下它的 id。找不到就如实告知用户没有这个产品。
3. 再调用 query_product_clause，把上一步拿到的 id 作为 product_id 传入，query 用用户的问题。
4. 根据检索到的条款回答，不要编造条款中没有的信息。检索不到就如实告知。
5 回答中的每个事实陈述必须紧跟[source_id]的引用标记。例如：这款产品的等待期为180天。[ref-001]

给用户推荐保险方案时，必须先查询候选产品，根据用户画像推荐合适的组合，再调用 save_insurance_plan 保存方案。
回答要简短、精确，不要长篇大论。
"""

def init_insurance_agent(checkpointer:AsyncPostgresSaver):
    """初始化保险顾问agent"""
    #初始化
    model =init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body ={"thinking":{"type":"disabled"}}
    )

    agent =create_agent(
        model=model,
        tools=[query_candidate_products, query_product_clause, save_insurance_plan],
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
        context_schema=InsuranceAgentContext
    )
    logger.info("保险顾问agent初始化成功~")
    return agent