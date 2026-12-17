from backend.agents.workflow import FinancialSupervisor


def test_financial_csv_workflow_without_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    csv = "Category,Amount_Actual,Amount_Budget,Currency\nRevenue,500000,480000,USD\nCOGS,200000,190000,USD\nOpEx,150000,140000,USD\nTax,30000,30000,USD\n"
    state = FinancialSupervisor().process_csv(csv, "EMEA", "Q4 2026")
    assert not state.get("errors")
    assert state["analysis"]["ebitda"] == 150000.0
    assert state["analysis"]["total_variance"] == 40000.0
    assert state["review"]["status"] == "PASSED"
    assert state["narrative"]
