"""Conservative, traceable observations for a single company diagnosis."""
from __future__ import annotations

import math
from collections.abc import Mapping
from src.china_stock import is_allowed_disclosure_url


def classify_evidence(history: Mapping | None, lanes: list[dict], industry: str = "") -> dict:
    result = {"positive": [], "negative": [], "conflicting": [], "unknown": []}
    points = history.get("points", []) if history else []
    if not points:
        result["unknown"].append("缺少已核验的多年财务数据，无法判断财务变化方向。")
    else:
        point = points[-1]
        year = point.get("period_year", "未知")
        source = point.get("source_url")
        source = source if isinstance(source, str) and is_allowed_disclosure_url(source) else None
        page = point.get("summary_page")
        values = {}
        for key, label in (("revenue_growth", "营业收入同比"), ("net_profit_growth", "归母净利润同比")):
            value = point.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                values[key] = value
                if value != 0:
                    result["positive" if value > 0 else "negative"].append({
                        "text": f"{year}年度{label} {value:.1%}；比较上年度相同口径数据，不代表未来趋势；请复核年报同期比较数及调整说明。",
                        "source_url": source, "page": page,
                    })
                else:
                    result["unknown"].append(f"{year}年{label}为零，未归入正面或负面。")
            else:
                result["unknown"].append(f"{year}年{label}缺失或不可计算。")
        if len(values) == 2 and values["revenue_growth"] * values["net_profit_growth"] < 0:
            result["conflicting"].append({
                "text": f"{year}年收入与归母净利润同比变化方向相反；这是指标分化，不等同于数据来源冲突，原因需查阅年报。",
                "source_url": source, "page": page,
            })
    for lane in lanes:
        if lane.get("status") != "verified":
            result["unknown"].append(f"{lane.get('label', '证据')}：{lane.get('limitation', '需要进一步核验。')}")
    result["unknown"].append("估值数据尚未接入可复核来源，无法判断估值水平。")
    result["unknown"].append("未自动核验不同来源之间的数值冲突；没有冲突记录不代表来源一致。")
    if any(term in industry for term in ("银行", "保险", "证券")):
        result["unknown"].append("金融机构指标应结合行业监管口径，通用现金流和负债比率不宜直接横向比较。")
    return result
