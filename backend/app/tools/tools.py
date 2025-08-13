# backend/app/tools/tool.py
import json, re
from typing import Any, List, Tuple, Optional, Dict
import pandas as pd
from pydantic import BaseModel, Field

def error_tool(args: dict) -> str:
    return f"错误：{args.get('message', '未知错误')}"

def column_top_k(
    file_path: str,
    sheet_name: Any,
    column: str,
    k: int = 10,
) -> List[Tuple[Any, int]]:
    df = pd.read_excel(file_path, sheet_name=sheet_name)
    vc = (
        df[column]
        .astype(str)                    # 统一转字符串
        .str.strip()                    # 去首尾空格
        .str.lower()                    # 不区分大小写
        .value_counts(dropna=True)
        .head(k)
    )
    return list(zip(vc.index.tolist(), vc.values.tolist()))

def column_top_k_wrapped(**kwargs) -> str:
    return json.dumps(
        {"topk": column_top_k(**kwargs), **kwargs},
        ensure_ascii=False,
    )
class ColumnValueCountArgs(BaseModel):
    file_path: str
    sheet_name: Any = 0
    column: str
    value: Any

def count_column_value(
    file_path: str,
    sheet_name: Any,
    column: str,
    value: Any,
) -> int:
    df = pd.read_excel(file_path, sheet_name=sheet_name)
    mask = df[column].astype(str).str.contains(str(value), case=False, na=False)
    return int(mask.sum())

def count_column_value_wrapped(**kwargs) -> str:
    return json.dumps(
        {"count": count_column_value(**kwargs), **kwargs},
        ensure_ascii=False,
    )

def list_column_values(
    file_path: str,
    sheet_name: Any,
    column: str,
) -> List[Any]:
    df = pd.read_excel(file_path, sheet_name=sheet_name)
    return df[column].dropna().tolist()

def list_column_values_wrapped(**kwargs) -> str:
    values = list_column_values(**kwargs)
    return json.dumps({"values": values, **kwargs}, ensure_ascii=False)

def _clean_month_str(s: str) -> str:
    """把 '2024年3月' / '2024-3月' / '2024/03' 等转成 '2024-03'。"""
    s = str(s)
    s = re.sub(r"[年月/]", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    y, m, *_ = (s.split("-") + ["01"])
    return f"{y}-{m.zfill(2)}"

def _load_and_filter(
    file_path: str,
    sheet_name: Any,
    date_column: str,
    period: str,
) -> pd.DataFrame:
    """读取 Excel→清洗日期→筛选指定年月后返回 DataFrame，date_column 匹配忽略大小写。"""
    # 1. 读取原始表
    df = pd.read_excel(file_path, sheet_name=sheet_name)

    # 2. 构建小写列名映射，方便忽略大小写查找
    col_map = {col.lower(): col for col in df.columns}
    key = date_column.lower()
    if key not in col_map:
        raise KeyError(f"日期列 '{date_column}'（忽略大小写后）不存在")
    actual_col = col_map[key]

    # 3. 清洗并转换为 datetime（%Y-%m）
    df[actual_col] = (
        df[actual_col]
        .astype(str)
        .map(_clean_month_str)
        .pipe(pd.to_datetime, format="%Y-%m")
    )

    # 4. 构造 period 的 datetime，按月份筛选
    period_dt = pd.to_datetime(period, format="%Y-%m")
    return df.loc[
        df[actual_col].dt.to_period("M") == period_dt.to_period("M")
    ]

def _match_rows(
    df: pd.DataFrame,
    column: str,
    regex: re.Pattern,
) -> pd.DataFrame:
    """返回包含 variable 的行（支持整表搜索）。"""
    if column in df.columns:
        mask = df[column].astype(str).str.contains(regex, na=False)
        return df.loc[mask]
    # 列名不存在 → 全表搜索
    mask = df.apply(lambda r: any(regex.search(str(x)) for x in r), axis=1)
    return df.loc[mask]

def _df_rows_to_str_records(df: pd.DataFrame) -> List[dict]:
    """将 DataFrame 转成字符串化的 records 列表，便于 JSON 序列化。"""
    return df.astype(str).to_dict(orient="records")

# ---------- 1) 单月计数 ----------
def count_period_variable_occurrences(
    file_path: str,
    sheet_name: Any,
    date_column: str,
    period: str,
    column: str,
    variable: Any,
) -> Tuple[int, List[dict]]:
    df_period = _load_and_filter(file_path, sheet_name, date_column, period)
    regex = re.compile(re.escape(str(variable)), re.IGNORECASE)
    df_hit = _match_rows(df_period, column, regex)
    return len(df_hit), _df_rows_to_str_records(df_hit)

def count_period_variable_wrapped(**kwargs) -> str:
    cnt, rows = count_period_variable_occurrences(**kwargs)
    payload = {
        "period": kwargs["period"],
        "column": kwargs["column"],
        "variable": kwargs["variable"],
        "count": cnt,
        "rows": rows,          # 整行内容
    }
    return json.dumps(payload, ensure_ascii=False)

# ---------- 2) 双月对比 ----------
def compare_period_variable_counts(
    file_path: str,
    sheet_name: Any,
    date_column: str,
    column: str,
    variable: Any,
    period1: str,
    period2: str,
) -> Tuple[int, List[dict], int, List[dict], int]:
    c1, rows1 = count_period_variable_occurrences(
        file_path, sheet_name, date_column, period1, column, variable
    )
    c2, rows2 = count_period_variable_occurrences(
        file_path, sheet_name, date_column, period2, column, variable
    )
    return c1, rows1, c2, rows2, c2 - c1

def compare_variable_counts_wrapped(**kwargs) -> str:
    c1, rows1, c2, rows2, diff = compare_period_variable_counts(**kwargs)
    payload = {
        "period1": kwargs["period1"], "count1": c1, "rows1": rows1,
        "period2": kwargs["period2"], "count2": c2, "rows2": rows2,
        "diff": diff
    }
    return json.dumps(payload, ensure_ascii=False)

# ---------- 3) 月内 Top‑K ----------
def top_k_variables_in_period(
    file_path: str,
    sheet_name: Any,
    date_column: str,
    period: str,
    column: str,
    k: int,
) -> Tuple[List[Tuple[Any, int]], List[dict]]:
    df_period = _load_and_filter(file_path, sheet_name, date_column, period)
    counts = df_period[column].value_counts().head(k)
    # 只返回命中前 K 的行
    top_values = set(counts.index.tolist())
    df_hit = df_period[df_period[column].isin(top_values)]
    return list(counts.items()), _df_rows_to_str_records(df_hit)

def top_k_variables_wrapped(**kwargs) -> str:
    topk, rows = top_k_variables_in_period(**kwargs)
    payload = {
        "period": kwargs["period"],
        "column": kwargs["column"],
        "top_k": topk,
        "rows": rows
    }
    return json.dumps(payload, ensure_ascii=False)

# ---------- 4) 仅按时间统计 ----------
def count_rows_in_period(
    file_path: str,
    sheet_name: Any,
    date_column: str,
    period: str,
) -> Tuple[int, List[dict]]:
    df_period = _load_and_filter(file_path, sheet_name, date_column, period)
    return len(df_period), _df_rows_to_str_records(df_period)

def count_rows_in_period_wrapped(**kwargs) -> str:
    cnt, rows = count_rows_in_period(**kwargs)
    payload = {
        "period": kwargs["period"],
        "count":  cnt,
        "rows":   rows           # 截断逻辑同 _df_rows_to_str_records
    }
    return json.dumps(payload, ensure_ascii=False)
