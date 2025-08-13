from fastapi import APIRouter, HTTPException, UploadFile, File
from ..schemas import UploadDocResponse, ListDocsResponseItem,SetCurrentDocReq
from fastapi.responses import FileResponse
from backend.app.services.chat_service import chat_service
import os,uuid
from ..config import UPLOAD_DIR

router = APIRouter(prefix="/api/chat/sessions", tags=["chat"])

sessions = chat_service.sessions  # 方便起见
@router.post("/{session_id}/docs")
async def upload_doc(session_id: str, file: UploadFile = File(...)):
    """
    上传文档（任何类型），并存入会话
    """
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    session_dir = os.path.join(UPLOAD_DIR, session_id)
    os.makedirs(session_dir, exist_ok=True)

    doc_id = str(uuid.uuid4())
    save_path = os.path.join(session_dir, f"{doc_id}_{file.filename}")
    contents = await file.read()
    with open(save_path, "wb") as f:
        f.write(contents)

    sessions[session_id]["docs"][doc_id] = {
        "filename": file.filename,
        "path": save_path,
        "uploaded_at": os.path.getmtime(save_path),
    }
    return {"doc_id": doc_id, "filename": file.filename}


@router.get("/{session_id}/docs")
async def list_docs(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    docs = sessions[session_id]["docs"]
    return {
        "docs": [
            {"doc_id": k, "filename": v["filename"], "uploaded_at": v.get("uploaded_at")}
            for k, v in docs.items()
        ]
    }

@router.get("/{session_id}/docs/{doc_id}")
async def get_doc(session_id: str, doc_id: str):
    if session_id not in sessions or doc_id not in sessions[session_id]["docs"]:
        raise HTTPException(status_code=404, detail="Doc not found")
    doc = sessions[session_id]["docs"][doc_id]
    return FileResponse(path=doc["path"], filename=doc["filename"])

# 设置/获取当前分析文档
@router.put("/{session_id}/current-doc")
async def set_current_doc(session_id: str, req: SetCurrentDocReq):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    if req.doc_id not in sessions[session_id]["docs"]:
        raise HTTPException(status_code=404, detail="Doc not found")
    sessions[session_id]["current_doc_id"] = req.doc_id
    return {"status": "ok", "current_doc_id": req.doc_id}

@router.get("/{session_id}/current-doc")
async def get_current_doc(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"current_doc_id": sessions[session_id].get("current_doc_id")}
