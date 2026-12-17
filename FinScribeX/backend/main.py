from __future__ import annotations

import os
import uuid
from io import BytesIO
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

load_dotenv()

from backend.agents.workflow import FinancialSupervisor
from backend.services.pptx_generator import generate_financial_pptx

app = FastAPI(
    title="FinScribeX — AI-Powered Financial Report Engine",
    description="Upload a financial CSV, run a multi-agent analysis workflow, and download a PowerPoint report.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

REPORTS: dict[str, dict[str, Any]] = {}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@app.get("/health")
def health():
    return {
        "status": "ok",
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        "workflow": "LangGraph multi-agent financial reporting",
        "version": app.version,
    }


@app.get("/")
def root():
    return {"message": "Welcome to FinScribeX", "docs": "/docs", "health": "/health"}


@app.post("/api/reports/upload")
async def create_report(
    file: UploadFile = File(...),
    region: str = Form("Not specified"),
    period: str = Form("Not specified"),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="CSV exceeds the 10 MB upload limit.")
    try:
        csv_text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV must be UTF-8 encoded.")

    supervisor = FinancialSupervisor()
    state = supervisor.process_csv(csv_text, region=region, period=period)
    if state.get("errors"):
        raise HTTPException(status_code=422, detail=state["errors"])

    report_id = str(uuid.uuid4())
    report = {
        "report_id": report_id,
        "filename": file.filename,
        "region": region,
        "period": period,
        "analysis": state["analysis"],
        "narrative": state["narrative"],
        "review": state["review"],
        "agent_log": state.get("log", []),
    }
    REPORTS[report_id] = report
    return JSONResponse(report)


@app.get("/api/reports/{report_id}")
def get_report(report_id: str):
    report = REPORTS.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found. Create a report first.")
    return report


@app.get("/api/reports/{report_id}/pptx")
def download_powerpoint(report_id: str):
    report = REPORTS.get(report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Report not found. Create a report first.")
    pptx_bytes = generate_financial_pptx(report)
    filename = f"FinScribeX_{report['region'].replace(' ', '_')}_{report['period'].replace(' ', '_')}.pptx"
    return StreamingResponse(
        BytesIO(pptx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
