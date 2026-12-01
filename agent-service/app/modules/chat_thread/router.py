
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header,Response,Request
from pydantic_settings.sources.providers import aws
from sqlalchemy.ext.asyncio import AsyncSession
from starlette import status

from app.infra.database import get_session
from app.modules.chat_thread.models import ChatThread
from app.modules.chat_thread.schemas import ChatThreadResponse, ChatThreadCreate, ChatHistoryResponse
from app.modules.chat_thread.service import ChatThreadService

router =APIRouter(prefix="/api/v1/chat-threads",tags=["chat-thread"])


def get_service(
        request:Request,
        session:AsyncSession=Depends(get_session),
        ):
    return ChatThreadService(
        session,
        agent=request.app.state.agent
    )

@router.post("",response_model=ChatThreadResponse)
async def create_chat_thread(
        request:ChatThreadCreate,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService=Depends(get_service)
):
    return await service.add(user_id,request.title)


@router.get("",response_model=list[ChatThreadResponse])
async def get_chat_threads(
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService=Depends(get_service)
)->list[ChatThread]:
    return await service.get_by_user(user_id)

#FastAPI 会看参数的「类型」决定从哪取数据，不看名字。
@router.patch("/{thread_id}",response_model=ChatThreadResponse)
async def update_chat_thread(
        thread_id:str,
        user_id:Annotated[int,Header(alias="x-user-id")],
        request:ChatThreadCreate,
        service:ChatThreadService=Depends(get_service)
)->ChatThread:
    return await service.rename(thread_id=thread_id,user_id=user_id,title=request.title)


@router.delete("/{thread_id}",status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat_thread(
        thread_id:str,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService=Depends(get_service)
):
    await service.delete(thread_id=thread_id,user_id=user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.get("/{thread_id}/messages",response_model=ChatHistoryResponse)
async def get_chat_threads_history(
        thread_id: UUID,
        user_id:Annotated[int,Header(alias="x-user-id")],
        service:ChatThreadService=Depends(get_service)
)->ChatHistoryResponse:
    return await service.get_history(thread_id=thread_id,user_id=user_id)
