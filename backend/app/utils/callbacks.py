# app/utils/callbacks.py
import json, re
from langchain.callbacks.base import BaseCallbackHandler

class ToolRefRecorder(BaseCallbackHandler):
    def __init__(self):
        self.refs = []
        self._current_tool = None
        self._current_input = None

    def on_tool_start(self, serialized, input_str, **kwargs):
        self._current_tool = serialized.get("name") if isinstance(serialized, dict) else None
        self._current_input = input_str

    def on_tool_end(self, output, **kwargs):
        s = str(output).strip()
        payload = None
        try:
            payload = json.loads(s)
        except Exception:
            m = re.search(r'Observation:\s*(\{.*\})', s, re.S)
            if m:
                try:
                    payload = json.loads(m.group(1))
                except Exception:
                    payload = {"raw": s}
            else:
                payload = {"raw": s}
        try:
            parsed_input = json.loads(self._current_input) if self._current_input else None
        except Exception:
            parsed_input = self._current_input
        img = payload.get("image_url") if isinstance(payload, dict) else None
        self.refs.append({"tool": self._current_tool, "input": parsed_input, "payload": payload, "image_url": img})
