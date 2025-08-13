from fastapi import APIRouter, HTTPException
from ..schemas import ChatMessage
from backend.app.services.chat_service import chat_service
import os, shutil
from ..config import UPLOAD_DIR 
router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])
# 消息接口
# === 创建（或追加）消息 ===

@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """
    删除会话及其文件
    """
    if session_id not in chat_service.sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    if os.path.exists(session_dir):
        shutil.rmtree(session_dir)
    del chat_service.sessions[session_id]
    return {"status": "deleted"}

@router.post("/{session_id}/messages")
async def post_message(session_id: str, msg: ChatMessage):
    if session_id not in chat_service.sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    if msg.role not in ("user", "assistant"):
        raise HTTPException(status_code=400, detail="role must be 'user' or 'assistant'")
    entry = msg.dict()
    #chat_service.sessions[session_id]["messages"].append(entry)
    return {"message": entry}


@router.get("/{session_id}/messages")
async def get_messages(session_id: str, offset: int = 0, limit: int = 50):
    if session_id not in chat_service.sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    msgs = chat_service.sessions[session_id]["messages"]
    return {"messages": msgs[offset: offset + limit]}