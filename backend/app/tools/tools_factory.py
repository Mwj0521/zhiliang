from langchain.tools import StructuredTool
from backend.app.tools.tools import (
    count_period_variable_wrapped, compare_variable_counts_wrapped,
    top_k_variables_wrapped, count_rows_in_period_wrapped,
    column_top_k_wrapped, count_column_value_wrapped, list_column_values_wrapped, error_tool
)
from backend.app.services.plotter import plot_chart
from backend.app.services.chat_service import chat_service
from backend.app.config import settings
from backend.app.schemas import (
    CountArgs, CompareArgs, TopKArgs, PeriodCountArgs,
    ColumnTopKArgs, ColumnValueCountArgs, ColumnValuesArgs, PlotChartArgs
)

sessions = chat_service.sessions  # 方便起见

def build_tools():
    return [
        StructuredTool.from_function(func=count_period_variable_wrapped, name="count_period_variable",
                                     description="统计指定年月下某列中变量出现的次数。如果被问到某某列总共有多少（时间模糊并且意思是全部时间），多次调用改工具并且汇总。仅在需要统计 Excel 列中变量出现次数时使用", args_schema=CountArgs, return_direct=False),
        StructuredTool.from_function(func=compare_variable_counts_wrapped, name="compare_variable_counts",
                                     description="比较两个不同年月下同一列同一变量出现次数的差值（period2 - period1）。仅在需要统计 Excel 列中不同变量出现次数差值时使用", args_schema=CompareArgs, return_direct=False),
        StructuredTool.from_function(func=top_k_variables_wrapped, name="top_k_variables",
                                     description="返回指定月份中出现次数最多的前 K 个取值及其计数。仅在需要统计 Excel 列中前K个取值时使用", args_schema=TopKArgs, return_direct=False),
        StructuredTool.from_function(func=count_rows_in_period_wrapped, name="count_rows_in_period",
                                     description="返回指定年月内的记录总数及所有行数据。仅在需要统计 Excel 列中记录总数及所有行数据使时使用", args_schema=PeriodCountArgs, return_direct=False),
        StructuredTool.from_function(func=column_top_k_wrapped, name="column_top_k",
                                     description="计某列中出现次数最多的前 k 个取值,请你注意，一定要在没有时间信息的情况下使用该工具，例如\"Offer列中的前6个变量\"，则可以调用该工具", args_schema=ColumnTopKArgs, return_direct=False),
        StructuredTool.from_function(func=count_column_value_wrapped, name="count_column_value",
                                     description="统计某列中特定取值的出现次数，请你注意，一定要在没有时间信息的情况下使用该工具，例如你需要获取某列中某个变量出现了多少次，则可以调用该工具", args_schema=ColumnValueCountArgs, return_direct=False),
        StructuredTool.from_function(func=lambda **kw: plot_chart(**kw, sessions=sessions, upload_dir=str(settings.UPLOAD_DIR)),
                                     name="plot_chart", 
                                     description=("请注意！！这个工具传入的表格标题等参数必须是全英文的，否则在画图的时候会出现乱码！！必须全英文！！"
            "请注意！！只用相对 URL /api/chat/sessions/.../docs/... ——来自你后端 plot_chart() 返回的 image_url，保证同源可取。正文里别再出现其它 ![...](...) 避免解析到外链；有多张图就多行并列写。"
            "请注意！！！使用本工具后，你得到的 image_url 已经是可以直接在前端显示的图片地址了。在回答中请直接使用 **同源相对路径**，不要改动或附加协议头。"
            "根据 labels 与 values 生成图表；"
            "chart_type 可选 bar|line|pie|bar3d|pie3d，默认为 bar；"
            "session_id 传当前会话可在前端显示图片"),
              args_schema=PlotChartArgs, return_direct=False),
    ]
