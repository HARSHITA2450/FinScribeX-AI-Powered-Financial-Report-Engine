# FinScribeX — AI-Powered Financial Report Engine

FinScribeX accepts a structured financial CSV, processes actual-versus-budget data with Pandas, coordinates specialist agents using LangGraph, drafts an executive summary with Gemini through LangChain (when an API key is configured), verifies key calculations independently, and generates a downloadable PowerPoint report.

## Architecture

```text
CSV upload -> FastAPI -> Financial Supervisor (LangGraph)
                          |
                          +--> Data Retrieval Agent (CSV validation / normalization)
                          +--> Analysis Agent (Pandas: variance / EBITDA)
                          +--> Report Drafting Agent (LangChain + Gemini)
                          +--> Compliance Review Agent (independent numeric checks)
                          |
                          +--> PowerPoint generator (python-pptx)
```

The specialist agents are deliberately scoped: financial calculations are deterministic Python/Pandas operations; Gemini is used for narrative generation, not arithmetic. The review agent independently recomputes totals and variance checks. This is a prototype and is not a substitute for an audited financial system.

## Requirements

- Python 3.10+
- Optional Gemini API key for AI-generated narrative. Without it, the app uses a local deterministic narrative so the API and report generation can still be demonstrated.

## Run on Windows PowerShell

From the `FinScribeX` project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

If using Gemini, add your own key to `.env`:

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.0-flash
```

Do not commit `.env` or API keys to GitHub. Then start the API:

```powershell
uvicorn backend.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs` for Swagger UI.

In a second terminal, serve the frontend:

```powershell
cd frontend
py -m http.server 5173
```

Open `http://127.0.0.1:5173`.

## Demo CSV

Use `sample_data/quarterly_financials.csv`. Required columns:

- `Category`
- `Amount_Actual`
- `Amount_Budget`

`Currency` is optional. Category names `Revenue`, `COGS`, and `OpEx` enable the EBITDA calculation `Revenue - COGS - OpEx`.

## API endpoints

- `GET /health` — health and Gemini configuration status.
- `POST /api/reports/upload` — multipart form with `file`, `region`, and `period`.
- `GET /api/reports/{report_id}` — retrieve the JSON report.
- `GET /api/reports/{report_id}/pptx` — download the generated PowerPoint.

## How to test

1. Start the backend and open `/docs`.
2. Expand `POST /api/reports/upload` and select **Try it out**.
3. Upload `sample_data/quarterly_financials.csv`; enter a region and period.
4. Execute. The response includes financial metrics, narrative, compliance checks, and agent execution log.
5. Open the returned `report_id` download endpoint to retrieve the PowerPoint.

## Important scope and limitations

- The supplied demo CSV is sample data. The application does not connect to a real ERP or general ledger.
- The in-memory report store resets when the server restarts and is intended for local demonstration.
- Gemini narrative output can vary. Financial calculations and verification are performed in code.
- The compliance agent verifies totals and variance consistency; it does not perform a full accounting-policy or regulatory audit.
- The workflow is sequentially orchestrated by LangGraph. It is not a production multi-agent finance platform.

## Attribution

This implementation is a FinScribeX-focused adaptation built for CSV-based financial reporting. The separately supplied Equity Research Agent repository was used as a reference for local FastAPI/LangGraph project structure and report-download patterns; its equity research code and stock-analysis workflow are not represented as FinScribeX functionality. Retain the original repository's license and attribution if you reuse any of its code in future changes.
