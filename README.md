# GRC360 — AI-Powered Enterprise Governance, Risk & Compliance Management System

Full-stack **React + TypeScript + Vite + Tailwind CSS + Recharts** and **Python + FastAPI + SQLAlchemy + ReportLab** enterprise GRC platform supporting **8 backend-enforced RBAC roles**, **6 compliance frameworks** (`ISO 27001:2022`, `NIST CSF 2.0`, `SOC 2`, `GDPR`, `CIS Controls v8.1`, `ISO 27005`), **32+ relational entities** with strict organization-level isolation, **4 human-in-the-loop AI assistants**, and **PDF / Excel executive reporting**.

## Quick Start (Local)

1. **Install frontend dependencies (once):**
   ```powershell
   cd E:\grc360\frontend
   npm install
   ```
2. **Launch Backend + Frontend:**
   ```powershell
   cd E:\grc360
   .\start_grc360.ps1
   ```
   - Frontend UI: `http://127.0.0.1:5173`
   - FastAPI Swagger Docs: `http://127.0.0.1:8000/docs`
   - Automated Tests: `cd E:\grc360\backend && python -m pytest tests/test_grc360.py -v`

See `E:\GRC360_Start_And_Test_Guide.pdf` for complete startup instructions, all 8 demo role credentials, and step-by-step usage & testing methods.
