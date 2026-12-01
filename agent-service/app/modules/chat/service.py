from fastapi.sse import ServerSentEvent
from langchain_core.messages import HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.stream import CustomTransformer
from sqlalchemy.ext.asyncio import AsyncSession
from aiostream import stream as astream

from app.modules.chat.schema import ChatRequest
from app.modules.chat_thread.exception import ChatThreadNotFoundError
from app.modules.chat_thread.repository import ChatThreadRepository
from app.modules.insurance_plan.schemas import InsuranceAgentContext


class ChatService:
    def __init__(self,session:AsyncSession,agent:CompiledStateGraph):
        self.repository=ChatThreadRepository(session)
        self.agent=agent


    async def chat_stream(
        self,
        user_id:int,
        request:ChatRequest
    )->str:
        thread =await self.repository.get_owned(user_id=user_id,thread_id=request.thread_id)
        if thread is None:
            raise ChatThreadNotFoundError


        _input ={"messages":[HumanMessage(content=request.message)]}

        config ={"configurable":{"thread_id":str(request.thread_id)}}
        #context 是模型看不到也改不了的运行时参数，只能通过 runtime 拿到。 不从对话中取因为可能会被会话污染
        context=InsuranceAgentContext(user_id=user_id)
        #使用v3协议获取异步事件流
        stream =await self.agent.astream_events(
            _input,
            config,
            version="v3",
            context=context,
            transformers=[CustomTransformer]
        )
        #只读取消息中的文本增量
        async  def stream_messages():
            async for message in stream.messages:
                async for text in message.text:
                    # yield = 交出一个值，然后暂停；下次被唤醒时，从暂停处继续。
                    yield ServerSentEvent(data=text,event="message")

        #判断是否有custom事件
        async def stream_custom():
            async for event in stream.extensions['custom']:
                if event.get('type') =='additional_info':
                    yield ServerSentEvent(data=event.get('data'),event="additional_info")
       #合并message处理和custom事件处理
        merged =astream.merge(stream_custom(),stream_messages())
        async with merged.stream() as streamer:
            async for event in streamer:
                yield event

        yield ServerSentEvent(data="[DONE]",event="done")

        # result =await self.agent.ainvoke(_input,config)
        #
        # ai_message =result['messages'][-1]
        # return ai_message.content