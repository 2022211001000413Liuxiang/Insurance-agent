# exception.py
from app.core.exceptions import ApplicationError

class ChatThreadNotFoundError(ApplicationError):
    status_code = 404
    code = "CHAT_THREAD_NOT_FOUND"
    message = "会话不存在或不属于当前用户"

