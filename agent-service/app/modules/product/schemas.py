from decimal import Decimal
from pydantic import BaseModel, field_validator, ConfigDict


class ProductResponse(BaseModel):
    """保险产品响应结果"""
    #Pydantic 默认只认字典，加这行配置后，它也能认对象
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    clause_name: str
    category: str
    insurer: str
    image_url: str
    description: str
    min_premium: Decimal | None
    max_premium: Decimal | None
    target_group: str | None
    highlights: list[str]
    status: str