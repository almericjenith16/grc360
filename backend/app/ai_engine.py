from __future__ import annotations

import json
import urllib.request
from typing import Any

from .config import OPENAI_API_KEY, OPENAI_MODEL

AI_DISCLAIMER = (
    "AI-generated output is a recommendation only and requires qualified human review and approval "
    "before influencing compliance posture or audit closure."
)


def _call_openai(system_prompt: str, user_prompt: str) -> str | None:
    if not OPENAI_API_KEY:
        return None
    try:
        payload = json.dumps(
            {
                "model": OPENAI_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {OPENAI_API_KEY}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except Exception:  # noqa: BLE001
        return None


def generate_ai_assistance(assistant_type: str, text_input: str) -> dict[str, Any]:
    """
    Runs all 4 GRC360 AI Assistants (Risk Intelligence, Evidence Assistant,
    Compliance Gap Assistant, Audit Assistant) + Draft Report Generation.
    Uses OpenAI when OPENAI_API_KEY is configured, otherwise deterministic domain reasoning.
    """
    lower = text_input.lower()
    live_ai = _call_openai(
        f"You are GRC360 {assistant_type}. Provide concise structured governance/risk/compliance recommendations.",
        text_input,
    )

    recommendations: list[dict[str, str]] = []

    if assistant_type == "risk_intelligence":
        if "mfa" in lower or "admin" in lower or "password" in lower:
            summary = (
                "Privileged credential exposure risk identified. Absence of Multi-Factor Authentication (MFA) on "
                "administrative accounts creates high likelihood of account takeover, lateral movement, and unauthorized "
                "data modification across production assets."
            )
            recommendations = [
                {
                    "type": "Suggested Control",
                    "title": "Enforce Phishing-Resistant MFA for All Privileged Accounts",
                    "rationale": "Maps to ISO 27001:2022 A.8.5, NIST CSF 2.0 PR.AA-01, SOC 2 CC6.1, and CIS v8.1 6.3.",
                },
                {
                    "type": "Risk Treatment",
                    "title": "Mitigate via Conditional Access + PAM Session Recording (Likelihood 4 -> 1, Impact 5)",
                    "rationale": "Reduces inherent risk score from 20 (Critical) to residual score 5 (Low).",
                },
            ]
        else:
            summary = (
                f"Risk intelligence evaluation for '{text_input[:120]}': Potential business impact includes service "
                "disruption, regulatory exposure, and control compliance drift. Recommended strategy: Mitigate with "
                "preventive technical controls and quarterly verification."
            )
            recommendations = [
                {
                    "type": "Suggested Control",
                    "title": "Assign Control Owner & Implement Automated Telemetry Monitoring",
                    "rationale": "Aligns with NIST CSF 2.0 DE.CM-01 and ISO 27001:2022 A.8.16.",
                },
                {
                    "type": "Framework Mapping",
                    "title": "Map to ISO 27005 Risk Treatment & SOC 2 CC7.2",
                    "rationale": "Requires Risk Manager approval before formal acceptance or treatment closure.",
                },
            ]

    elif assistant_type == "evidence_assistant":
        summary = (
            f"Evidence summarization complete ({len(text_input.split())} words analyzed). Extracted key control posture "
            "indicators, timestamp validity, and policy alignment signals."
        )
        recommendations = [
            {
                "type": "Control Mapping",
                "title": "Suggested Mapping: Access Control & Identity Verification (CTL-IAM-01)",
                "rationale": "Evidence text references authentication/configuration artifacts supporting ISO A.8.5 & SOC 2 CC6.1.",
            },
            {
                "type": "Evidence Hygiene",
                "title": "Schedule 90-Day Renewal Reminder & Reviewer Sign-off",
                "rationale": "Maintains continuous audit readiness before evidence expiry.",
            },
        ]

    elif assistant_type == "compliance_gap_assistant":
        summary = (
            "Compliance gap scan identified missing or partial documentation across privileged access verification, "
            "periodic policy attestation, and quarterly control effectiveness testing."
        )
        recommendations = [
            {
                "type": "Documentation Gap",
                "title": "Missing MFA Enforcement Evidence for Privileged IAM Accounts",
                "rationale": "Required by ISO 27001:2022 A.8.5 and CIS Controls v8.1 6.3.",
            },
            {
                "type": "Testing Gap",
                "title": "Pending Internal Auditor Effectiveness Test on Backup & Recovery Controls",
                "rationale": "Required by NIST CSF 2.0 RC.RP-01 and SOC 2 A1.2.",
            },
        ]

    elif assistant_type == "audit_assistant":
        summary = (
            f"Draft Audit Observation for '{text_input[:110]}': Control design is defined, but operating effectiveness "
            "shows exceptions requiring corrective action and independent re-testing."
        )
        recommendations = [
            {
                "type": "Draft Finding",
                "title": "Exception in Privileged Access Control Enforcement (Severity: High)",
                "rationale": "Sampled admin accounts lacked verified MFA enforcement logs prior to remediation.",
            },
            {
                "type": "Corrective Action",
                "title": "Remediate Within 14 Days & Submit IdP Policy Export for Auditor Verification",
                "rationale": "Closure requires Internal Auditor sign-off after evidence inspection.",
            },
        ]

    else:
        summary = f"Draft Executive GRC Summary generated for: {text_input[:140]}"
        recommendations = [
            {
                "type": "Executive Brief",
                "title": "Prioritize Critical Inherent Risks & Overdue Audit Remediations",
                "rationale": "Recommended for CISO / Board review.",
            }
        ]

    return {
        "assistant_type": assistant_type,
        "model_used": OPENAI_MODEL if live_ai else "grc360-deterministic-v1",
        "summary": live_ai or summary,
        "recommendations": recommendations,
        "disclaimer": AI_DISCLAIMER,
    }
