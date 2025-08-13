# # app/services/plotter.py
# import os, uuid, tempfile
# from typing import List, Optional
# from pyecharts.charts import Bar, Line, Pie
# from pyecharts.render import make_snapshot
# from snapshot_selenium import snapshot
# # ★ 新增：直接用你的全局对象
# from ..services.chat_service import chat_service
# from ..config import UPLOAD_DIR

# def plot_chart(labels: List[str], values: List[float], chart_type: str="bar",
#                title: Optional[str]=None, session_id: Optional[str]=None,
#                sessions=None, upload_dir: str="uploads") -> dict:
#     from pyecharts import options as opts
#     if len(labels) != len(values):
#         raise ValueError("labels 与 values 长度必须一致")

#     if chart_type == "line":
#         chart = Line().add_xaxis(labels).add_yaxis("", values, is_smooth=False, symbol="circle")
#     elif chart_type == "pie":
#         chart = Pie().add("", [list(z) for z in zip(labels, values)], radius="65%")
#     else:
#         chart = Bar().add_xaxis(labels).add_yaxis("", values)

#     tmp_dir = tempfile.mkdtemp()
#     png_path = os.path.join(tmp_dir, "tmp.png")
#     make_snapshot(snapshot, chart.render(), png_path)

#     image_url = None
#     sessions = chat_service.sessions
#     if session_id and sessions is not None and session_id in sessions:
#         session_dir = os.path.join(upload_dir, session_id)
#         os.makedirs(session_dir, exist_ok=True)
#         doc_id = str(uuid.uuid4())
#         filename = f"{doc_id}_chart.png"
#         save_path = os.path.join(session_dir, filename)
#         with open(png_path, "rb") as fsrc, open(save_path, "wb") as fdst:
#             fdst.write(fsrc.read())
#         sessions[session_id]["docs"][doc_id] = {
#             "filename": filename, "path": save_path, "uploaded_at": os.path.getmtime(save_path),
#         }
#         image_url = f"/api/chat/sessions/{session_id}/docs/{doc_id}"

#     return {"image_url": image_url, "labels": labels, "values": values}
# app/services/plotter.py
import os, uuid, tempfile, zlib
from typing import List, Optional
from pyecharts.charts import Bar, Line, Pie, Scatter
from pyecharts.render import make_snapshot
from snapshot_selenium import snapshot
from pyecharts import options as opts

# 直接用你的全局对象
from ..services.chat_service import chat_service
from ..config import UPLOAD_DIR

# 一组高区分度的配色（可自行增删）
_PALETTE = [
    "#5470C6", "#91CC75", "#FAC858", "#EE6666", "#73C0DE",
    "#3BA272", "#6B7A9A", "#A528DF", "#EA7CCC", "#2f4554",
    "#61a0a8", "#71280d", "#749f83", "#ca2246", "#bda29a",
]

def _color_for(label: str) -> str:
    """对同名 label 返回稳定颜色，不同 label 尽量不同。"""
    if not label:
        return _PALETTE[0]
    idx = zlib.adler32(str(label).encode("utf-8")) % len(_PALETTE)
    return _PALETTE[idx]

def _need_rotate(labels: List[str]) -> int:
    """根据标签数量/长度决定是否旋转 X 轴标签。"""
    if len(labels) > 8:
        return 30
    if any(len(str(x)) > 8 for x in labels):
        return 30
    return 0

def plot_chart(
    labels: List[str],
    values: List[float],
    chart_type: str = "bar",
    title: Optional[str] = None,
    session_id: Optional[str] = None,
    sessions=None,
    upload_dir: str = "uploads",
) -> dict:
    if len(labels) != len(values):
        raise ValueError("labels 与 values 长度必须一致")

    # 统一一些美化的全局选项
    rotate = _need_rotate(labels)
    common_global_opts = dict(
        title_opts=opts.TitleOpts(title=title or ""),
        tooltip_opts=opts.TooltipOpts(trigger="item"),
        toolbox_opts=opts.ToolboxOpts(is_show=True, feature={"saveAsImage": {}}),
        legend_opts=opts.LegendOpts(is_show=False),  # 单系列图例隐藏
    )

    if chart_type == "bar":
        # 每个柱子单独着色
        data = [
            opts.BarItem(
                name=str(labels[i]),
                value=values[i],
                itemstyle_opts=opts.ItemStyleOpts(color=_color_for(str(labels[i]))),
            )
            for i in range(len(labels))
        ]
        chart = (
            Bar()
            .add_xaxis([str(x) for x in labels])
            .add_yaxis("", data, category_gap="30%")
            .set_global_opts(
                **common_global_opts,
                xaxis_opts=opts.AxisOpts(
                    axislabel_opts=opts.LabelOpts(rotate=rotate)
                ),
                yaxis_opts=opts.AxisOpts(
                    splitline_opts=opts.SplitLineOpts(is_show=True)
                ),
            )
            .set_series_opts(
                label_opts=opts.LabelOpts(is_show=True, position="top", formatter="{c}")
            )
        )

    elif chart_type == "line":
        # 线条统一颜色 + 叠加一个散点图，用 label 颜色区分每个点
        chart = (
            Line()
            .add_xaxis([str(x) for x in labels])
            .add_yaxis(
                "",
                values,
                is_smooth=True,
                symbol="emptyCircle",
                symbol_size=8,
                linestyle_opts=opts.LineStyleOpts(width=2),
                areastyle_opts=opts.AreaStyleOpts(opacity=0.05),
            )
            .set_global_opts(
                **common_global_opts,
                xaxis_opts=opts.AxisOpts(
                    axislabel_opts=opts.LabelOpts(rotate=rotate)
                ),
                yaxis_opts=opts.AxisOpts(
                    splitline_opts=opts.SplitLineOpts(is_show=True)
                ),
            )
        )
        # 叠加彩色散点（每个点颜色随 label）
        scatter_points = [
            opts.ScatterItem(
                name=str(labels[i]),
                value=[str(labels[i]), values[i]],
                itemstyle_opts=opts.ItemStyleOpts(color=_color_for(str(labels[i]))),
            )
            for i in range(len(labels))
        ]
        scatter = (
            Scatter()
            .add_xaxis([str(x) for x in labels])
            .add_yaxis("", scatter_points, symbol_size=10)
        )
        chart.overlap(scatter)

    elif chart_type == "pie":
        # 饼图分片自动不同色；这里也按 label 指定 palette，保证稳定
        pairs = [list(z) for z in zip([str(x) for x in labels], values)]
        chart = (
            Pie()
            .add("", pairs, radius=["0%", "70%"], rosetype=None)
            .set_colors([_color_for(str(x)) for x in labels])
            .set_global_opts(**common_global_opts)
            .set_series_opts(
                label_opts=opts.LabelOpts(
                    is_show=True, formatter="{b}: {c} ({d}%)"
                )
            )
        )
    else:
        # 不认识的类型，退化为 bar
        data = [
            opts.BarItem(
                name=str(labels[i]),
                value=values[i],
                itemstyle_opts=opts.ItemStyleOpts(color=_color_for(str(labels[i]))),
            )
            for i in range(len(labels))
        ]
        chart = (
            Bar()
            .add_xaxis([str(x) for x in labels])
            .add_yaxis("", data)
            .set_global_opts(**common_global_opts)
        )

    # --- 渲染为 PNG ---
    tmp_dir = tempfile.mkdtemp()
    png_path = os.path.join(tmp_dir, "tmp.png")
    make_snapshot(snapshot, chart.render(), png_path)

    # --- 保存到会话目录并挂到 docs ---
    image_url = None
    # 优先使用全局 UPLOAD_DIR，除非显式传入 upload_dir
    upload_root = upload_dir or UPLOAD_DIR
    sessions = chat_service.sessions  # 使用你的全局会话池
    if session_id and sessions is not None and session_id in sessions:
        session_dir = os.path.join(upload_root, session_id)
        os.makedirs(session_dir, exist_ok=True)
        doc_id = str(uuid.uuid4())
        filename = f"{doc_id}_chart.png"
        save_path = os.path.join(session_dir, filename)
        with open(png_path, "rb") as fsrc, open(save_path, "wb") as fdst:
            fdst.write(fsrc.read())
        sessions[session_id]["docs"][doc_id] = {
            "filename": filename,
            "path": save_path,
            "uploaded_at": os.path.getmtime(save_path),
        }
        image_url = f"/api/chat/sessions/{session_id}/docs/{doc_id}"

    return {"image_url": image_url, "labels": labels, "values": values}

