# 入口：python -m uvicorn app.main:app --reload --port 8000
# main.py
from __future__ import annotations
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 你的 routers 目录与 main.py 同级
from backend.app.routers import upload, message, docs, analysis, chat_sessions
from backend.app.config import settings
import logging

logger = logging.getLogger(__name__)

app = FastAPI(title="Data Chat Backend", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router)
app.include_router(message.router)
app.include_router(docs.router)
app.include_router(analysis.router)
app.include_router(chat_sessions.router)

@app.get("/healthz")
def healthz():
    return {"ok": True}

if __name__ == "__main__":
    import uvicorn
    from fastapi.routing import APIRoute
    for r in app.router.routes:
        if isinstance(r, APIRoute):
            print(r.path, r.methods)
    if not settings.DASHSCOPE_API_KEY:
        logger.warning("DASHSCOPE_API_KEY 未设置，LLM/Embeddings 将无法使用。请在 .env 或环境变量中配置。")
    # 根目录启动时，用 main:app
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
