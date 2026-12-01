from fastapi import APIRouter,Depends,Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_session
from app.modules.product.models import Product
from app.modules.product.schemas import ProductResponse
from app.modules.product.service import ProductService


#-> 说的是「我交出去什么」，response_model 说的是「最后变成什么交出去」。 中间隔着一道转换，不矛盾。
router = APIRouter(prefix="/api/v1/products",tags=["products"])
async def get_product_service(session:AsyncSession=Depends(get_session),
                              )->ProductService:
    return ProductService(session)

@router.get("",response_model=list[ProductResponse])
async def list_products(
        category:str|None=None,
        service:ProductService=Depends(get_product_service),
)->list[Product]:

    return await service.list_products(category)

@router.get("/candidates",response_model=list[ProductResponse])
async def list_candidates(
        premium_min:int|None=None,
        #...表示没有默认值，必填
        categories:list[str]=Query(...,description="分类，可重复传多个"),
        service:ProductService=Depends(get_product_service),
        limit_per_category:int=5,

)->list[Product]:
    return await service.list_candidates(
        categories=categories,
        premium_min=premium_min,
        limit=limit_per_category
    )