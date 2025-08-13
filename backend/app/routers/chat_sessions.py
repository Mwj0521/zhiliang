# backend/app/routers/chat_sessions.py
from fastapi import APIRouter, HTTPException
from backend.app.schemas import SessionResponse, RenameReq
import uuid, os, shutil
from backend.app.services.chat_service import chat_service  # 全局 dict
from backend.app.services.agent import build_agent
from backend.app.config import UPLOAD_DIR       # 建议放到 config 里

router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])
sessions = chat_service.sessions  # 方便起见

@router.post("", response_model=SessionResponse)
async def create_session():
    sid = str(uuid.uuid4())
    session_agent, short_mem, entity_mem, long_mem = build_agent(sid)

    sessions[sid] = {
        "name": "EXCEL表格分析",
        "agent": session_agent,
        "short_mem": short_mem,
        "entity_mem": entity_mem,
        "long_mem": long_mem,
        "messages": [],
        "docs": {},
        "current_doc_id": None,
    }
    return {"session_id": sid, "name": sessions[sid]["name"]}

@router.get("")
async def list_sessions():
    return {
        "sessions": [
            {"id": k, "name": v.get("name", k[:8])}
            for k, v in sessions.items()
        ]
    }

@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """
    删除会话及其文件
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    if os.path.exists(session_dir):
        shutil.rmtree(session_dir)
    del sessions[session_id]
    return {"status": "deleted"}

# ---------- rename ----------
@router.put("/{session_id}/name")
async def rename_session(session_id: str, req: RenameReq):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    sessions[session_id]["name"] = req.name.strip() or "未命名会话"
    return {"status": "ok", "name": sessions[session_id]["name"]}

