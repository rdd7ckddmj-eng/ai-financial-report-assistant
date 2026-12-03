"""Select research priorities without inferring missing financial facts."""

def select_diagnosis_focus(question: str, industry: str = "") -> dict:
    groups = {
        "财务与经营": ("收入", "利润", "现金", "经营", "财务", "盈利"),
        "估值": ("估值", "市盈率", "市净率", "贵", "便宜"),
        "行情与交易": ("行情", "股价", "波动", "成交", "回撤"),
        "行业与同行": ("行业", "同行", "竞争", "市场份额"),
        "公告与风险": ("公告", "事件", "风险", "诉讼", "处罚"),
    }
    matched = [name for name, words in groups.items() if any(word in question for word in words)]
    financial = any(word in industry for word in ("银行", "保险", "证券"))
    return {
        "dimensions": matched or list(groups),
        "question_recognised": bool(matched) or not question.strip(),
        "industry_note": (
            "金融机构的负债、现金流及盈利指标具有行业特殊性，需结合监管指标阅读。"
            if financial else "行业口径以已核验年报分类为准。" if industry else
            "行业尚未核验，暂按通用框架展示，需人工确认公司类型。"
        ),
    }
