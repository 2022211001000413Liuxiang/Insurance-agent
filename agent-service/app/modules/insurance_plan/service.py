from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.schemas import InsurancePlanCreate,InsurancePlanItemCreate
from app.modules.insurance_plan.repository import InsurancePlanRepository

class InsurancePlanService:
    def __init__(self,session:AsyncSession):
        self.session =session
        self.repository =InsurancePlanRepository(session)

    async def create_plan(
        self,
        user_id:int,
        data:InsurancePlanCreate
    )->UUID:
        try:
            plan =await self.repository.create(
                user_id=user_id,
                data=data
            )
            #改了数据（INSERT / UPDATE / DELETE）就必须 commit，只读（SELECT）不用。
            await self.session.commit()
            return plan.id
        except Exception :
            await self.session.rollback()
            raise
