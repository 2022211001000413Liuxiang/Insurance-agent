from uuid import UUID

from langchain_core.messages import HumanMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession

from .exception import ChatThreadNotFoundError
from .models import ChatThread
from .repository import ChatThreadRepository
from langgraph.graph.state import CompiledStateGraph

from .schemas import ChatMessageResponse, ChatHistoryResponse


class ChatThreadService:
    def __init__(self,session:AsyncSession,agent:CompiledStateGraph):
        self.session =session
        self.repository=ChatThreadRepository(session)
        self.agent =agent


    async def add(self,user_id:int,title:str):
        #用上下文管理，开启事务，运行完成自动commit，出现异常自动回滚
        async with self.session.begin():
            chat_thread = ChatThread(user_id=user_id,title=title)
            await self.repository.add(chat_thread)
        return chat_thread


    async def get_by_user(self,user_id:int) -> list[ChatThread]:
        return await self.repository.list_by_user(user_id=user_id)

    async def rename(self,user_id:int,title:str,thread_id:UUID):
        async with self.session.begin():
            thread =await self.repository.get_owned(
                user_id=user_id,
                thread_id=thread_id
            )
            if thread is None:
                raise ChatThreadNotFoundError
            thread.title =title
            # onupdate=func.now() 的新值由数据库生成，Python 对象上还是旧值，
            # 不 refresh 的话序列化时访问 updated_at 会触发隐式 IO -> MissingGreenlet
           #UPDATE
            await self.session.flush()
            #	SELECT
            await self.session.refresh(thread)
        return thread

    async def delete(
        self,
        thread_id:UUID,
        user_id:int
    ):
        thread = await self.repository.get_owned(thread_id=thread_id,user_id=user_id)
        if thread is None:
            raise ChatThreadNotFoundError
        #删除checkpointer中的状态
        await self.agent.checkpointer.adelete_thread(str(thread_id))
        await self.repository.delete(thread)
        # get_owned 的查询已经开启了事务，这里提交，否则请求结束会被回滚
        await self.session.commit()

    async def get_history(
            self,
            thread_id:UUID,
            user_id:int
            )->ChatHistoryResponse:
        thread =await self.repository.get_owned(thread_id=thread_id,user_id=user_id)
        if thread is None:
            raise ChatThreadNotFoundError

        config = {"configurable":{"thread_id":str(thread_id)}}

        snapshot =await self.agent.aget_state(config)
        messages =[]
        for message in snapshot.values.get("messages",[]):
            if isinstance(message,HumanMessage):
                role ="user"
            elif isinstance(message,AIMessage):
                role ="assistant"
            else :
                continue

            if message.text:
                messages.append(ChatMessageResponse(
                    role =role,
                    content=message.text
                ))

        return ChatHistoryResponse(
            thread_id=thread_id,
            messages=messages
        )