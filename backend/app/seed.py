from __future__ import annotations

import json
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    AIAnalysisRecord,
    AIRecommendation,
    ActivityLog,
    Approval,
    Asset,
    AssetCategory,
    AssetOwner,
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
from .security import ROLE_PERMISSIONS, hash_password

DEMO_PASSWORD = "Grc360!DemoUser"


def seed_database(db: Session) -> None:
    if db.scalar(select(Organization.id).limit(1)):
        return

    # 1. Roles (8 Enterprise Roles)
    roles: dict[str, Role] = {}
    for role_name, perms in ROLE_PERMISSIONS.items():
        r = Role(
            name=role_name,
            description=f"{role_name} enterprise role",
            permissions_json=json.dumps(sorted(perms)),
        )
        db.add(r)
        roles[role_name] = r
    db.flush()

    # 2. Organizations (Primary + Secondary for strict tenant isolation tests)
    org1 = Organization(
        name="Apex FinTech Global",
        industry="Financial Technology",
        domain="apexfintech.com",
        retention_days=730,
        mfa_required=True,
    )
    org2 = Organization(
        name="Nova Health Systems",
        industry="Healthcare",
        domain="novahealth.org",
        retention_days=1095,
        mfa_required=True,
    )
    db.add_all([org1, org2])
    db.flush()

    # 3. Departments
    dept_sec = Department(organization_id=org1.id, name="Information Security", head_name="Almeric Jenith", business_unit="Cyber & GRC")
    dept_eng = Department(organization_id=org1.id, name="Platform Engineering", head_name="Maya Lin", business_unit="Core Cloud")
    dept_fin = Department(organization_id=org1.id, name="Treasury & Payments", head_name="Aarav Mehta", business_unit="Payments")
    dept_org2 = Department(organization_id=org2.id, name="Clinical IT", head_name="Dr. Priya Nair", business_unit="Hospital Systems")
    db.add_all([dept_sec, dept_eng, dept_fin, dept_org2])
    db.flush()

    # 4. Users (All 8 roles for Org 1 + Super Admin for Org 2)
    pw_hash = hash_password(DEMO_PASSWORD)
    demo_users = [
        ("admin@apexfintech.com", "Alex Mercer (Super Admin)", "Super Admin", dept_sec.id, org1.id),
        ("analyst@apexfintech.com", "Almeric Jenith (GRC Analyst)", "GRC Analyst", dept_sec.id, org1.id),
        ("riskmgr@apexfintech.com", "Elena Vance (Risk Manager)", "Risk Manager", dept_sec.id, org1.id),
        ("auditor@apexfintech.com", "Marcus Chen (Internal Auditor)", "Internal Auditor", dept_sec.id, org1.id),
        ("compliance@apexfintech.com", "Sofia Alvarez (Compliance Officer)", "Compliance Officer", dept_sec.id, org1.id),
        ("itadmin@apexfintech.com", "Noah Kim (IT Administrator)", "IT Administrator", dept_eng.id, org1.id),
        ("owner@apexfintech.com", "Daniel Okafor (Control Owner)", "Control Owner", dept_fin.id, org1.id),
        ("ciso@apexfintech.com", "Riya Kapoor (CISO / Executive)", "Executive / CISO", dept_sec.id, org1.id),
        ("admin@novahealth.org", "Nova Health Admin", "Super Admin", dept_org2.id, org2.id),
    ]
    user_map: dict[str, User] = {}
    for email, name, r_name, d_id, o_id in demo_users:
        u = User(
            organization_id=o_id,
            department_id=d_id,
            role_id=roles[r_name].id,
            email=email,
            full_name=name,
            password_hash=pw_hash,
            mfa_enabled=(r_name != "IT Administrator"),
        )
        db.add(u)
        user_map[email] = u
    db.flush()

    # 5. Assets
    cat_iam = AssetCategory(organization_id=org1.id, name="Identity & Access", criticality_default="Critical")
    cat_db = AssetCategory(organization_id=org1.id, name="Data Stores", criticality_default="Critical")
    cat_app = AssetCategory(organization_id=org1.id, name="Production Workloads", criticality_default="High")
    db.add_all([cat_iam, cat_db, cat_app])
    db.flush()

    asset_idp = Asset(organization_id=org1.id, department_id=dept_eng.id, category_id=cat_iam.id, name="Enterprise Identity Provider (SSO/Admin)", asset_type="IAM Platform", criticality="Critical", data_classification="Restricted")
    asset_pg = Asset(organization_id=org1.id, department_id=dept_fin.id, category_id=cat_db.id, name="Customer Ledger PostgreSQL Cluster", asset_type="Database", criticality="Critical", data_classification="Confidential")
    asset_k8s = Asset(organization_id=org1.id, department_id=dept_eng.id, category_id=cat_app.id, name="Production Kubernetes API Gateway", asset_type="Infrastructure", criticality="High", data_classification="Internal")
    asset_org2 = Asset(organization_id=org2.id, department_id=dept_org2.id, name="Nova EHR Portal (Isolated Org 2)", asset_type="Web Application", criticality="Critical", data_classification="PHI")
    db.add_all([asset_idp, asset_pg, asset_k8s, asset_org2])
    db.flush()

    db.add(AssetOwner(organization_id=org1.id, asset_id=asset_idp.id, user_id=user_map["itadmin@apexfintech.com"].id, ownership_type="Technical Owner"))
    db.add(AssetOwner(organization_id=org1.id, asset_id=asset_pg.id, user_id=user_map["owner@apexfintech.com"].id, ownership_type="Business Owner"))

    # 6. Frameworks (All 6 requested frameworks)
    fw_defs = [
        ("ISO27001", "ISO 27001:2022", "2022", "Information Security Management System (ISMS) controls and compliance"),
        ("NISTCSF", "NIST CSF 2.0", "2.0", "Govern, Identify, Protect, Detect, Respond, Recover"),
        ("SOC2", "SOC 2", "2017/2022", "Trust Services Criteria readiness"),
        ("GDPR", "GDPR", "2016/679", "Applicable privacy and data protection obligations"),
        ("CIS81", "CIS Controls v8.1", "8.1", "Technical security safeguards"),
        ("ISO27005", "ISO 27005", "2022", "Information security risk management"),
    ]
    fw_objs: dict[str, Framework] = {}
    fw_vers: dict[str, FrameworkVersion] = {}
    for code, name, ver, desc in fw_defs:
        fw = Framework(organization_id=org1.id, code=code, name=name, description=desc)
        db.add(fw)
        db.flush()
        fv = FrameworkVersion(organization_id=org1.id, framework_id=fw.id, version=ver, is_active=True)
        db.add(fv)
        db.flush()
        fw_objs[code] = fw
        fw_vers[code] = fv

    # Requirements
    reqs_seed = [
        ("ISO27001", "A.8.5", "Access Control", "Secure authentication & MFA for privileged access"),
        ("NISTCSF", "PR.AA-01", "Protect", "Identities and credentials for authorized users and services are managed"),
        ("SOC2", "CC6.1", "Logical Access", "Logical access security software, infrastructure, and architectures"),
        ("GDPR", "Art. 32", "Security of Processing", "Appropriate technical and organizational security measures"),
        ("CIS81", "CIS 6.3", "Access Control Mgmt", "Require MFA for externally exposed and administrative applications"),
        ("ISO27005", "Cl. 8.3", "Risk Assessment", "Systematic inherent & residual risk analysis and treatment"),
    ]
    req_map: dict[str, Requirement] = {}
    for fw_code, r_code, dom, title in reqs_seed:
        req = Requirement(
            organization_id=org1.id,
            framework_id=fw_objs[fw_code].id,
            version_id=fw_vers[fw_code].id,
            req_code=r_code,
            domain=dom,
            title=title,
            description=f"{fw_objs[fw_code].name} {r_code}: {title}",
        )
        db.add(req)
        req_map[r_code] = req
    db.flush()

    # 7. Security Controls
    ctl_mfa = Control(organization_id=org1.id, owner_id=user_map["owner@apexfintech.com"].id, control_code="CTL-IAM-01", title="Privileged Account MFA Enforcement", description="Enforce FIDO2/TOTP MFA across all administrator and root accounts.", implementation_status="Partial", effectiveness="Exception Found")
    ctl_enc = Control(organization_id=org1.id, owner_id=user_map["itadmin@apexfintech.com"].id, control_code="CTL-DATA-02", title="Database Encryption at Rest & TLS 1.3", description="AES-256 disk/volume encryption and TLS 1.3 transport enforcement.", implementation_status="Implemented", effectiveness="Effective")
    ctl_log = Control(organization_id=org1.id, owner_id=user_map["itadmin@apexfintech.com"].id, control_code="CTL-MON-03", title="Centralized SIEM Audit Logging", description="Immutable log aggregation with 365-day retention and anomaly alerts.", implementation_status="Implemented", effectiveness="Effective")
    ctl_bkp = Control(organization_id=org1.id, owner_id=user_map["owner@apexfintech.com"].id, control_code="CTL-RES-04", title="Immutable Offline Backups & Restore Drills", description="Automated encrypted snapshots with quarterly recovery verification.", implementation_status="Partial", effectiveness="Needs Testing")
    db.add_all([ctl_mfa, ctl_enc, ctl_log, ctl_bkp])
    db.flush()

    # 8. Risks (Including the flagship MFA admin example!)
    risk_mfa = Risk(
        organization_id=org1.id,
        department_id=dept_eng.id,
        asset_id=asset_idp.id,
        owner_id=user_map["owner@apexfintech.com"].id,
        code="RSK-001",
        title="Administrator account lacks Multi-Factor Authentication (MFA)",
        description="Privileged administrative login portal allows password-only authentication without MFA.",
        category="Identity & Access",
        likelihood=4,
        impact=5,
        inherent_score=20,
        residual_likelihood=2,
        residual_impact=4,
        residual_score=8,
        status="Under Treatment",
        treatment_strategy="Mitigate",
    )
    risk_sql = Risk(
        organization_id=org1.id,
        department_id=dept_fin.id,
        asset_id=asset_pg.id,
        owner_id=user_map["itadmin@apexfintech.com"].id,
        code="RSK-002",
        title="Overly permissive database backup retention access",
        description="Legacy backup service role retains broad read access across ledger snapshots.",
        category="Data Governance",
        likelihood=3,
        impact=4,
        inherent_score=12,
        residual_likelihood=2,
        residual_impact=3,
        residual_score=6,
        status="Approved",
        treatment_strategy="Mitigate",
        accepted_by="Elena Vance (Risk Manager)",
    )
    risk_org2 = Risk(
        organization_id=org2.id,
        department_id=dept_org2.id,
        asset_id=asset_org2.id,
        code="RSK-901",
        title="Nova Health Private Org Risk (Tenant Isolation Check)",
        description="Must remain invisible to Apex FinTech users.",
        category="Privacy",
        likelihood=3,
        impact=5,
        inherent_score=15,
        residual_likelihood=2,
        residual_impact=4,
        residual_score=8,
        status="Identified",
    )
    db.add_all([risk_mfa, risk_sql, risk_org2])
    db.flush()

    db.add(RiskAssessment(organization_id=org1.id, risk_id=risk_mfa.id, assessor_id=user_map["analyst@apexfintech.com"].id, likelihood=4, impact=5, inherent_score=20, residual_score=8, rationale="External admin interface exposed; high takeover impact."))
    db.add(RiskTreatment(organization_id=org1.id, risk_id=risk_mfa.id, strategy="Mitigate", action_plan="Enforce conditional MFA policy on IdP for all privileged roles.", target_date="2027-01-10", status="In Progress"))
    db.add(RiskReview(organization_id=org1.id, risk_id=risk_mfa.id, reviewer_id=user_map["riskmgr@apexfintech.com"].id, decision="Approved Treatment", comments="Mandatory 14-day remediation SLA."))

    # Map controls to requirements and RSK-001
    for r_code in ("A.8.5", "PR.AA-01", "CC6.1", "CIS 6.3"):
        db.add(ControlMapping(organization_id=org1.id, control_id=ctl_mfa.id, requirement_id=req_map[r_code].id, risk_id=risk_mfa.id, human_verified=True))
    db.add(ControlMapping(organization_id=org1.id, control_id=ctl_enc.id, requirement_id=req_map["Art. 32"].id, risk_id=risk_sql.id, human_verified=True))
    db.add(ControlMapping(organization_id=org1.id, control_id=ctl_log.id, requirement_id=req_map["Cl. 8.3"].id, risk_id=risk_sql.id, human_verified=True))

    # 9. Audits, Plans, Findings, Tests
    audit1 = Audit(organization_id=org1.id, lead_auditor_id=user_map["auditor@apexfintech.com"].id, framework_id=fw_objs["ISO27001"].id, title="Q1 2027 ISO 27001 & SOC 2 Access Control Readiness Audit", scope="Identity Provider, Production Kubernetes API, Customer PostgreSQL", status="In Progress", scheduled_date="2027-01-15")
    db.add(audit1)
    db.flush()

    db.add(AuditPlan(organization_id=org1.id, audit_id=audit1.id, checklist_item="Verify MFA enforcement across 100% of privileged accounts", assigned_to="Marcus Chen (Internal Auditor)", completed=False))
    db.add(AuditPlan(organization_id=org1.id, audit_id=audit1.id, checklist_item="Inspect AES-256 encryption key rotation logs", assigned_to="Marcus Chen (Internal Auditor)", completed=True))

    finding1 = AuditFinding(organization_id=org1.id, audit_id=audit1.id, control_id=ctl_mfa.id, title="Privileged Admin Account Missing MFA Enforcement", observation="Sampled IT Administrator login lacks MFA enforcement on IdP.", severity="High", status="Open")
    db.add(finding1)
    db.flush()

    db.add(AuditTest(organization_id=org1.id, audit_id=audit1.id, control_id=ctl_enc.id, tester_id=user_map["auditor@apexfintech.com"].id, procedure="Verified RDS/PostgreSQL KMS encryption configuration", result="Effective"))

    # 10. Evidence & Mappings
    ev1 = Evidence(organization_id=org1.id, owner_id=user_map["itadmin@apexfintech.com"].id, title="PostgreSQL TLS 1.3 & KMS Configuration Export", category="Configuration Export", file_name="pg_tls_kms_config.txt", summary="Confirmed TLS 1.3 required and AES-256 volume encryption enabled.", status="Approved", expires_at="2027-09-30")
    db.add(ev1)
    db.flush()
    db.add(EvidenceReview(organization_id=org1.id, evidence_id=ev1.id, reviewer_id=user_map["auditor@apexfintech.com"].id, decision="Approved", notes="Verified cryptographic parameters."))
    db.add(EvidenceMapping(organization_id=org1.id, evidence_id=ev1.id, control_id=ctl_enc.id))

    # 11. Policies
    pol1 = Policy(organization_id=org1.id, owner_id=user_map["compliance@apexfintech.com"].id, title="Enterprise Access Control & MFA Policy", category="Identity & Access", status="Published", current_version="2.0", review_cycle_days=365)
    pol2 = Policy(organization_id=org1.id, owner_id=user_map["analyst@apexfintech.com"].id, title="AI Governance & Acceptable Use Policy", category="AI Governance", status="Draft", current_version="1.0", review_cycle_days=180)
    db.add_all([pol1, pol2])
    db.flush()
    db.add(PolicyVersion(organization_id=org1.id, policy_id=pol1.id, version="2.0", content="All administrative and remote access requires phishing-resistant MFA."))
    db.add(PolicyVersion(organization_id=org1.id, policy_id=pol2.id, version="1.0", content="All AI-assisted GRC conclusions require human analyst verification before approval."))
    db.add(PolicyApproval(organization_id=org1.id, policy_id=pol1.id, approver_id=user_map["ciso@apexfintech.com"].id, decision="Approved", comments="Approved for enterprise rollout."))

    # 12. Remediation Actions
    rem1 = RemediationAction(organization_id=org1.id, risk_id=risk_mfa.id, finding_id=finding1.id, assignee_id=user_map["itadmin@apexfintech.com"].id, title="Enable Mandatory Hardware/TOTP MFA for All Admin Accounts", description="Enforce IdP MFA conditional access policy and revoke legacy password-only tokens.", priority="Critical", due_date="2027-01-10", status="Open", verified_by_auditor=False)
    db.add(rem1)
    db.flush()
    db.add(RemediationUpdate(organization_id=org1.id, remediation_id=rem1.id, author_id=user_map["itadmin@apexfintech.com"].id, status="In Progress", note="Rollout scheduled for IdP admin group."))

    # 13. Approvals, Notifications, Activity Logs, AI Analysis Records
    db.add(Approval(organization_id=org1.id, entity_type="Policy", entity_id=pol1.id, approver_id=user_map["ciso@apexfintech.com"].id, decision="Approved", note="Signed off by CISO"))
    db.add(Notification(organization_id=org1.id, title="Critical Risk RSK-001 Assigned", message="Admin MFA remediation due 2027-01-10."))
    db.add(ActivityLog(organization_id=org1.id, actor_id=user_map["analyst@apexfintech.com"].id, actor_email="analyst@apexfintech.com", actor_role="GRC Analyst", action="SEED_INIT", resource="Organization:Apex FinTech Global", details="Initialized GRC360 enterprise baseline."))

    ai_rec = AIAnalysisRecord(
        organization_id=org1.id,
        requested_by_id=user_map["analyst@apexfintech.com"].id,
        assistant_type="risk_intelligence",
        prompt_input="Administrator account lacks MFA on Enterprise Identity Provider",
        output_summary="Privileged credential exposure risk identified. Maps to ISO 27001 A.8.5, NIST CSF PR.AA-01, SOC 2 CC6.1, CIS 6.3.",
        model_used="grc360-deterministic-v1",
        review_status="PENDING_REVIEW",
    )
    db.add(ai_rec)
    db.flush()
    db.add(AIRecommendation(organization_id=org1.id, analysis_id=ai_rec.id, recommendation_type="Control Mapping", title="Enforce MFA via CTL-IAM-01", rationale="Requires analyst approval before modifying compliance mappings.", human_status="PENDING_REVIEW"))

    db.commit()
