#!/usr/bin/env python3
"""
OmniFlow × Twenty CRM Test Scenario (PDF v2.0) — analysis + timed checks.

Does not print API keys. Writes a structured report to stdout.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# Run from backend/: PYTHONPATH=.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8000/api/v1"

PDF_GOAL_TWENTY = (
    "We are 60 days from Q3 close. Pull every open opportunity above $20K "
    "from our Twenty CRM, score and prioritise them, identify the top 5 "
    "at-risk accounts, draft personalised re-engagement emails via Mailchimp, "
    "flag the single largest deal for VP approval before sending, write the "
    "updated health score and next-action note back into Twenty for each deal, "
    "and give me a plain-English summary I can paste into the board deck."
)


@dataclass
class StepResult:
    name: str
    seconds: float
    ok: bool
    detail: str = ""


@dataclass
class Report:
    steps: List[StepResult] = field(default_factory=list)
    findings: List[str] = field(default_factory=list)
    pdf_vs_code: List[Tuple[str, str, str]] = field(default_factory=list)  # tc, pdf expects, code reality


def _http(method: str, path: str, body: Optional[Dict] = None, timeout: float = 600.0) -> Tuple[float, int, Any]:
    url = f"{BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method=method,
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return time.perf_counter() - t0, resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(err)
        except Exception:
            parsed = {"detail": err[:500]}
        return time.perf_counter() - t0, e.code, parsed
    except Exception as e:
        return time.perf_counter() - t0, 0, {"error": str(e)}


def _fill_pdf_vs_code() -> List[Tuple[str, str, str]]:
    return [
        ("TC-01", "GET Twenty /rest/metadata/objects/opportunities", "No metadata client; TwentyRestClient has REST CRUD only"),
        ("TC-01", "Roadmap: all 10 caps implemented", "Roadmap has 10 categories; many items still partial"),
        ("TC-01", "GET /agents/status crm_backend: twenty", "Status shows providers via CRM routes; no single crm_backend field"),
        ("TC-02", "GraphQL opportunities + nested people", "No GraphQL in twenty_client.py"),
        ("TC-05", "Batch PATCH /rest/opportunities ≤60", "TwentyRestClient.patch_opportunity single-id; adapter does not expose batch"),
        ("TC-06", "POST /agents/runs/{id}/approve", "POST /api/v1/agents/interrupts/{id}/resolve"),
        ("TC-06", "Mailchimp campaign_draft/send in run", "Not orchestrated as PDF; MAILCHIMP_API_KEY separate"),
        ("TC-07", "Twenty webhook → OmniFlow", "Dedicated /webhooks/twenty listener not in agent path"),
        ("TC-07", "Twenty workflow /workflows/invoke", "Not implemented in twenty_client"),
        ("API", "POST /agents/runs + crm + email_integration JSON", "POST /agents/run {goal, thread_id?} only"),
        ("Adapter", "Twenty CRM operations", "twenty adapter: health, create_lead→people|companies, search_contacts→people, query generic GET"),
    ]


async def _probe_twenty() -> StepResult:
    from src.config import settings
    from src.integrations.twenty_client import TwentyRestClient

    t0 = time.perf_counter()
    c = TwentyRestClient()
    if not c.configured():
        has_url = bool((settings.TWENTY_SERVER_URL or "").strip())
        has_key = bool((settings.TWENTY_API_KEY or "").strip())
        return StepResult(
            "TwentyRestClient (live probe)",
            time.perf_counter() - t0,
            True,
            f"skipped — url_set={has_url} api_key_set={has_key}",
        )
    hz = await c.healthz()
    sec = time.perf_counter() - t0
    ok = bool(hz.get("ok"))
    # Optional: GET companies list (read-only)
    t1 = time.perf_counter()
    companies = await c.request("GET", f"{c.rest_prefix}/companies?limit=1")
    sec2 = time.perf_counter() - t1
    detail = f"healthz_ok={hz.get('ok')} status={hz.get('status_code')} companies_req_ms≈{int(sec2*1000)} ok={companies.get('ok')}"
    return StepResult("TwentyRestClient healthz + GET companies", sec + sec2, ok and companies.get("ok", False), detail)


def _roadmap_caps_implemented_count(roadmap: Any) -> Tuple[int, int]:
    if not isinstance(roadmap, dict):
        return 0, 0
    imp = part = 0
    for c in roadmap.get("categories") or []:
        for it in c.get("items") or []:
            s = it.get("status", "")
            if s == "implemented":
                imp += 1
            elif s == "partial":
                part += 1
    return imp, part


def run_pytest(files: List[str]) -> StepResult:
    t0 = time.perf_counter()
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        *files,
        "-q",
        "--no-cov",
        "--tb=no",
    ]
    p = subprocess.run(cmd, cwd=os.path.dirname(os.path.dirname(__file__)), capture_output=True, text=True)
    sec = time.perf_counter() - t0
    ok = p.returncode == 0
    tail = (p.stdout + p.stderr)[-400:]
    return StepResult(f"pytest {' '.join(files)}", sec, ok, tail.replace("\n", " ")[:200])


def main() -> int:
    report = Report()
    report.pdf_vs_code = _fill_pdf_vs_code()

    t_script = time.perf_counter()

    # --- HTTP ---
    for name, path, method, body, to in [
        ("GET /agents/roadmap", "/agents/roadmap", "GET", None, 60.0),
        ("GET /agents/status", "/agents/status", "GET", None, 60.0),
        ("GET /agents/crm/capabilities", "/agents/crm/capabilities", "GET", None, 60.0),
    ]:
        sec, code, data = _http(method, path, body, timeout=to)
        ok = code == 200
        detail = ""
        if name.endswith("crm/capabilities") and isinstance(data, dict):
            provs = data.get("providers") or []
            detail = f"providers={provs}"
        if name.endswith("roadmap") and ok:
            imp, part = _roadmap_caps_implemented_count(data)
            detail = f"items_implemented={imp} partial={part}"
            report.findings.append(f"Roadmap item counts: {imp} implemented, {part} partial (PDF TC-01 wants all caps implemented).")
        if name.endswith("status") and ok and isinstance(data, dict):
            report.findings.append(
                f"LLM backend: {data.get('resolved_llm_backend')} model={data.get('active_llm_model')}"
            )
        report.steps.append(StepResult(name, sec, ok, detail or f"http_{code}"))

    sec, code, data = _http(
        "POST",
        "/agents/run",
        {"goal": PDF_GOAL_TWENTY, "thread_id": "twenty-pdf-scenario-run"},
        timeout=600.0,
    )
    ok = code == 200 and isinstance(data, dict)
    detail = ""
    if ok:
        plan = data.get("plan") or []
        detail = f"plan_steps={len(plan)} done={data.get('done')} pending_interrupt={data.get('pending_interrupt')}"
        report.findings.append(f"Agent run (Twenty-scenario goal): {len(plan)} plan steps; done={data.get('done')}.")
        if data.get("pending_interrupt"):
            report.findings.append("HITL: pending_interrupt=True (aligns with PDF gate concept; resolve via /agents/interrupts/{id}/resolve).")
    report.steps.append(StepResult("POST /agents/run (PDF Twenty goal)", sec, ok, detail or str(data)[:120]))

    sec, code, data = _http("GET", "/agents/interrupts/pending", None, 30.0)
    n = len(data.get("items", [])) if isinstance(data, dict) else 0
    report.steps.append(StepResult("GET /agents/interrupts/pending", sec, code == 200, f"items={n}"))

    # --- Twenty async probe ---
    tw = asyncio.run(_probe_twenty())
    report.steps.append(tw)
    if "skipped" not in tw.detail:
        report.findings.append(f"Twenty live: {tw.detail}")

    # --- Pytest suites ---
    root = os.path.dirname(os.path.dirname(__file__))
    for suite in [
        ["tests/test_techventures_twenty_mailpit.py"],
        ["tests/test_omni_copilot.py"],
        ["tests/test_agent_contracts.py"],
    ]:
        report.steps.append(run_pytest(suite))

    total_http = sum(s.seconds for s in report.steps if s.name.startswith("GET") or s.name.startswith("POST"))

    # --- Print report ---
    print("=" * 78)
    print("OMNIFLOW × TWENTY CRM TEST SCENARIO (PDF v2.0) — COMPREHENSIVE REPORT")
    print("=" * 78)
    print()
    print("1) DOCUMENT SUMMARY (v2.0 correction)")
    print("-" * 78)
    print("  • Single CRM: Twenty (open-source), not 20 vendors.")
    print("  • APIs described: REST, GraphQL, metadata, webhooks, workflow engine + Mailchimp.")
    print("  • NL goal: Q3 pipeline rescue — opportunities >$20K, scoring, Mailchimp, HITL, writes back to Twenty.")
    print("  • 9 test cases, 35 assertions (per PDF).")
    print()
    print("2) PDF vs CURRENT CODEBASE (high-signal gaps)")
    print("-" * 78)
    for tc, pdf_e, code_r in report.pdf_vs_code:
        print(f"  [{tc}] PDF: {pdf_e}")
        print(f"         Code: {code_r}")
    print()
    print("3) TIMED PROCESSES")
    print("-" * 78)
    w = max(len(s.name) for s in report.steps)
    for s in report.steps:
        st = "OK" if s.ok else "FAIL/SKIP"
        print(f"  {s.name:<{w}}  {s.seconds:8.3f}s  {st}  {s.detail[:70]}")
    print(f"  {'Sum (HTTP GET+POST only)':<{w}}  {total_http:8.3f}s")
    print(f"  {'Total script wall':<{w}}  {time.perf_counter() - t_script:8.3f}s")
    print()
    print("4) RUNTIME FINDINGS")
    print("-" * 78)
    for f in report.findings:
        print(f"  • {f}")
    print()
    print("5) CONCLUSION")
    print("-" * 78)
    print("  The PDF describes a full Twenty+Mailchimp platform test; OmniFlow today exposes Twenty")
    print("  via a thin REST adapter (health, companies create, generic GET) without GraphQL, metadata,")
    print("  batch opportunity PATCH in the CRM gateway, webhooks, or workflow invoke. Agent runs use")
    print("  POST /agents/run and planner-driven steps — not POST /agents/runs with embedded CRM config.")
    print("  Use backend/infra/twenty + TWENTY_API_KEY for live REST checks; extend twenty_client + adapter")
    print("  to close TC-01–TC-09 as written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
