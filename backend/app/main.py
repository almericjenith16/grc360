from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .ai_engine import generate_ai_assistance
from .config import STORAGE_DIR
from .database import Base, SessionLocal, engine, get_db
from .models import (
    AIAnalysisRecord,
    AIRecommendation,
    ActivityLog,
    Approval,
    Asset,
    AssetCategory,
    Audit,
    AuditFinding,
    AuditPlan,
    AuditTest,
    Control,
    ControlMapping,
    Department,
    Evidence,
    EvidenceMapping,
    EvidenceReview,
    Framework,
    FrameworkVersion,
    Notification,
    Organization,
    Policy,
    PolicyApproval,
    PolicyVersion,
    RemediationAction,
    RemediationUpdate,
    Requirement,
    Risk,
    RiskAssessment,
    RiskReview,
    RiskTreatment,
    Role,
    User,
)
from .reporting import build_executive_pdf, build_executive_xlsx
from .seed import seed_database
from .security import (
    AuthContext,
    create_access_token,
    get_current_auth,
    hash_password,
    log_activity,
    notify_org,
    require_permission,
    verify_password,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    yield


app = FastAPI(
    title="GRC360 — AI-Powered Enterprise Governance, Risk & Compliance API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- Pydantic Schemas ----------------
class LoginRequest(BaseModel):
    email: str
    password: str


class DepartmentCreate(BaseModel):
    name: str
    head_name: str = ""
    business_unit: str = "Operations"


class UserCreate(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=6)
    role_name: str
    department_id: int | None = None


class AssetCreate(BaseModel):
    name: str
    asset_type: str = "Cloud Service"
    criticality: str = "High"
    data_classification: str = "Confidential"
    department_id: int | None = None


class RiskCreate(BaseModel):
    title: str
    description: str = ""
    category: str = "Security"
    likelihood: int = Field(ge=1, le=5, default=4)
    impact: int = Field(ge=1, le=5, default=4)
    department_id: int | None = None
    asset_id: int | None = None


class RiskAssessRequest(BaseModel):
    likelihood: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    residual_likelihood: int = Field(ge=1, le=5, default=2)
    residual_impact: int = Field(ge=1, le=5, default=2)
    rationale: str = ""
    treatment_strategy: str = "Mitigate"
    action_plan: str = ""


class RiskApproveRequest(BaseModel):
    decision: str = "Approved"  # Approved | Accepted | Rejected
    comments: str = ""


class ControlCreate(BaseModel):
    control_code: str
    title: str
    description: str = ""
    implementation_status: str = "Partial"


class ControlMapRequest(BaseModel):
    requirement_id: int
    risk_id: int | None = None


class ControlTestRequest(BaseModel):
    audit_id: int
    procedure: str
    result: str = "Effective"  # Effective | Exception Found


class AuditCreate(BaseModel):
    title: str
    scope: str = ""
    framework_id: int | None = None
    scheduled_date: str = "2027-02-01"


class AuditFindingCreate(BaseModel):
    control_id: int | None = None
    title: str
    observation: str
    severity: str = "High"


class EvidenceReviewRequest(BaseModel):
    decision: str = "Approved"
    notes: str = ""
    control_id: int | None = None


class PolicyCreate(BaseModel):
    title: str
    category: str = "Security"
    content: str


class PolicyActionRequest(BaseModel):
    comments: str = ""
    new_version: str | None = None
    content: str | None = None


class RemediationCreate(BaseModel):
    title: str
    description: str = ""
    priority: str = "High"
    due_date: str = "2027-01-31"
    risk_id: int | None = None
    finding_id: int | None = None


class RemediationUpdateRequest(BaseModel):
    status: str  # In Progress | Remediated | Closed
    note: str = ""


class AIRequest(BaseModel):
    assistant_type: str  # risk_intelligence | evidence_assistant | compliance_gap_assistant | audit_assistant | draft_report
    prompt_input: str


class AIReviewRequest(BaseModel):
    decision: str  # APPROVED | REJECTED


# ---------------- Helpers ----------------
def _get_org_record(db: Session, model, record_id: int, org_id: int):
    obj = db.get(model, record_id)
    if not obj or getattr(obj, "organization_id", None) != org_id:
        raise HTTPException(status_code=404, detail=f"{model.__name__} {record_id} not found in organization")
    return obj


def _compute_dashboard_summary(db: Session, org_id: int) -> dict:
    risks = db.scalars(select(Risk).where(Risk.organization_id == org_id)).all()
    controls = db.scalars(select(Control).where(Control.organization_id == org_id)).all()
    findings = db.scalars(select(AuditFinding).where(AuditFinding.organization_id == org_id)).all()
    remediations = db.scalars(select(RemediationAction).where(RemediationAction.organization_id == org_id)).all()
    policies = db.scalars(select(Policy).where(Policy.organization_id == org_id)).all()
    evidence_list = db.scalars(select(Evidence).where(Evidence.organization_id == org_id)).all()

    implemented = sum(1 for c in controls if c.implementation_status == "Implemented")
    partial = sum(1 for c in controls if c.implementation_status == "Partial")
    total_ctl = len(controls)
    compliance_pct = round(((implemented + 0.5 * partial) / total_ctl) * 100) if total_ctl else 0

    return {
        "total_risks": len(risks),
        "high_risks": sum(1 for r in risks if r.inherent_score >= 12),
        "total_controls": total_ctl,
        "implemented_controls": implemented,
        "compliance_pct": compliance_pct,
        "open_findings": sum(1 for f in findings if f.status != "Closed"),
        "open_remediations": sum(1 for rm in remediations if rm.status != "Closed"),
        "published_policies": sum(1 for p in policies if p.status == "Published"),
        "approved_evidence": sum(1 for e in evidence_list if e.status == "Approved"),
    }


# ---------------- Health & Auth ----------------
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "GRC360 API"}


@app.post("/api/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    role = db.get(Role, user.role_id)
    role_name = role.name if role else "Control Owner"
    org = db.get(Organization, user.organization_id)
    token = create_access_token(user, role_name)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": role_name,
            "organization_id": user.organization_id,
            "organization_name": org.name if org else "",
            "mfa_enabled": user.mfa_enabled,
        },
    }


@app.get("/api/auth/me")
def me(ctx: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    org = db.get(Organization, ctx.org_id)
    return {
        "id": ctx.user.id,
        "email": ctx.user.email,
        "full_name": ctx.user.full_name,
        "role": ctx.role_name,
        "permissions": sorted(ctx.permissions),
        "organization_id": ctx.org_id,
        "organization_name": org.name if org else "",
    }


@app.get("/api/auth/demo-users")
def list_demo_accounts(db: Session = Depends(get_db)):
    users = db.scalars(select(User).where(User.organization_id == 1)).all()
    roles_by_id = {r.id: r.name for r in db.scalars(select(Role)).all()}
    return [
        {"email": u.email, "full_name": u.full_name, "role": roles_by_id.get(u.role_id, "")}
        for u in users
    ]


# ---------------- A. Enterprise Management ----------------
@app.get("/api/enterprise/overview")
def enterprise_overview(ctx: AuthContext = Depends(require_permission("org:read")), db: Session = Depends(get_db)):
    org = db.get(Organization, ctx.org_id)
    depts = db.scalars(select(Department).where(Department.organization_id == ctx.org_id)).all()
    users = db.scalars(select(User).where(User.organization_id == ctx.org_id)).all()
    roles_by_id = {r.id: r.name for r in db.scalars(select(Role)).all()}
    assets = db.scalars(select(Asset).where(Asset.organization_id == ctx.org_id)).all()
    return {
        "organization": {
            "id": org.id,
            "name": org.name,
            "industry": org.industry,
            "domain": org.domain,
            "retention_days": org.retention_days,
            "mfa_required": org.mfa_required,
        } if org else None,
        "departments": [{"id": d.id, "name": d.name, "head_name": d.head_name, "business_unit": d.business_unit} for d in depts],
        "users": [
            {"id": u.id, "email": u.email, "full_name": u.full_name, "role": roles_by_id.get(u.role_id, ""), "mfa_enabled": u.mfa_enabled}
            for u in users
        ],
        "assets": [
            {
                "id": a.id,
                "name": a.name,
                "asset_type": a.asset_type,
                "criticality": a.criticality,
                "data_classification": a.data_classification,
                "department_id": a.department_id,
            }
            for a in assets
        ],
    }


@app.post("/api/enterprise/departments", status_code=201)
def create_department(payload: DepartmentCreate, ctx: AuthContext = Depends(require_permission("*")), db: Session = Depends(get_db)):
    dept = Department(organization_id=ctx.org_id, **payload.model_dump())
    db.add(dept)
    db.flush()
    log_activity(db, ctx, "CREATE_DEPARTMENT", f"Department:{dept.id}", payload.name)
    db.commit()
    return {"id": dept.id, "name": dept.name}


@app.post("/api/enterprise/users", status_code=201)
def create_user(payload: UserCreate, ctx: AuthContext = Depends(require_permission("*")), db: Session = Depends(get_db)):
    role = db.scalar(select(Role).where(Role.name == payload.role_name))
    if not role:
        raise HTTPException(status_code=400, detail="Unknown role")
    u = User(
        organization_id=ctx.org_id,
        department_id=payload.department_id,
        role_id=role.id,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
    )
    db.add(u)
    db.flush()
    log_activity(db, ctx, "CREATE_USER", f"User:{u.id}", f"{payload.email} ({payload.role_name})")
    db.commit()
    return {"id": u.id, "email": u.email, "role": payload.role_name}


@app.post("/api/enterprise/assets", status_code=201)
def create_asset(payload: AssetCreate, ctx: AuthContext = Depends(require_permission("asset:write")), db: Session = Depends(get_db)):
    asset = Asset(organization_id=ctx.org_id, **payload.model_dump())
    db.add(asset)
    db.flush()
    log_activity(db, ctx, "CREATE_ASSET", f"Asset:{asset.id}", payload.name)
    db.commit()
    return {"id": asset.id, "name": asset.name}


# ---------------- B. Enterprise Risk Management ----------------
@app.get("/api/risks")
def list_risks(ctx: AuthContext = Depends(require_permission("risk:read")), db: Session = Depends(get_db)):
    risks = db.scalars(select(Risk).where(Risk.organization_id == ctx.org_id).order_by(Risk.inherent_score.desc())).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "title": r.title,
            "description": r.description,
            "category": r.category,
            "likelihood": r.likelihood,
            "impact": r.impact,
            "inherent_score": r.inherent_score,
            "residual_likelihood": r.residual_likelihood,
            "residual_impact": r.residual_impact,
            "residual_score": r.residual_score,
            "status": r.status,
            "treatment_strategy": r.treatment_strategy,
            "accepted_by": r.accepted_by,
            "department_id": r.department_id,
        }
        for r in risks
    ]


@app.post("/api/risks", status_code=201)
def create_risk(payload: RiskCreate, ctx: AuthContext = Depends(require_permission("risk:write")), db: Session = Depends(get_db)):
    count = len(db.scalars(select(Risk.id).where(Risk.organization_id == ctx.org_id)).all())
    inherent = payload.likelihood * payload.impact
    risk = Risk(
        organization_id=ctx.org_id,
        owner_id=ctx.user.id,
        code=f"RSK-{count + 1:03d}",
        inherent_score=inherent,
        residual_likelihood=max(1, payload.likelihood - 1),
        residual_impact=payload.impact,
        residual_score=max(1, payload.likelihood - 1) * payload.impact,
        status="Identified",
        **payload.model_dump(),
    )
    db.add(risk)
    db.flush()
    log_activity(db, ctx, "CREATE_RISK", f"Risk:{risk.code}", risk.title)
    notify_org(db, ctx.org_id, f"New Risk {risk.code}", risk.title)
    db.commit()
    return {"id": risk.id, "code": risk.code, "inherent_score": risk.inherent_score, "status": risk.status}


@app.post("/api/risks/{risk_id}/assess")
def assess_risk(risk_id: int, payload: RiskAssessRequest, ctx: AuthContext = Depends(require_permission("risk:write")), db: Session = Depends(get_db)):
    risk = _get_org_record(db, Risk, risk_id, ctx.org_id)
    risk.likelihood = payload.likelihood
    risk.impact = payload.impact
    risk.inherent_score = payload.likelihood * payload.impact
    risk.residual_likelihood = payload.residual_likelihood
    risk.residual_impact = payload.residual_impact
    risk.residual_score = payload.residual_likelihood * payload.residual_impact
    risk.treatment_strategy = payload.treatment_strategy
    risk.status = "Assessed"

    db.add(
        RiskAssessment(
            organization_id=ctx.org_id,
            risk_id=risk.id,
            assessor_id=ctx.user.id,
            likelihood=payload.likelihood,
            impact=payload.impact,
            inherent_score=risk.inherent_score,
            residual_score=risk.residual_score,
            rationale=payload.rationale,
        )
    )
    if payload.action_plan:
        db.add(RiskTreatment(organization_id=ctx.org_id, risk_id=risk.id, strategy=payload.treatment_strategy, action_plan=payload.action_plan))
    log_activity(db, ctx, "ASSESS_RISK", f"Risk:{risk.code}", f"Inherent={risk.inherent_score}, Residual={risk.residual_score}")
    db.commit()
    return {"id": risk.id, "code": risk.code, "status": risk.status, "inherent_score": risk.inherent_score, "residual_score": risk.residual_score}


@app.post("/api/risks/{risk_id}/approve")
def approve_risk(risk_id: int, payload: RiskApproveRequest, ctx: AuthContext = Depends(require_permission("risk:approve")), db: Session = Depends(get_db)):
    risk = _get_org_record(db, Risk, risk_id, ctx.org_id)
    risk.status = payload.decision
    risk.accepted_by = ctx.user.full_name
    db.add(RiskReview(organization_id=ctx.org_id, risk_id=risk.id, reviewer_id=ctx.user.id, decision=payload.decision, comments=payload.comments))
    db.add(Approval(organization_id=ctx.org_id, entity_type="Risk", entity_id=risk.id, approver_id=ctx.user.id, decision=payload.decision, note=payload.comments))
    log_activity(db, ctx, "APPROVE_RISK", f"Risk:{risk.code}", payload.decision)
    db.commit()
    return {"id": risk.id, "code": risk.code, "status": risk.status, "accepted_by": risk.accepted_by}


# ---------------- C & D. Compliance & Security Controls ----------------
@app.get("/api/compliance/frameworks")
def list_frameworks(ctx: AuthContext = Depends(require_permission("compliance:read")), db: Session = Depends(get_db)):
    fws = db.scalars(select(Framework).where(Framework.organization_id == ctx.org_id)).all()
    versions = {v.framework_id: v.version for v in db.scalars(select(FrameworkVersion).where(FrameworkVersion.organization_id == ctx.org_id)).all()}
    reqs = db.scalars(select(Requirement).where(Requirement.organization_id == ctx.org_id)).all()
    mappings = db.scalars(select(ControlMapping).where(ControlMapping.organization_id == ctx.org_id)).all()
    controls = {c.id: c for c in db.scalars(select(Control).where(Control.organization_id == ctx.org_id)).all()}

    out = []
    for fw in fws:
        fw_reqs = [r for r in reqs if r.framework_id == fw.id]
        req_ids = {r.id for r in fw_reqs}
        mapped_ctl_ids = {m.control_id for m in mappings if m.requirement_id in req_ids}
        impl = sum(1 for cid in mapped_ctl_ids if controls.get(cid) and controls[cid].implementation_status == "Implemented")
        total = max(1, len(mapped_ctl_ids)) if mapped_ctl_ids else max(1, len(fw_reqs))
        score = round((impl / total) * 100) if mapped_ctl_ids else 0
        out.append(
            {
                "id": fw.id,
                "code": fw.code,
                "name": fw.name,
                "version": versions.get(fw.id, "1.0"),
                "description": fw.description,
                "disclaimer": fw.disclaimer,
                "requirements_count": len(fw_reqs),
                "mapped_controls": len(mapped_ctl_ids),
                "readiness_pct": score,
                "requirements": [{"id": r.id, "req_code": r.req_code, "domain": r.domain, "title": r.title} for r in fw_reqs],
            }
        )
    return out


@app.get("/api/controls")
def list_controls(ctx: AuthContext = Depends(require_permission("control:read")), db: Session = Depends(get_db)):
    ctls = db.scalars(select(Control).where(Control.organization_id == ctx.org_id)).all()
    mappings = db.scalars(select(ControlMapping).where(ControlMapping.organization_id == ctx.org_id)).all()
    reqs = {r.id: r.req_code for r in db.scalars(select(Requirement).where(Requirement.organization_id == ctx.org_id)).all()}
    return [
        {
            "id": c.id,
            "control_code": c.control_code,
            "title": c.title,
            "description": c.description,
            "implementation_status": c.implementation_status,
            "effectiveness": c.effectiveness,
            "mapped_requirements": [reqs[m.requirement_id] for m in mappings if m.control_id == c.id and m.requirement_id in reqs],
        }
        for c in ctls
    ]


@app.post("/api/controls", status_code=201)
def create_control(payload: ControlCreate, ctx: AuthContext = Depends(require_permission("control:write")), db: Session = Depends(get_db)):
    ctl = Control(organization_id=ctx.org_id, owner_id=ctx.user.id, **payload.model_dump())
    db.add(ctl)
    db.flush()
    log_activity(db, ctx, "CREATE_CONTROL", f"Control:{ctl.control_code}", ctl.title)
    db.commit()
    return {"id": ctl.id, "control_code": ctl.control_code}


@app.post("/api/controls/{control_id}/map")
def map_control(control_id: int, payload: ControlMapRequest, ctx: AuthContext = Depends(require_permission("compliance:write")), db: Session = Depends(get_db)):
    ctl = _get_org_record(db, Control, control_id, ctx.org_id)
    req = _get_org_record(db, Requirement, payload.requirement_id, ctx.org_id)
    mapping = ControlMapping(organization_id=ctx.org_id, control_id=ctl.id, requirement_id=req.id, risk_id=payload.risk_id, human_verified=True)
    db.add(mapping)
    log_activity(db, ctx, "MAP_CONTROL", f"Control:{ctl.control_code}", f"Mapped to {req.req_code}")
    db.commit()
    return {"ok": True, "control": ctl.control_code, "requirement": req.req_code}


@app.post("/api/controls/{control_id}/test")
def test_control(control_id: int, payload: ControlTestRequest, ctx: AuthContext = Depends(require_permission("control:test")), db: Session = Depends(get_db)):
    ctl = _get_org_record(db, Control, control_id, ctx.org_id)
    audit = _get_org_record(db, Audit, payload.audit_id, ctx.org_id)
    ctl.effectiveness = payload.result
    ctl.last_reviewed_at = datetime.now(timezone.utc)
    if payload.result == "Effective":
        ctl.implementation_status = "Implemented"
    test = AuditTest(organization_id=ctx.org_id, audit_id=audit.id, control_id=ctl.id, tester_id=ctx.user.id, procedure=payload.procedure, result=payload.result)
    db.add(test)
    log_activity(db, ctx, "TEST_CONTROL", f"Control:{ctl.control_code}", f"Result={payload.result}")
    db.commit()
    return {"control": ctl.control_code, "effectiveness": ctl.effectiveness, "implementation_status": ctl.implementation_status}


# ---------------- E. Internal Audit Management ----------------
@app.get("/api/audits")
def list_audits(ctx: AuthContext = Depends(require_permission("audit:read")), db: Session = Depends(get_db)):
    audits = db.scalars(select(Audit).where(Audit.organization_id == ctx.org_id)).all()
    plans = db.scalars(select(AuditPlan).where(AuditPlan.organization_id == ctx.org_id)).all()
    findings = db.scalars(select(AuditFinding).where(AuditFinding.organization_id == ctx.org_id)).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "scope": a.scope,
            "status": a.status,
            "scheduled_date": a.scheduled_date,
            "checklist": [{"id": p.id, "item": p.checklist_item, "completed": p.completed} for p in plans if p.audit_id == a.id],
            "findings": [{"id": f.id, "title": f.title, "severity": f.severity, "status": f.status, "observation": f.observation, "control_id": f.control_id} for f in findings if f.audit_id == a.id],
        }
        for a in audits
    ]


@app.post("/api/audits", status_code=201)
def create_audit(payload: AuditCreate, ctx: AuthContext = Depends(require_permission("audit:write")), db: Session = Depends(get_db)):
    audit = Audit(organization_id=ctx.org_id, lead_auditor_id=ctx.user.id, **payload.model_dump())
    db.add(audit)
    db.flush()
    log_activity(db, ctx, "CREATE_AUDIT", f"Audit:{audit.id}", audit.title)
    db.commit()
    return {"id": audit.id, "title": audit.title, "status": audit.status}


@app.post("/api/audits/{audit_id}/findings", status_code=201)
def create_finding(audit_id: int, payload: AuditFindingCreate, ctx: AuthContext = Depends(require_permission("audit:write")), db: Session = Depends(get_db)):
    audit = _get_org_record(db, Audit, audit_id, ctx.org_id)
    finding = AuditFinding(organization_id=ctx.org_id, audit_id=audit.id, **payload.model_dump())
    db.add(finding)
    db.flush()
    log_activity(db, ctx, "RECORD_FINDING", f"Finding:{finding.id}", finding.title)
    db.commit()
    return {"id": finding.id, "title": finding.title, "status": finding.status}


# ---------------- F. Evidence Management ----------------
@app.get("/api/evidence")
def list_evidence(ctx: AuthContext = Depends(require_permission("evidence:read")), db: Session = Depends(get_db)):
    items = db.scalars(select(Evidence).where(Evidence.organization_id == ctx.org_id)).all()
    mappings = db.scalars(select(EvidenceMapping).where(EvidenceMapping.organization_id == ctx.org_id)).all()
    return [
        {
            "id": e.id,
            "title": e.title,
            "category": e.category,
            "file_name": e.file_name,
            "summary": e.summary,
            "status": e.status,
            "expires_at": e.expires_at,
            "mapped_control_ids": [m.control_id for m in mappings if m.evidence_id == e.id],
        }
        for e in items
    ]


@app.post("/api/evidence", status_code=201)
async def upload_evidence(
    title: str = Form(...),
    category: str = Form("Configuration Screenshot"),
    summary: str = Form(""),
    control_id: int | None = Form(None),
    expires_at: str = Form("2027-12-31"),
    file: UploadFile | None = File(None),
    ctx: AuthContext = Depends(require_permission("evidence:write")),
    db: Session = Depends(get_db),
):
    file_name = file.filename if file and file.filename else "manual_attestation.txt"
    safe_name = f"{ctx.org_id}_{uuid.uuid4().hex[:8]}_{file_name.replace('/', '_')}"
    target_path = STORAGE_DIR / safe_name
    content_bytes = await file.read() if file else summary.encode("utf-8")
    target_path.write_bytes(content_bytes)

    ev = Evidence(
        organization_id=ctx.org_id,
        owner_id=ctx.user.id,
        title=title,
        category=category,
        file_name=file_name,
        storage_path=str(target_path),
        summary=summary,
        expires_at=expires_at,
        status="Pending Review",
    )
    db.add(ev)
    db.flush()
    if control_id is not None:
        _get_org_record(db, Control, control_id, ctx.org_id)
        db.add(EvidenceMapping(organization_id=ctx.org_id, evidence_id=ev.id, control_id=control_id))
    log_activity(db, ctx, "UPLOAD_EVIDENCE", f"Evidence:{ev.id}", title)
    db.commit()
    return {"id": ev.id, "title": ev.title, "file_name": ev.file_name, "status": ev.status}


@app.post("/api/evidence/{evidence_id}/review")
def review_evidence(evidence_id: int, payload: EvidenceReviewRequest, ctx: AuthContext = Depends(require_permission("evidence:review")), db: Session = Depends(get_db)):
    ev = _get_org_record(db, Evidence, evidence_id, ctx.org_id)
    ev.status = payload.decision
    db.add(EvidenceReview(organization_id=ctx.org_id, evidence_id=ev.id, reviewer_id=ctx.user.id, decision=payload.decision, notes=payload.notes))
    if payload.control_id is not None:
        _get_org_record(db, Control, payload.control_id, ctx.org_id)
        db.add(EvidenceMapping(organization_id=ctx.org_id, evidence_id=ev.id, control_id=payload.control_id))
    log_activity(db, ctx, "REVIEW_EVIDENCE", f"Evidence:{ev.id}", payload.decision)
    db.commit()
    return {"id": ev.id, "status": ev.status}


# ---------------- G. Policy Management ----------------
@app.get("/api/policies")
def list_policies(ctx: AuthContext = Depends(require_permission("policy:read")), db: Session = Depends(get_db)):
    pols = db.scalars(select(Policy).where(Policy.organization_id == ctx.org_id)).all()
    versions = db.scalars(select(PolicyVersion).where(PolicyVersion.organization_id == ctx.org_id)).all()
    return [
        {
            "id": p.id,
            "title": p.title,
            "category": p.category,
            "status": p.status,
            "current_version": p.current_version,
            "review_cycle_days": p.review_cycle_days,
            "versions": [{"version": v.version, "content": v.content} for v in versions if v.policy_id == p.id],
        }
        for p in pols
    ]


@app.post("/api/policies", status_code=201)
def create_policy(payload: PolicyCreate, ctx: AuthContext = Depends(require_permission("policy:write")), db: Session = Depends(get_db)):
    pol = Policy(organization_id=ctx.org_id, owner_id=ctx.user.id, title=payload.title, category=payload.category, status="Draft", current_version="1.0")
    db.add(pol)
    db.flush()
    db.add(PolicyVersion(organization_id=ctx.org_id, policy_id=pol.id, version="1.0", content=payload.content))
    log_activity(db, ctx, "DRAFT_POLICY", f"Policy:{pol.id}", pol.title)
    db.commit()
    return {"id": pol.id, "title": pol.title, "status": pol.status}


@app.post("/api/policies/{policy_id}/review")
def submit_policy_review(policy_id: int, payload: PolicyActionRequest, ctx: AuthContext = Depends(require_permission("policy:write")), db: Session = Depends(get_db)):
    pol = _get_org_record(db, Policy, policy_id, ctx.org_id)
    pol.status = "In Review"
    if payload.new_version and payload.content:
        pol.current_version = payload.new_version
        db.add(PolicyVersion(organization_id=ctx.org_id, policy_id=pol.id, version=payload.new_version, content=payload.content))
    log_activity(db, ctx, "SUBMIT_POLICY_REVIEW", f"Policy:{pol.id}", pol.current_version)
    db.commit()
    return {"id": pol.id, "status": pol.status, "current_version": pol.current_version}


@app.post("/api/policies/{policy_id}/publish")
def publish_policy(policy_id: int, payload: PolicyActionRequest, ctx: AuthContext = Depends(require_permission("policy:approve")), db: Session = Depends(get_db)):
    pol = _get_org_record(db, Policy, policy_id, ctx.org_id)
    pol.status = "Published"
    db.add(PolicyApproval(organization_id=ctx.org_id, policy_id=pol.id, approver_id=ctx.user.id, decision="Approved & Published", comments=payload.comments))
    db.add(Approval(organization_id=ctx.org_id, entity_type="Policy", entity_id=pol.id, approver_id=ctx.user.id, decision="Published", note=payload.comments))
    log_activity(db, ctx, "PUBLISH_POLICY", f"Policy:{pol.id}", pol.title)
    db.commit()
    return {"id": pol.id, "status": pol.status}


# ---------------- H. Remediation Management ----------------
@app.get("/api/remediations")
def list_remediations(ctx: AuthContext = Depends(require_permission("remediation:read")), db: Session = Depends(get_db)):
    items = db.scalars(select(RemediationAction).where(RemediationAction.organization_id == ctx.org_id)).all()
    updates = db.scalars(select(RemediationUpdate).where(RemediationUpdate.organization_id == ctx.org_id)).all()
    return [
        {
            "id": rm.id,
            "title": rm.title,
            "description": rm.description,
            "priority": rm.priority,
            "due_date": rm.due_date,
            "status": rm.status,
            "risk_id": rm.risk_id,
            "finding_id": rm.finding_id,
            "verified_by_auditor": rm.verified_by_auditor,
            "updates": [{"status": u.status, "note": u.note} for u in updates if u.remediation_id == rm.id],
        }
        for rm in items
    ]


@app.post("/api/remediations", status_code=201)
def create_remediation(payload: RemediationCreate, ctx: AuthContext = Depends(require_permission("remediation:write")), db: Session = Depends(get_db)):
    rem = RemediationAction(organization_id=ctx.org_id, assignee_id=ctx.user.id, **payload.model_dump())
    db.add(rem)
    db.flush()
    log_activity(db, ctx, "CREATE_REMEDIATION", f"Remediation:{rem.id}", rem.title)
    db.commit()
    return {"id": rem.id, "title": rem.title, "status": rem.status}


@app.post("/api/remediations/{rem_id}/update")
def update_remediation(rem_id: int, payload: RemediationUpdateRequest, ctx: AuthContext = Depends(require_permission("remediation:write")), db: Session = Depends(get_db)):
    rem = _get_org_record(db, RemediationAction, rem_id, ctx.org_id)
    rem.status = payload.status
    db.add(RemediationUpdate(organization_id=ctx.org_id, remediation_id=rem.id, author_id=ctx.user.id, status=payload.status, note=payload.note))
    log_activity(db, ctx, "UPDATE_REMEDIATION", f"Remediation:{rem.id}", f"{payload.status}: {payload.note}")
    db.commit()
    return {"id": rem.id, "status": rem.status}


@app.post("/api/remediations/{rem_id}/verify")
def verify_remediation_closure(rem_id: int, ctx: AuthContext = Depends(require_permission("remediation:verify")), db: Session = Depends(get_db)):
    rem = _get_org_record(db, RemediationAction, rem_id, ctx.org_id)
    rem.verified_by_auditor = True
    rem.status = "Closed"
    if rem.finding_id:
        finding = db.get(AuditFinding, rem.finding_id)
        if finding and finding.organization_id == ctx.org_id:
            finding.status = "Closed"
    if rem.risk_id:
        risk = db.get(Risk, rem.risk_id)
        if risk and risk.organization_id == ctx.org_id:
            risk.status = "Mitigated"
            risk.residual_likelihood = 1
            risk.residual_impact = max(2, risk.residual_impact - 1)
            risk.residual_score = risk.residual_likelihood * risk.residual_impact
    log_activity(db, ctx, "AUDITOR_VERIFY_CLOSURE", f"Remediation:{rem.id}", "Verified by Internal Auditor")
    db.commit()
    return {"id": rem.id, "status": rem.status, "verified_by_auditor": True}


# ---------------- I. AI Intelligence Center ----------------
@app.get("/api/ai/analyses")
def list_ai_analyses(ctx: AuthContext = Depends(require_permission("ai:use")), db: Session = Depends(get_db)):
    records = db.scalars(select(AIAnalysisRecord).where(AIAnalysisRecord.organization_id == ctx.org_id).order_by(AIAnalysisRecord.id.desc())).all()
    recs = db.scalars(select(AIRecommendation).where(AIRecommendation.organization_id == ctx.org_id)).all()
    return [
        {
            "id": a.id,
            "assistant_type": a.assistant_type,
            "prompt_input": a.prompt_input,
            "output_summary": a.output_summary,
            "model_used": a.model_used,
            "review_status": a.review_status,
            "recommendations": [{"id": r.id, "type": r.recommendation_type, "title": r.title, "rationale": r.rationale, "human_status": r.human_status} for r in recs if r.analysis_id == a.id],
        }
        for a in records
    ]


@app.post("/api/ai/analyze", status_code=201)
def run_ai_assistant(payload: AIRequest, ctx: AuthContext = Depends(require_permission("ai:use")), db: Session = Depends(get_db)):
    result = generate_ai_assistance(payload.assistant_type, payload.prompt_input)
    rec = AIAnalysisRecord(
        organization_id=ctx.org_id,
        requested_by_id=ctx.user.id,
        assistant_type=payload.assistant_type,
        prompt_input=payload.prompt_input,
        output_summary=result["summary"],
        model_used=result["model_used"],
        review_status="PENDING_REVIEW",
    )
    db.add(rec)
    db.flush()
    for item in result["recommendations"]:
        db.add(AIRecommendation(organization_id=ctx.org_id, analysis_id=rec.id, recommendation_type=item["type"], title=item["title"], rationale=item["rationale"], human_status="PENDING_REVIEW"))
    log_activity(db, ctx, "AI_ANALYZE", f"AI:{payload.assistant_type}", f"Analysis #{rec.id} pending human review")
    db.commit()
    return {"id": rec.id, "review_status": rec.review_status, **result}


@app.post("/api/ai/analyses/{analysis_id}/review")
def review_ai_output(analysis_id: int, payload: AIReviewRequest, ctx: AuthContext = Depends(require_permission("ai:review")), db: Session = Depends(get_db)):
    rec = _get_org_record(db, AIAnalysisRecord, analysis_id, ctx.org_id)
    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED")
    rec.review_status = decision
    rec.reviewed_by_id = ctx.user.id
    for sub in db.scalars(select(AIRecommendation).where(AIRecommendation.analysis_id == rec.id)).all():
        sub.human_status = decision
    db.add(Approval(organization_id=ctx.org_id, entity_type="AIAnalysis", entity_id=rec.id, approver_id=ctx.user.id, decision=decision, note=rec.assistant_type))
    log_activity(db, ctx, "AI_HUMAN_REVIEW", f"AIAnalysis:{rec.id}", decision)
    db.commit()
    return {"id": rec.id, "review_status": rec.review_status}


# ---------------- J & K. Executive Reporting & Governance ----------------
@app.get("/api/reports/summary")
def executive_summary(ctx: AuthContext = Depends(require_permission("report:read")), db: Session = Depends(get_db)):
    summary = _compute_dashboard_summary(db, ctx.org_id)
    depts = db.scalars(select(Department).where(Department.organization_id == ctx.org_id)).all()
    risks = db.scalars(select(Risk).where(Risk.organization_id == ctx.org_id)).all()
    dept_risk = [
        {
            "department": d.name,
            "risk_count": sum(1 for r in risks if r.department_id == d.id),
            "avg_inherent": round(sum(r.inherent_score for r in risks if r.department_id == d.id) / max(1, sum(1 for r in risks if r.department_id == d.id)), 1),
        }
        for d in depts
    ]
    frameworks = list_frameworks(ctx=ctx, db=db)
    return {"summary": summary, "department_risk": dept_risk, "frameworks": [{"code": f["code"], "name": f["name"], "readiness_pct": f["readiness_pct"]} for f in frameworks]}


@app.get("/api/reports/executive.pdf")
def download_pdf_report(ctx: AuthContext = Depends(require_permission("report:read")), db: Session = Depends(get_db)):
    org = db.get(Organization, ctx.org_id)
    summary = _compute_dashboard_summary(db, ctx.org_id)
    risks = db.scalars(select(Risk).where(Risk.organization_id == ctx.org_id)).all()
    frameworks = db.scalars(select(Framework).where(Framework.organization_id == ctx.org_id)).all()
    findings = db.scalars(select(AuditFinding).where(AuditFinding.organization_id == ctx.org_id)).all()
    rems = db.scalars(select(RemediationAction).where(RemediationAction.organization_id == ctx.org_id)).all()
    pdf_bytes = build_executive_pdf(org.name if org else "Organization", summary, risks, frameworks, findings, rems)
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="GRC360_Executive_Report.pdf"'})


@app.get("/api/reports/executive.xlsx")
def download_excel_report(ctx: AuthContext = Depends(require_permission("report:read")), db: Session = Depends(get_db)):
    org = db.get(Organization, ctx.org_id)
    summary = _compute_dashboard_summary(db, ctx.org_id)
    risks = db.scalars(select(Risk).where(Risk.organization_id == ctx.org_id)).all()
    controls = db.scalars(select(Control).where(Control.organization_id == ctx.org_id)).all()
    findings = db.scalars(select(AuditFinding).where(AuditFinding.organization_id == ctx.org_id)).all()
    rems = db.scalars(select(RemediationAction).where(RemediationAction.organization_id == ctx.org_id)).all()
    xlsx_bytes = build_executive_xlsx(org.name if org else "Organization", summary, risks, controls, findings, rems)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="GRC360_Executive_Report.xlsx"'},
    )


@app.get("/api/governance/logs")
def governance_logs(ctx: AuthContext = Depends(require_permission("governance:read")), db: Session = Depends(get_db)):
    logs = db.scalars(select(ActivityLog).where(ActivityLog.organization_id == ctx.org_id).order_by(ActivityLog.id.desc()).limit(60)).all()
    approvals = db.scalars(select(Approval).where(Approval.organization_id == ctx.org_id).order_by(Approval.id.desc()).limit(40)).all()
    notifications = db.scalars(select(Notification).where(Notification.organization_id == ctx.org_id).order_by(Notification.id.desc()).limit(30)).all()
    return {
        "activity_logs": [
            {"id": l.id, "actor_email": l.actor_email, "actor_role": l.actor_role, "action": l.action, "resource": l.resource, "details": l.details, "created_at": l.created_at.isoformat()}
            for l in logs
        ],
        "approvals": [{"id": a.id, "entity_type": a.entity_type, "entity_id": a.entity_id, "decision": a.decision, "note": a.note} for a in approvals],
        "notifications": [{"id": n.id, "title": n.title, "message": n.message, "is_read": n.is_read} for n in notifications],
    }
