# app/schemas.py
from typing import Any, Optional,List, Literal
from pydantic import BaseModel, Field

# ——— 通用模型 ———
class Command(BaseModel):
    command: str

# ——— 会话相关 ———
class SessionResponse(BaseModel):
    session_id: str
    name: str

class RenameReq(BaseModel):
    name: str

# ——— 聊天消息 ———
class ChatMessage(BaseModel):
    role: str              # "user" or "assistant"
    content: str

# ——— 分析接口 ———
class AnalyzeInSession(BaseModel):
    command: str
    doc_id: Optional[str]    = None   # 指定分析的文档 ID
    sheet_name: Optional[Any] = 0      # Excel 的 sheet 索引或名称
    date_column: Optional[str] = None  # 如果要做时间过滤，需要传

# 工具调用参数（从你原来的 tools 里搬过来）
# ---------- 0) 参数模型 ----------
class PeriodCountArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    date_column: str
    period: str = Field(..., pattern=r"^\d{4}-\d{1,2}$")  # YYYY-MM

class CountArgs(BaseModel):
    file_path: str = Field(..., description="Excel 文件绝对路径")
    sheet_name: Any = Field(0, description="工作表索引或名称")
    date_column: str = Field(..., description="日期列列名，例如 '年月'")
    period: str = Field(..., pattern=r"^\d{4}-\d{1,2}$", description="YYYY-M 或 YYYY-MM")
    column: str = Field(..., description="要统计的列名")
    variable: Any = Field(..., description="要统计的取值")

class CompareArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    date_column: str
    column: str
    variable: Any
    period1: str = Field(..., pattern=r"^\d{4}-\d{1,2}$")
    period2: str = Field(..., pattern=r"^\d{4}-\d{1,2}$")


class TopKArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    date_column: str
    period: str = Field(..., pattern=r"^\d{4}-\d{1,2}$")
    column: str
    k: int = Field(..., ge=1, le=50)

class ColumnValuesArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    column: str

class ColumnTopKArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    column: str
    k: int = 10

# 上传接口
class UploadResponse(BaseModel):
    status: str
    file_path: str

class ColumnValueCountArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    column: str
    value: Any

# 文档上传 / 列表 / 获取
class UploadDocResponse(BaseModel):
    doc_id: str
    filename: str

class ListDocsResponseItem(BaseModel):
    doc_id: str
    filename: str
    uploaded_at: float

# 设定当前文档
class SetCurrentDocReq(BaseModel):
    doc_id: str

class AnalyzeResponse(BaseModel):
    result: str
    refs: Any = None
    assistant_msg: Any

# ——— 绘图工具所需的参数模型 ———
class PlotChartArgs(BaseModel):
    labels: List[str]
    values: List[float]
    chart_type: Literal["bar", "line", "pie", "bar3d", "pie3d"] = "bar"
    title: Optional[str] = None
    # 建议传当前会话 id，生成可直接在前端显示的相对路径
    session_id: Optional[str] = None