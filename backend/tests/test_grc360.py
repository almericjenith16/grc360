from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

TEST_DB = BACKEND_DIR / "test_grc360.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()


def login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/api/auth/login", json={"email": email, "password": "Grc360!DemoUser"})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_rbac_all_roles_and_backend_enforcement(client: TestClient):
    roles = [
        "admin@apexfintech.com",
        "analyst@apexfintech.com",
        "riskmgr@apexfintech.com",
        "auditor@apexfintech.com",
        "compliance@apexfintech.com",
        "itadmin@apexfintech.com",
        "owner@apexfintech.com",
        "ciso@apexfintech.com",
    ]
    for email in roles:
        headers = login(client, email)
        me = client.get("/api/auth/me", headers=headers)
        assert me.status_code == 200

    # Control Owner cannot approve risks or publish policies (backend RBAC check)
    owner_h = login(client, "owner@apexfintech.com")
    assert client.post("/api/risks/1/approve", headers=owner_h, json={"decision": "Approved"}).status_code == 403
    assert client.post("/api/policies/2/publish", headers=owner_h, json={"comments": "Try"}).status_code == 403

    # IT Admin cannot verify remediation closure (only Internal Auditor / Super Admin)
    it_h = login(client, "itadmin@apexfintech.com")
    assert client.post("/api/remediations/1/verify", headers=it_h).status_code == 403


def test_organization_isolation(client: TestClient):
    org2_h = login(client, "admin@novahealth.org")
    risks_org2 = client.get("/api/risks", headers=org2_h).json()
    codes = {r["code"] for r in risks_org2}
    assert "RSK-901" in codes
    assert "RSK-001" not in codes
    # Cannot access Org 1 risk #1
    assert client.post("/api/risks/1/approve", headers=org2_h, json={"decision": "Approved"}).status_code == 404


def test_all_five_end_to_end_workflows(client: TestClient):
    analyst_h = login(client, "analyst@apexfintech.com")
    riskmgr_h = login(client, "riskmgr@apexfintech.com")
    auditor_h = login(client, "auditor@apexfintech.com")
    compliance_h = login(client, "compliance@apexfintech.com")
    it_h = login(client, "itadmin@apexfintech.com")

    # 1. Risk Lifecycle: Identify -> Assess -> Approve
    r_create = client.post(
        "/api/risks",
        headers=analyst_h,
        json={"title": "Unencrypted staging bucket", "category": "Cloud", "likelihood": 4, "impact": 5},
    )
    assert r_create.status_code == 201
    rid = r_create.json()["id"]
    assert client.post(
        f"/api/risks/{rid}/assess",
        headers=analyst_h,
        json={"likelihood": 4, "impact": 5, "residual_likelihood": 1, "residual_impact": 3, "action_plan": "Enable KMS"},
    ).json()["inherent_score"] == 20
    assert client.post(f"/api/risks/{rid}/approve", headers=riskmgr_h, json={"decision": "Approved"}).json()["status"] == "Approved"

    # 2. Compliance & Control Lifecycle: Create Control -> Map -> Upload Evidence -> Review -> Test
    ctl_id = client.post("/api/controls", headers=compliance_h, json={"control_code": "CTL-CLD-99", "title": "S3 KMS Block"}).json()["id"]
    assert client.post(f"/api/controls/{ctl_id}/map", headers=compliance_h, json={"requirement_id": 1, "risk_id": rid}).status_code == 200
    ev_res = client.post(
        "/api/evidence",
        headers=it_h,
        data={"title": "MFA Policy Proof", "category": "IdP Export", "summary": "MFA enforced", "control_id": str(ctl_id)},
        files={"file": ("mfa_proof.txt", b"MFA=REQUIRED", "text/plain")},
    )
    assert ev_res.status_code == 201
    ev_id = ev_res.json()["id"]
    assert client.post(f"/api/evidence/{ev_id}/review", headers=auditor_h, json={"decision": "Approved"}).json()["status"] == "Approved"
    assert client.post(f"/api/controls/{ctl_id}/test", headers=auditor_h, json={"audit_id": 1, "procedure": "Config check", "result": "Effective"}).json()["implementation_status"] == "Implemented"

    # 3. Audit & Remediation Lifecycle: Create Audit -> Finding -> Remediation -> Update -> Auditor Verify Closure
    audit_id = client.post("/api/audits", headers=auditor_h, json={"title": "Cloud Storage Audit"}).json()["id"]
    finding_id = client.post(f"/api/audits/{audit_id}/findings", headers=auditor_h, json={"control_id": ctl_id, "title": "Bucket public ACL", "observation": "Found ACL"}).json()["id"]
    rem_id = client.post("/api/remediations", headers=analyst_h, json={"title": "Disable public ACL", "risk_id": rid, "finding_id": finding_id}).json()["id"]
    assert client.post(f"/api/remediations/{rem_id}/update", headers=it_h, json={"status": "Remediated", "note": "Fixed ACL"}).json()["status"] == "Remediated"
    verified = client.post(f"/api/remediations/{rem_id}/verify", headers=auditor_h).json()
    assert verified["status"] == "Closed" and verified["verified_by_auditor"] is True

    # 4. Policy Lifecycle: Draft -> Review -> Publish
    pol_id = client.post("/api/policies", headers=analyst_h, json={"title": "Zero Trust Policy", "content": "Verify explicitly"}).json()["id"]
    assert client.post(f"/api/policies/{pol_id}/review", headers=analyst_h, json={"new_version": "1.1", "content": "Updated text"}).json()["status"] == "In Review"
    assert client.post(f"/api/policies/{pol_id}/publish", headers=compliance_h, json={"comments": "Published"}).json()["status"] == "Published"

    # 5. AI Lifecycle: Analyze -> Human Review
    ai_res = client.post("/api/ai/analyze", headers=analyst_h, json={"assistant_type": "risk_intelligence", "prompt_input": "Admin account without MFA"}).json()
    assert ai_res["review_status"] == "PENDING_REVIEW"
    assert client.post(f"/api/ai/analyses/{ai_res['id']}/review", headers=analyst_h, json={"decision": "APPROVED"}).json()["review_status"] == "APPROVED"


def test_pdf_and_excel_exports(client: TestClient):
    ciso_h = login(client, "ciso@apexfintech.com")
    pdf = client.get("/api/reports/executive.pdf", headers=ciso_h)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"

    xlsx = client.get("/api/reports/executive.xlsx", headers=ciso_h)
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"
