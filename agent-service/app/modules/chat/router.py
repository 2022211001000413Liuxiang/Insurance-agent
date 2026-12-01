from typing import Annotated

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import Request
from fastapi.sse import EventSourceResponse
from .schema import ChatRequest
from .service import ChatService
from app.infra.database import get_session

router = APIRouter(prefix="/api/v1/chat",tags=["与ai对话接口"])

def get_chat_service(
        request:Request,
        session:AsyncSession=Depends(get_session)
):
    agent = request.app.state.agent
    return ChatService(session,agent)

@router.post("",response_class=EventSourceResponse)
async def chat(
        request:ChatRequest,
        user_id: Annotated[int, Header(alias="x-user-id")],
        service:ChatService=Depends(get_chat_service)
):
    async for event in service.chat_stream(user_id,request):
        #这是转发：service 是生成器，router 也是生成器，把 service 产出的每一条原样交给 FastAPI。
        yield event


