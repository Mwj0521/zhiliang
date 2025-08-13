# from fastapi import APIRouter, HTTPException
# from ..schemas import AnalyzeInSession
# from ..services.chat_service import chat_service
# from ..services.agent import write_to_long_term_memory
# from ..utils.callbacks import ToolRefRecorder
# import traceback, logging
# from ..utils.stripper import strip_agent_markup

# logger = logging.getLogger(__name__)
# router = APIRouter(prefix="/api/chat/sessions", tags=["analysis"])

# @router.post("/{session_id}/analyze")
# async def analyze_in_session(session_id: str, req: AnalyzeInSession):
#     # 1) 会话校验
#     if not chat_service.exists(session_id):
#         raise HTTPException(status_code=404, detail="Session not found")

#     # 2) 选择 Excel
#     if req.doc_id:
#         path, _ = chat_service.get_doc_fullpath(session_id, req.doc_id)
#         if not path:
#             raise HTTPException(status_code=404, detail="Doc not found")
#         file_path = path
#     else:
#         file_path = chat_service.pick_excel_for_session(session_id)

#     if not file_path:
#         raise HTTPException(status_code=400, detail="未找到可用的 Excel，请先在本会话上传文件。")

#     # 3) 安全地构造历史
#     sess = chat_service.sessions.get(session_id, {})
#     msgs = sess.get("messages", []) or []
#     history_lines = []
#     for m in msgs:
#         if isinstance(m, dict):
#             role = m.get("role")
#             content = m.get("content")
#             if role and content:
#                 history_lines.append(f"{role}: {content}")
#     history = "\n".join(history_lines)

#     # 4) 先记录用户消息
#     chat_service.add_message(session_id, role="user", content=req.command)

#     # 5) 执行 agent
#     manual_prompt = f"{history}\nUser: 文件路径是 {file_path}，{req.command}\n注意：若需要绘图，调用 plot_chart 时必须传入 session_id='{session_id}'。"
#     recorder = ToolRefRecorder()
#     try:
#         agent = sess.get("agent")
#         if agent is None:
#             raise RuntimeError("agent 未初始化")
#         result = agent.run(manual_prompt, callbacks=[recorder])
#         #write_to_long_term_memory(session_id, f"文件路径是 {file_path}，{req.command}", result)
#         try:
#             write_to_long_term_memory(session_id, f"文件路径是 {file_path}，{req.command}", result)
#         except Exception as e:
#             logger.warning("write_to_long_term_memory failed: %s", e)
#     except Exception as e:
#         logger.error("analyze failed:\n%s", traceback.format_exc())
#         result = f"分析出错: {e}"

#     # 6) 记录助手消息并返回
#     assistant_msg = {"role": "assistant", "content": result}
#     if recorder.refs:
#         assistant_msg["refs"] = recorder.refs
#     chat_service.add_message(session_id, message=assistant_msg)

#     return {
#         "result": result,
#         "refs": assistant_msg.get("refs"),
#         "assistant_msg": assistant_msg,
#     }

from fastapi import APIRouter, HTTPException
from ..schemas import AnalyzeInSession
from ..services.chat_service import chat_service
from ..services.agent import write_to_long_term_memory
from ..utils.callbacks import ToolRefRecorder
import traceback, logging
from ..utils.stripper import strip_agent_markup  # ✅ 用来清理 Thought/Action/Observation 等

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat/sessions", tags=["analysis"])

@router.post("/{session_id}/analyze")
async def analyze_in_session(session_id: str, req: AnalyzeInSession):
    # 1) 会话校验
    if not chat_service.exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")

    # 2) 选择 Excel
    if req.doc_id:
        path, _ = chat_service.get_doc_fullpath(session_id, req.doc_id)
        if not path:
            raise HTTPException(status_code=404, detail="Doc not found")
        file_path = path
    else:
        file_path = chat_service.pick_excel_for_session(session_id)

    if not file_path:
        raise HTTPException(status_code=400, detail="未找到可用的 Excel，请先在本会话上传文件。")

    # 3) 构造更短历史：摘要 + 最近 8 条（并清理内部标记）
    sess = chat_service.sessions.get(session_id, {})
    agent = sess.get("agent")

    # 如果你实现了 summarize_if_needed，这里尝试触发；未实现也不会报错
    try:
        if agent is not None and hasattr(chat_service, "summarize_if_needed"):
            llm_ref = getattr(agent, "llm", None)
            if llm_ref is not None:
                chat_service.summarize_if_needed(session_id, llm_ref)
    except Exception as _:
        # 摘要失败不影响主流程
        pass

    # 只取最近 8 条
    raw_msgs = (sess.get("messages") or [])[-8:]

    history_parts = []
    pinned = sess.get("pinned_summary")
    if pinned:
        history_parts.append(f"[摘要]\n{pinned}")

    for m in raw_msgs:
        if not isinstance(m, dict):
            continue
        role = m.get("role")
        content = m.get("content")
        if not role or not content:
            continue
        # 清理 Agent 内部格式（Thought/Action/Observation等）
        try:
            content = strip_agent_markup(str(content))
        except Exception:
            content = str(content)
        history_parts.append(f"{role}: {content}")

    history = "\n".join(history_parts)

    # 4) 先记录用户消息
    chat_service.add_message(session_id, role="user", content=req.command)

    # 5) 执行 agent
    manual_prompt = (
        f"{history}\n"
        f"User: 文件路径是 {file_path}，{req.command}\n"
        f"注意：若需要绘图，调用 plot_chart 时必须传入 session_id='{session_id}'。"
    )
    recorder = ToolRefRecorder()
    try:
        if agent is None:
            raise RuntimeError("agent 未初始化")
        result = agent.run(manual_prompt, callbacks=[recorder])

        # 可选：长期记忆失败也不影响主流程
        try:
            write_to_long_term_memory(session_id, f"文件路径是 {file_path}，{req.command}", result)
        except Exception as e:
            logger.warning("write_to_long_term_memory failed: %s", e)
    except Exception as e:
        logger.error("analyze failed:\n%s", traceback.format_exc())
        result = f"分析出错: {e}"

    # 6) 记录助手消息并返回
    assistant_msg = {"role": "assistant", "content": result}
    if recorder.refs:
        assistant_msg["refs"] = recorder.refs
    chat_service.add_message(session_id, message=assistant_msg)

    return {
        "result": result,
        "refs": assistant_msg.get("refs"),
        "assistant_msg": assistant_msg,
    }
