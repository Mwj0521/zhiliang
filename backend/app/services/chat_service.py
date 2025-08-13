from __future__ import annotations
import os, uuid
from typing import Any, Dict, Optional, Tuple, List
from backend.app.config import UPLOAD_DIR  # 按你的路径调整
from typing import Any, Dict, Optional
try:
    from typing import Literal           # py3.9+
except Exception:
    from typing_extensions import Literal

class ChatService:
    def __init__(self) -> None:
        # 管理所有会话
        self.sessions: Dict[str, Dict[str, Any]] = {}

    # ------ 会话 ------
    def exists(self, session_id: str) -> bool:
        return session_id in self.sessions

    def create_session(self, sid: str, agent, short_mem, entity_mem, long_mem,
                       name: str = "EXCEL表格分析") -> None:
        self.sessions[sid] = {
            "name": name,
            "agent": agent,
            "short_mem": short_mem,
            "entity_mem": entity_mem,
            "long_mem": long_mem,
            "messages": [],
            "docs": {},
            "current_doc_id": None,
        }

    # --- 消息相关 ---
    @staticmethod
    def _to_plain_dict(obj: Any) -> Dict[str, Any]:
    # 兼容 pydantic v2 / v1 / 普通 dict
        if isinstance(obj, dict):
            return dict(obj)
    # pydantic v2
        if hasattr(obj, "model_dump"):
            return obj.model_dump()  # type: ignore[attr-defined]
    # pydantic v1
        if hasattr(obj, "dict"):
            return obj.dict()        # type: ignore[attr-defined]
    # 兜底：尽量转成 dict
        try:
            return dict(obj)         # 可能失败
        except Exception:
            return {"raw": str(obj)}

    def add_message(
        self,
        session_id: str,
        message: Optional[Dict[str, Any]] = None,
        *,
        role: Optional[Literal["user", "assistant"]] = None,
        content: Optional[str] = None,
        refs: Any = None,
    ) -> Dict[str, Any]:
        sess = self.sessions.setdefault(session_id, {})
        msgs = sess.setdefault("messages", [])

        if message is None:
            if role is None or content is None:
                raise ValueError("add_message: provide either `message` or (`role` and `content`).")
            item: Dict[str, Any] = {"role": role, "content": str(content)}
            if refs is not None:
                item["refs"] = refs
        else:
            item = self._to_plain_dict(message)

        msgs.append(item)
        return item
    
    # ------ 文档 ------
    def add_doc_file(self, session_id: str, filename: str, content: bytes) -> Tuple[str, str]:
        """保存上传的文件到会话目录，并登记到 sessions。"""
        session_dir = os.path.join(UPLOAD_DIR, session_id)
        os.makedirs(session_dir, exist_ok=True)
        doc_id = str(uuid.uuid4())
        save_path = os.path.join(session_dir, f"{doc_id}_{filename}")
        with open(save_path, "wb") as f:
            f.write(content)
        self.sessions[session_id]["docs"][doc_id] = {
            "filename": filename,
            "path": save_path,
            "uploaded_at": os.path.getmtime(save_path),
        }
        return doc_id, filename

    def list_docs(self, session_id: str) -> List[Dict[str, Any]]:
        docs = self.sessions.get(session_id, {}).get("docs", {})
        return [
            {"doc_id": k, "filename": v["filename"], "uploaded_at": v.get("uploaded_at", 0.0)}
            for k, v in docs.items()
        ]

    def get_doc_fullpath(self, session_id: str, doc_id: str) -> Tuple[Optional[str], Optional[str]]:
        doc = self.sessions.get(session_id, {}).get("docs", {}).get(doc_id)
        if not doc:
            return None, None
        return doc["path"], doc["filename"]

    def set_current_doc(self, session_id: str, doc_id: str) -> None:
        if doc_id not in self.sessions[session_id]["docs"]:
            raise KeyError("Doc not found")
        self.sessions[session_id]["current_doc_id"] = doc_id

    # 你之前的两个方法整理如下：
    def get_doc_path(self, session_id: str, doc_id: str) -> Optional[str]:
        doc = self.sessions.get(session_id, {}).get("docs", {}).get(doc_id)
        return doc["path"] if doc else None

    def pick_excel_for_session(self, session_id: str) -> Optional[str]:
        """优先当前文档；否则按上传时间挑选会话内最新的 .xlsx/.xls。"""
        sess = self.sessions.get(session_id)
        if not sess:
            return None

        cur_id = sess.get("current_doc_id")
        if cur_id:
            doc = sess["docs"].get(cur_id)
            if doc:
                p = doc["path"]
                if p.lower().endswith((".xlsx", ".xls")) and os.path.exists(p):
                    return p

        excel_docs = [
            v for v in sess["docs"].values()
            if v["path"].lower().endswith((".xlsx", ".xls")) and os.path.exists(v["path"])
        ]
        if not excel_docs:
            return None

        excel_docs.sort(key=lambda d: d.get("uploaded_at", 0), reverse=True)
        return excel_docs[0]["path"]

# 导出单例实例，路由里 import 这个
chat_service = ChatService()
