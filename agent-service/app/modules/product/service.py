from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.product.models import Product
from app.modules.product.repository import ProductRepository
from app.modules.product.schemas import ProductResponse


class ProductService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def list_products(
        self,
        category: str | None = None,
    ) -> list[Product]:
        return await self.repository.find_by_category(category)

    async def list_candidates(
        self,
        categories: list[str] | None = None,
        premium_min:int|None=None,
        limit: int=5
    ) -> list[Product]:
        # 不指定险种：返回全部在售产品，供模型按名称定位产品 id
        # 产品总量很小，这里不做截断，避免用户问的产品被 limit 挡在外面
        if not categories:
            products = await self.repository.find_by_category(None)
            if premium_min is not None:
                products = [
                    p for p in products
                    if p.min_premium is not None and p.min_premium < premium_min
                ]
            return products
        # 指定了险种
        candidate_products:list[Product] =[]
        for category in dict.fromkeys(categories):
            products = await self.repository.query_candidates(
                premium_min=premium_min
                ,category=category,
                limit=limit)
            candidate_products.extend(products)
        return candidate_products