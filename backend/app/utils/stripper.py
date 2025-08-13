import json, re

def strip_agent_markup(s: str) -> str:
    if not isinstance(s, str):
        return s

    # 1) 如果模型返回了 {"action": "Final Answer", "action_input": "..."} 结构，直接取 action_input
    try:
        # 粗暴找第一个花括号 JSON
        m = re.search(r"\{[\s\S]*\}", s)
        if m:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict) and str(obj.get("action", "")).lower() == "final answer":
                ai = obj.get("action_input", "")
                # 去掉可能的 markdown 代码块包裹
                ai = re.sub(r"^```[\s\S]*?```$", "", str(ai), flags=re.S).strip()
                return ai
    except Exception:
        pass

    # 2) 若包含 "Final Answer:" 标记，取其后的内容
    if "Final Answer" in s:
        part = s.split("Final Answer", 1)[1]
        part = part.split(":", 1)[-1]
        return part.strip()

    # 3) 否则保留 Action 之前的自然语言，并清理 Thought 行和代码块
    s = s.split("Action:", 1)[0]
    s = re.sub(r"(?m)^Thought:.*\n?", "", s)          # 去掉 Thought: 行
    s = re.sub(r"```[\s\S]*?```", "", s)              # 去掉代码块（常见 Action JSON）
    return s.strip()
