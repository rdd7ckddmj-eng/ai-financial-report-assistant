"""Conservative, traceable observations for a single company diagnosis."""
from __future__ import annotations

import math
from collections.abc import Mapping
from src.china_stock import is_allowed_disclosure_url


def classify_evidence(history: Mapping | None, lanes: list[dict], industry: str = "", public_history: Mapping | None = None) -> dict:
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
        previous = points[-2] if len(points) > 1 else None
        for key, label in (("revenue", "营业收入同比"), ("net_profit", "归母净利润同比")):
            current = point.get(key)
            base = previous.get(key) if previous else None
            comparable = (previous is not None and isinstance(year, int)
                          and previous.get("period_year") == year - 1
                          and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (current, base))
                          and base > 0)
            if comparable:
                value = current / base - 1
                if not math.isfinite(value):
                    result["unknown"].append(f"{year}年{label}计算溢出，需核验原始金额。")
                    continue
                values[key] = value
                if value != 0:
                    result["positive" if value > 0 else "negative"].append({
                        "text": f"{year}年度{label} {value:.1%}，本期 {current:,.2f} 元，上期 {base:,.2f} 元；计算为本期÷上期−1。数据版本或口径可能调整，需复核年报。",
                        "source_url": source, "page": page,
                        "previous_source_url": previous.get("source_url") if isinstance(previous.get("source_url"), str) and is_allowed_disclosure_url(previous.get("source_url")) else None,
                        "previous_page": previous.get("summary_page"),
                    })
                else:
                    result["unknown"].append(f"{year}年{label}为零，未归入正面或负面。")
            else:
                result["unknown"].append(f"{year}年{label}缺失或不可计算。")
        if len(values) == 2 and values["revenue"] * values["net_profit"] < 0:
            result["conflicting"].append({
                "text": f"{year}年收入与归母净利润同比变化方向相反；这是指标分化，不等同于数据来源冲突，原因需查阅年报。",
                "source_url": source, "page": page,
            })
    for lane in lanes:
        if lane.get("status") != "verified":
            result["unknown"].append(f"{lane.get('label', '证据')}：{lane.get('limitation', '需要进一步核验。')}")
    result["unknown"].append("估值数据尚未接入可复核来源，无法判断估值水平。")
    official_points = {p.get("period_year"): p for p in points}
    compared = 0
    for candidate in (public_history or {}).get("points", []):
        year = candidate.get("period_year")
        official = official_points.get(year)
        if not official:
            continue
        for field, label in (("revenue", "营业收入"), ("net_profit", "归母净利润")):
            a, b = official.get(field), candidate.get(field)
            if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (a, b)):
                continue
            compared += 1
            if abs(a - b) > max(1.0, abs(a) * 0.01):
                official_url = official.get("source_url")
                if not isinstance(official_url, str) or not is_allowed_disclosure_url(official_url):
                    official_url = None
                result["conflicting"].append({
                    "text": f"{year}年{label}：年报核验值 {a:,.0f} 元；公开源候选值 {b:,.0f} 元，差异超过年报值的 1%。可能涉及重述、单位或口径，须人工核对，不能直接认定哪一方错误。",
                    "source_url": official_url, "page": official.get("summary_page"),
                    "candidate_source_url": (public_history or {}).get("source_url"),
                    "candidate_updated_date": candidate.get("updated_date"),
                })
    if not compared:
        result["unknown"].append("未取得可比较的同年年报和公开源字段，无法核验来源间数值差异。")
    else:
        result["unknown"].append(f"已比较 {compared} 个同年同名字段；未触发差异不代表所有来源或口径一致。")
    if any(term in industry for term in ("银行", "保险", "证券")):
        result["unknown"].append("金融机构指标应结合行业监管口径，通用现金流和负债比率不宜直接横向比较。")
    return result
