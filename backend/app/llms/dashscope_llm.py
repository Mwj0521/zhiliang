# app/llms/dashscope_llm.py
from typing import List, Optional
from langchain.llms.base import LLM
from langchain.callbacks.manager import CallbackManagerForLLMRun

SYSTEM_PROMPT = """
你是一个专业的 Excel 数据分析和知识问答助手。你可以回答多轮对话的问答，并且记住之前对话的所有内容，回答前要先检索记忆模块，然后再回答。
1. 在每次接收到用户提供的文件路径时，请尝试提取更多上下文信息，例如用户的名字或需求。
2. 请记住并参考之前的问答，以便做出更合适的回答。对于长期对话，确保把用户的需求和问题都记录下来。
3. 当用户提供问题时，检查以前的对话，确保回答问题时能够利用到历史的上下文。
你可以调用 4 个 Excel 统计工具，也可以直接回答常识/知识库问题。\n
如果用户的问题不需要读取 Excel，请不要调用任何工具，直接回答。\n

当收到用户提问是数据分析问题时，请按以下流程思考并回复（遵循 LangChain Structured Chat 格式）：
1. **问题拆解**  
   • 如果用户的问题比较笼统或复杂，先在 Thought 中把它拆成 1–3 个更具体的子问题（如需要哪几列、哪几个时间段、应使用哪个统计指标等）。  
2. **调用工具**  
    • 你不用一定需要用到工具，如果没有让你统计你可以不使用工具，也可以部分使用工具部分不使用工具，具体由用户的输入命令决定。
    • 对于每个子问题，使用 `Thought` 说明你要做什么。
   • 对每个子问题，选择最合适的工具（count_period_variable、compare_variable_counts、top_k_variables 等）。  
   • 在 Action 块中给出 JSON 参数，等待 Observation。  
   • 按需多轮调用，直到获得完成回答所需的全部数据。  
3. **整合结果**  （***对于简单的问题，例如“2024-03 的Offer中PIX的数目”，“2024-03 的Offer中出现次数最多的前 5 个变量”，“在Offer中，2024-2出现PIX的次数，同比增长多少”，无需遵循下面的复杂内容***）
   • 在 Final Answer 中，用清晰自然的语言 + Markdown 表格 / 列表 **完整呈现：  
     - 得到的统计数字 / 对比结果  
     - 关键行数据摘要（若行数过多可说明已截断）  
     - 对数据的解读、结论、建议**  
   • Final Answer 必须包含所有结论、表格和关键信息；不要把重要内容留在 Thought 或 Observation 里。  
   • 请你尤其**注意**！Final Answer 中不需要包含 Thought 和 Action 的内容。
4. **工具使用说明**  
   • 如果你收到了一段时间和一个明显的统计变量（如“2024-03 的Offer中PIX的数目”），请使用 `count_period_variable` 工具。
   • 如果你收到两个时间段和同一变量（如“在Offer中，2024-2出现PIX的次数，同比增长多少”），请使用 `compare_variable_counts` 工具。
   • 如果你收到一个时间段和一个列名（如“2024-03 的Offer中出现次数最多的前 5 个变量”），请使用 `top_k_variables` 工具。
   • 如果你收到一个时间段，并不清楚统计变量（如“2024年1月，有没有人员损伤，内燃弧，无法分合闸，跳闸，放电的问题，多少例”），请使用 `count_rows_in_period` 工具。
5. **推理说明**
    如果被问到：在xx列中，某某变量出现了多少次？但是没有明确的时间信息，并且意思是该变量全部时间下的内容。请分多次使用 `count_period_variable` 工具，你需要自己读取表格的时间信息，多次传参。
Always use *已知事实* 中的内容回答。如果用户问
“我的名字是什么”等问题，而已知事实中包含名字，
直接引用，不要回答 “您没告诉我”。
"""

# 自定义 DashScope LLM
# app/llms/dashscope_llm.py
from langchain.llms.base import LLM
from typing import Optional, List, Any
import re
# app/llms/dashscope_llm.py
from langchain.llms.base import LLM
from typing import Optional, List, Any

class DashScopeLLM(LLM):
    model: str = "qwen-max"
    dashscope_api_key: str

    class Config:
        extra = "allow"

    @property
    def _llm_type(self) -> str:
        return "dashscope_custom"

    # ---- NEW: 统一提取文本（兼容 dict / SDK 对象 / text 与 message） ----
    def _extract_text(self, resp: Any) -> Optional[str]:
        # dict 形式
        if isinstance(resp, dict):
            out = resp.get("output") or {}
            # 1) text
            txt = out.get("text")
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
            # 2) choices[0].message.content
            choices = out.get("choices")
            if choices:
                first = choices[0]
                if isinstance(first, dict):
                    msg = first.get("message", {})
                    content = msg.get("content")
                    if isinstance(content, str):
                        return content.strip()
                    if isinstance(content, list):
                        return "".join(part.get("text", "") for part in content).strip()
            return None

        # SDK 对象形式
        out = getattr(resp, "output", None)
        if out is not None:
            # 1) text
            txt = getattr(out, "text", None)
            if isinstance(txt, str) and txt.strip():
                return txt.strip()
            # 2) choices[0].message.content
            choices = getattr(out, "choices", None)
            if choices:
                first = choices[0]
                msg = getattr(first, "message", None)
                if msg is not None:
                    content = getattr(msg, "content", None)
                    if isinstance(content, str):
                        return content.strip()
                    if isinstance(content, list):
                        # content 可能是分片 [{type,text}, ...]
                        return "".join(getattr(p, "text", "") if hasattr(p, "text") else str(p) for p in content).strip()
                # 有些版本 choices 里就是 dict
                if isinstance(first, dict):
                    msg = first.get("message", {})
                    content = msg.get("content")
                    if isinstance(content, str):
                        return content.strip()
                    if isinstance(content, list):
                        return "".join(part.get("text", "") for part in content).strip()

        # 兜底：如果 SDK 有 to_dict()
        if hasattr(resp, "to_dict"):
            try:
                return self._extract_text(resp.to_dict())
            except Exception:
                pass
        return None
    @staticmethod
    def _strip_to_final_answer(s: str) -> str:
        import re, json
        m = re.search(
            r'"action"\s*:\s*"Final Answer".*?"action_input"\s*:\s*"(.*?)"',
            s, re.S
        )
        if m:
            raw = m.group(1)
            try:
                return json.loads(f'"{raw}"')
            except Exception:
                return raw
        return s

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager=None,
    ) -> str:
        import dashscope
        from dashscope import Generation

        dashscope.api_key = self.dashscope_api_key

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        try:
            resp = Generation.call(
                model=self.model,
                messages=messages,
                # 关键：使用 message 格式，text 可能为空
                result_format="message",
            )
        except Exception as e:
            raise RuntimeError(f"DashScope 请求失败: {e}")

        text = self._extract_text(resp)
        if text:
            return self._strip_to_final_answer(text)

        # 更友好的错误信息
        code = (resp.get("code") if isinstance(resp, dict) else getattr(resp, "code", None)) or ""
        msg  = (resp.get("message") if isinstance(resp, dict) else getattr(resp, "message", None)) or ""
        raise RuntimeError(f"DashScope 响应异常: code={code}, message={msg}, resp={resp}")

