from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ChatThreadCreate(BaseModel):
    """创建会话请求"""

    title: str = Field(default="新会话", min_length=1, max_length=200)

    #在某个字段被校验前/后，插一段你自己的代码
    @field_validator("title", mode="before")

    #靠第一个参数的名字判断这是类方法还是实例方法,这里限制是类方法，如果第一个参数为self会自动报错
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip()


class ChatThreadResponse(BaseModel):
    """会话响应"""

    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    """历史消息"""
    #Literal表示值只能从里边选1
    role:Literal["user","assistant"]
    content:str

class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageResponse]
    thread_id:UUID