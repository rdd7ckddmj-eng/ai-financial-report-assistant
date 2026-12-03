from src.diagnosis_evidence import classify_evidence
from src.diagnosis_focus import select_diagnosis_focus
from src.diagnosis_llm import select_evidence_with_llm
from types import SimpleNamespace


def test_opposite_growth_is_presented_with_source_and_not_as_data_conflict():
    history = {"points": [{"period_year": 2024, "revenue": 100, "net_profit": 100},
                          {"period_year": 2025, "revenue": 110,
                           "net_profit": 80, "summary_page": 8,
                           "source_url": "https://static.cninfo.com.cn/finalpage/2026-04-01/1234567890.PDF"}]}
    result = classify_evidence(history, [])
    assert "10.0%" in result["positive"][0]["text"]
    assert "-20.0%" in result["negative"][0]["text"]
    assert "不等同于数据来源冲突" in result["conflicting"][0]["text"]
    assert result["positive"][0]["page"] == 8


def test_missing_and_nonfinite_data_never_become_positive():
    result = classify_evidence({"points": [{"revenue_growth": float("nan"), "net_profit_growth": None}]},
                               [{"label": "行情", "status": "unavailable", "limitation": "接口失败"}])
    assert not result["positive"] and not result["negative"]
    assert any("接口失败" in item for item in result["unknown"])
    assert any("估值" in item for item in result["unknown"])


def test_nonconsecutive_or_negative_base_cannot_be_described_as_yoy():
    result = classify_evidence({"points": [{"period_year": 2022, "revenue": 10, "net_profit": -2},
                                            {"period_year": 2025, "revenue": 20, "net_profit": 2}]}, [])
    assert not result["positive"] and not result["negative"]


def test_same_year_source_discrepancy_is_flagged_as_candidate():
    history = {"points": [{"period_year": 2025, "revenue": 1000, "net_profit": 500, "summary_page": 5}]}
    public = {"points": [{"period_year": 2025, "revenue": 1100, "net_profit": 500, "updated_date": "2026-04-01"}],
              "source_url": "https://emweb.securities.eastmoney.com/"}
    result = classify_evidence(history, [], public_history=public)
    assert len(result["conflicting"]) == 1
    assert "不能直接认定" in result["conflicting"][0]["text"]
    assert result["conflicting"][0]["candidate_updated_date"] == "2026-04-01"


def test_question_focus_and_unrecognised_fallback():
    assert select_diagnosis_focus("现金流如何", "银行")["dimensions"] == ["财务与经营"]
    assert "监管" in select_diagnosis_focus("现金流如何", "银行")["industry_note"]
    assert not select_diagnosis_focus("管理层是否诚信")['question_recognised']


def test_model_can_only_select_existing_evidence():
    client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text='{"ids":[1],"interpretation":"该观察仍需结合其他资料核验。","question":"相关变化的原因是什么？"}')))
    result = select_evidence_with_llm("风险", ["事实一", "事实二"], client=client)
    assert result['items'] == ["事实二"]
    assert result['interpretation'] == "该观察仍需结合其他资料核验。"
    client.responses.create = lambda **kwargs: SimpleNamespace(output_text='{"ids":[99]}')
    assert select_evidence_with_llm("风险", ["事实一"], client=client)['status'] == 'failed'
    client.responses.create = lambda **kwargs: SimpleNamespace(output_text='{"ids":[0],"interpretation":"建议买入","question":"为何？"}')
    assert select_evidence_with_llm("风险", ["事实一"], client=client)['status'] == 'failed'
    client.responses.create = lambda **kwargs: SimpleNamespace(output_text='{"ids":[0],"interpretation":"收入增长99%","question":"为何？"}')
    assert select_evidence_with_llm("风险", ["事实一"], client=client)['status'] == 'failed'
    client.responses.create = lambda **kwargs: SimpleNamespace(output_text='{"ids":[0,0],"interpretation":"需要核验。","question":"原因是什么？"}')
    assert select_evidence_with_llm("风险", ["事实一"], client=client)['status'] == 'failed'
    client.responses.create = lambda **kwargs: (_ for _ in ()).throw(TimeoutError())
    assert select_evidence_with_llm("风险", ["事实一"], client=client)['status'] == 'failed'


def test_real_company_history_renders_and_exports_without_network():
    from streamlit.testing.v1 import AppTest
    script = '''
from datetime import date
from src.china_stock import build_company_identity
from src.financial_history import load_verified_financial_history, select_financial_history_as_of
from src.comprehensive_research import build_comprehensive_research_brief
from src.app import _show_comprehensive_research_brief
history = select_financial_history_as_of(load_verified_financial_history("600519"), date(2026, 12, 3))
brief = build_comprehensive_research_brief(build_company_identity("600519", "贵州茅台"), financial_history=history, generated_on=date(2026, 12, 3))
_show_comprehensive_research_brief(brief, ["财务与经营"])
'''
    app = AppTest.from_string(script, default_timeout=30).run()
    assert not app.exception
    assert any("正反证据与未知" in item.value for item in app.markdown)
    assert len(app.download_button) == 2


def test_question_flow_exposes_evidence_and_exports(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    script = '''
import streamlit as st
from datetime import date
from src import app
from src.china_stock import build_company_identity
from src.financial_history import load_verified_financial_history, select_financial_history_as_of
from src.comprehensive_research import build_comprehensive_research_brief
company = build_company_identity("600519", "贵州茅台")
st.session_state["selected_company"] = company
st.session_state[app.COMPREHENSIVE_BRIEF_KEY] = build_comprehensive_research_brief(company, financial_history=select_financial_history_as_of(load_verified_financial_history("600519"), date(2026, 12, 3)), generated_on=date(2026, 12, 3))
app.render_comprehensive_research_page()
'''
    app = AppTest.from_string(script, default_timeout=30).run()
    assert not app.exception
    field = next(item for item in app.text_input if item.label == "你想重点了解什么？")
    field.set_value("利润和现金流变化如何").run()
    assert not app.exception
    assert any("财务与经营" in item.value for item in app.caption)
    assert len(app.download_button) == 2
    ai_button = next(item for item in app.button if item.label == "用 AI 选择相关证据")
    ai_button.click().run()
    assert not app.exception
    assert any("未配置模型" in item.value for item in app.info)
