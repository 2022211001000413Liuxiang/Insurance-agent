
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from app.modules.insurance_plan.schemas import InsurancePlanCreate

from app.modules.insurance_plan.models import (
InsurancePlan,InsurancePlanItem
)



class InsurancePlanRepository:
    def __init__(self,session:AsyncSession,):
        self.session = session

    async def create(
        self,
        user_id:int,
        data:InsurancePlanCreate
    )->InsurancePlan:
        item_budgets=[
            item.annual_premium_budget
            for item in data.items
            if item.annual_premium_budget is not None
        ]
        annual_premium_budget =(
            #第二个参数是起始值
            sum(item_budgets,Decimal("0"))
            if item_budgets else None
        )

        plan = InsurancePlan(
            user_id=user_id,
            plan_name=data.plan_name,
            summary=data.summary,
            insured_profile=data.insured_profile,
            annual_premium_budget=annual_premium_budget
        )
        self.session.add(plan)
        #planid，flush() 时由 default=uuid4 生成，然后作为参数塞进 INSERT 语句。
        #flush() 把内存里的改动翻译成 SQL 发给数据库，但不提交事务,这里用flush不用commit是为了把两次插入放在同一个事务中以防失败回滚
        await self.session.flush()

        plan_items =[
            InsurancePlanItem(
                plan_id=plan.id,
                product_id=item.product_id,
                priority=item.priority,
                recommendation_reason=item.recommendation_reason,
                annual_premium_budget=item.annual_premium_budget
            )
            for item in data.items
        ]
        self.session.add_all(plan_items)
        return plan