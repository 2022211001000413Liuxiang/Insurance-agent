from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat_thread.models import ChatThread


class ChatThreadRepository:

    def __init__(self,session:AsyncSession):
        self.session =session

    async def add(self,chat_thread:ChatThread):
        self.session.add(chat_thread)

    async def list_by_user(self,user_id:int) ->list[ChatThread]:
        result =await self.session.scalars(
            select(ChatThread)
            .where(ChatThread.user_id ==user_id)
            .order_by(
                ChatThread.updated_at.desc(),
                ChatThread.created_at.desc()
            )
        )
        return result.all()

    async def get_owned(self,user_id:int,thread_id:UUID)->ChatThread|None:
        result =await self.session.scalar(
            select(ChatThread)
            .where(
                ChatThread.user_id ==user_id,
                ChatThread.id ==thread_id)

        )
        return result
    #session.delete() 会从对象上读主键，自己拼 WHERE id = ...：
    async def delete(
        self,
        thread:ChatThread
    )->None:
        await self.session.delete(thread)