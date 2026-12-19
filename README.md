# GRC360 — AI-Powered Enterprise Governance, Risk & Compliance Management System

Full-stack **React + TypeScript + Vite + Tailwind CSS + Recharts** and **Python + FastAPI + SQLAlchemy + ReportLab** enterprise GRC platform supporting **8 backend-enforced RBAC roles**, **6 compliance frameworks** (`ISO 27001:2022`, `NIST CSF 2.0`, `SOC 2`, `GDPR`, `CIS Controls v8.1`, `ISO 27005`), **33 relational entities** with strict organization-level isolation, **4 human-in-the-loop AI assistants**, and **PDF / Excel executive reporting**.

## Live Application Screenshots

### 1. Enterprise Sign-In & 8-Role RBAC Quick Switcher
![GRC360 Login and RBAC Role Switcher](./docs/screenshots/01_login_rbac_roles.png)

### 2. Executive Reporting Dashboard & PDF/Excel Exports
![GRC360 Executive Reporting Dashboard](./docs/screenshots/02_executive_dashboard.png)

### 3. Enterprise Risk Register & 5×5 Heatmap
![GRC360 Risk Management and 5x5 Heatmap](./docs/screenshots/03_risk_heatmap_register.png)

### 4. Compliance Frameworks & Readiness Scorecards
![GRC360 Compliance Frameworks](./docs/screenshots/04_compliance_frameworks.png)

### 5. AI Intelligence Center (Human-in-the-Loop Review)
![GRC360 AI Intelligence Center](./docs/screenshots/05_ai_intelligence_center.png)

## Quick Start (Local)

1. **Install frontend dependencies (once, if not already installed):**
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
