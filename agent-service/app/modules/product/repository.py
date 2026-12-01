from sqlalchemy import select
from sqlalchemy.ext.asyncio import  AsyncSession
from app.modules.product.models import Product



class ProductRepository:
    def __init__(self,session:AsyncSession):
        self.session =session

    async def find_by_category(
        self,
        category:str|None,
    )->list[Product]:
        # 只查询active状态的商品,这里是条件赋值，列表中还可以加上其他限制条件
        condition = [Product.status=="active"]
        if category:
            condition.append(Product.category ==category)

        products =await self.session.scalars(
            select(Product)
            .where(*condition)
            .order_by(Product.id.asc())
        )
        #products是水龙头，.all()才是流出来的水
        return products.all()

    async def query_candidates(
            self,
            category:str,
            premium_min:int|None=None,
            limit:int=5
    )->list[Product]:
        condition = [Product.status=="active",
                     Product.category ==category]
        if premium_min is not None:
            condition.append(Product.min_premium<premium_min)
        #session.execute(select(Product)) 返回的每一行是元组，(Product(...),)，scalars把括号剥掉
        products =await self.session.scalars(
            select(Product)
            .where(*condition)
            .order_by(
                Product.min_premium.asc(),
                Product.id.asc()
            )
            .limit(limit)
        )
        return products.all()

