"""FinScribeX multi-agent financial reporting workflow.

The workflow uses LangGraph to coordinate specialist agents. Calculations are
performed with pandas/Python; Gemini is used only for narrative drafting.
"""
from __future__ import annotations

import json
import os
from typing import Any, TypedDict

import pandas as pd
from langgraph.graph import END, StateGraph


class ReportState(TypedDict, total=False):
    csv_text: str
    region: str
    period: str
    records: list[dict[str, Any]]
    analysis: dict[str, Any]
    narrative: str
    review: dict[str, Any]
    errors: list[str]
    log: list[str]


def _normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map common CSV header variants to the project's canonical names."""
    aliases = {
        "category": "Category", "account": "Category", "line_item": "Category",
        "actual": "Amount_Actual", "amount_actual": "Amount_Actual",
        "actual_amount": "Amount_Actual", "actuals": "Amount_Actual",
        "budget": "Amount_Budget", "amount_budget": "Amount_Budget",
        "budget_amount": "Amount_Budget", "planned": "Amount_Budget",
        "currency": "Currency",
    }
    rename = {}
    for col in df.columns:
        key = str(col).strip().lower().replace(" ", "_").replace("-", "_")
        if key in aliases:
            rename[col] = aliases[key]
    return df.rename(columns=rename)


def data_retrieval_agent(state: ReportState) -> dict:
    """Read and validate the uploaded CSV into structured records."""
    try:
        from io import StringIO
        df = pd.read_csv(StringIO(state["csv_text"]))
        df = _normalise_columns(df)
        required = {"Category", "Amount_Actual", "Amount_Budget"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(
                "CSV must contain Category, Amount_Actual and Amount_Budget columns. "
                f"Missing: {', '.join(sorted(missing))}"
            )
        df["Category"] = df["Category"].astype(str).str.strip()
        for col in ("Amount_Actual", "Amount_Budget"):
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(",", "", regex=False), errors="coerce")
        if df.empty:
            raise ValueError("The uploaded CSV contains no data rows.")
        if df[["Category", "Amount_Actual", "Amount_Budget"]].isna().any().any():
            raise ValueError("CSV contains blank categories or non-numeric actual/budget values.")
        if "Currency" not in df.columns:
            df["Currency"] = "USD"
        df["Currency"] = df["Currency"].fillna("USD").astype(str)
        return {
            "records": df.to_dict(orient="records"),
            "log": [f"Data Retrieval Agent: validated {len(df)} financial rows from uploaded CSV."],
        }
    except Exception as exc:
        return {"errors": [str(exc)], "log": [f"Data Retrieval Agent: validation failed: {exc}"]}


def analysis_agent(state: ReportState) -> dict:
    """Perform deterministic financial calculations using Pandas."""
    if state.get("errors"):
        return {}
    df = pd.DataFrame(state["records"])
    df = df.groupby(["Category", "Currency"], as_index=False)[["Amount_Actual", "Amount_Budget"]].sum()
    df["Variance"] = df["Amount_Actual"] - df["Amount_Budget"]
    df["Variance_Pct"] = df.apply(
        lambda row: (row["Variance"] / row["Amount_Budget"] * 100)
        if row["Amount_Budget"] != 0 else None, axis=1
    )

    by_category = {str(row["Category"]).strip().lower(): row for _, row in df.iterrows()}
    ebitda = None
    if all(key in by_category for key in ("revenue", "cogs", "opex")):
        ebitda = float(
            by_category["revenue"]["Amount_Actual"]
            - by_category["cogs"]["Amount_Actual"]
            - by_category["opex"]["Amount_Actual"]
        )
    total_actual = float(df["Amount_Actual"].sum())
    total_budget = float(df["Amount_Budget"].sum())
    total_variance = total_actual - total_budget
    metrics = {
        "row_count": int(len(df)),
        "total_actual": total_actual,
        "total_budget": total_budget,
        "total_variance": total_variance,
        "total_variance_pct": (total_variance / total_budget * 100) if total_budget else None,
        "ebitda": ebitda,
        "financial_health": "Healthy" if (ebitda if ebitda is not None else total_actual) >= 0 else "At Risk",
        "currency": str(df["Currency"].iloc[0]) if df["Currency"].nunique() == 1 else "Mixed",
        "table": [
            {
                "category": str(r["Category"]),
                "actual": float(r["Amount_Actual"]),
                "budget": float(r["Amount_Budget"]),
                "variance": float(r["Variance"]),
                "variance_pct": None if pd.isna(r["Variance_Pct"]) else float(r["Variance_Pct"]),
                "currency": str(r["Currency"]),
            }
            for _, r in df.iterrows()
        ],
    }
    return {"analysis": metrics, "log": ["Analysis Agent: calculated actual-vs-budget variances and available EBITDA using deterministic Pandas logic."]}


def _fallback_narrative(state: ReportState) -> str:
    a = state["analysis"]
    currency = a["currency"]
    lines = [
        f"Financial performance for {state.get('region', 'the selected region')} during {state.get('period', 'the selected period')} is summarised below.",
        f"Actual financial amounts total {a['total_actual']:,.2f} {currency}, compared with a budget of {a['total_budget']:,.2f} {currency}.",
        f"The overall variance is {a['total_variance']:,.2f} {currency} ({a['total_variance_pct']:.2f}%)." if a["total_variance_pct"] is not None else f"The overall variance is {a['total_variance']:,.2f} {currency}.",
    ]
    if a["ebitda"] is not None:
        lines.append(f"Calculated EBITDA (Revenue less COGS and OpEx) is {a['ebitda']:,.2f} {currency}.")
    lines.append(f"Based on the available figures, the preliminary status is {a['financial_health']}. Review material category-level variances before making decisions.")
    return "\n\n".join(lines)


def report_drafting_agent(state: ReportState) -> dict:
    """Use Gemini through LangChain when configured; otherwise draft locally."""
    if state.get("errors"):
        return {}
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return {"narrative": _fallback_narrative(state), "log": ["Report Drafting Agent: GEMINI_API_KEY not configured; generated a deterministic local draft."]}
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            google_api_key=api_key,
            temperature=0.2,
        )
        prompt_data = {
            "region": state.get("region", "Not specified"),
            "period": state.get("period", "Not specified"),
            "verified_calculations": state["analysis"],
        }
        response = llm.invoke([
            SystemMessage(content=(
                "You are a financial reporting analyst. Write a concise executive summary. "
                "Use only the supplied figures. Do not invent numbers, causes, forecasts, or company facts. "
                "Clearly distinguish favorable and unfavorable variances where the category context supports it. "
                "Mention that this is based only on the uploaded dataset."
            )),
            HumanMessage(content=json.dumps(prompt_data, default=str)),
        ])
        content = response.content
        if isinstance(content, list):
            content = "\n".join(str(part.get("text", part)) if isinstance(part, dict) else str(part) for part in content)
        narrative = str(content).strip()
        if not narrative:
            raise ValueError("Gemini returned an empty narrative.")
        return {"narrative": narrative, "log": ["Report Drafting Agent: generated executive narrative using Gemini via LangChain."]}
    except Exception as exc:
        return {
            "narrative": _fallback_narrative(state),
            "log": [f"Report Drafting Agent: Gemini call failed; used local fallback. Reason: {type(exc).__name__}: {exc}"],
        }


def compliance_review_agent(state: ReportState) -> dict:
    """Recompute key totals independently and verify analysis consistency."""
    if state.get("errors"):
        return {}
    df = pd.DataFrame(state["records"])
    recomputed_actual = float(df["Amount_Actual"].sum())
    recomputed_budget = float(df["Amount_Budget"].sum())
    analysis = state["analysis"]
    checks = {
        "actual_total_matches": abs(recomputed_actual - analysis["total_actual"]) < 0.000001,
        "budget_total_matches": abs(recomputed_budget - analysis["total_budget"]) < 0.000001,
        "variance_matches": abs((recomputed_actual - recomputed_budget) - analysis["total_variance"]) < 0.000001,
        "narrative_present": bool(state.get("narrative", "").strip()),
    }
    passed = all(checks.values())
    review = {
        "status": "PASSED" if passed else "NEEDS_REVIEW",
        "checks": checks,
        "message": "Deterministic totals and variance checks passed." if passed else "One or more verification checks failed.",
    }
    return {"review": review, "log": [f"Compliance Review Agent: {review['status']} ({sum(checks.values())}/{len(checks)} checks passed)."]}


def build_workflow():
    graph = StateGraph(ReportState)
    graph.add_node("data_retrieval_agent", data_retrieval_agent)
    graph.add_node("analysis_agent", analysis_agent)
    graph.add_node("report_drafting_agent", report_drafting_agent)
    graph.add_node("compliance_review_agent", compliance_review_agent)
    graph.set_entry_point("data_retrieval_agent")
    graph.add_edge("data_retrieval_agent", "analysis_agent")
    graph.add_edge("analysis_agent", "report_drafting_agent")
    graph.add_edge("report_drafting_agent", "compliance_review_agent")
    graph.add_edge("compliance_review_agent", END)
    return graph.compile()


class FinancialSupervisor:
    """Supervisor/orchestrator that executes the specialist-agent workflow."""
    def __init__(self):
        self.workflow = build_workflow()

    def process_csv(self, csv_text: str, region: str = "Not specified", period: str = "Not specified") -> ReportState:
        initial: ReportState = {
            "csv_text": csv_text,
            "region": region,
            "period": period,
            "log": [],
            "errors": [],
        }
        return self.workflow.invoke(initial)
