#!/usr/bin/env python3
"""Time PDF scenario API checks against local OmniFlow (no auth if AGENTS_AUTH_DISABLED)."""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple

BASE = "http://127.0.0.1:8000/api/v1"

PDF_GOAL = (
    "We are 60 days from Q3 close. Pull every open deal above $20K across "
    "all regional CRMs, score and prioritise them, identify the top 5 "
    "at-risk accounts, draft personalised re-engagement emails via Mailchimp, "
    "flag the single largest deal for VP approval before sending, update deal "
    "health and next-action fields in each CRM, and give me a plain-English "
    "pipeline summary I can paste into the board deck."
)


def _request(
    method: str,
    path: str,
    *,
    body: Dict[str, Any] | None = None,
    timeout: float = 600.0,
) -> Tuple[float, int, Any]:
    url = f"{BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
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
            elapsed = time.perf_counter() - t0
            return elapsed, resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        elapsed = time.perf_counter() - t0
        try:
            err_body = e.read().decode("utf-8")
            parsed = json.loads(err_body) if err_body else {"raw": err_body}
        except Exception:
            parsed = {"error": str(e)}
        return elapsed, e.code, parsed


def main() -> int:
    rows: List[Tuple[str, float, str, str]] = []
    findings: List[str] = []

    # --- Local matrix (no HTTP) ---
    t0 = time.perf_counter()
    from src.agents.capability_matrix import get_product_capability_matrix

    matrix = get_product_capability_matrix()
    t_matrix = time.perf_counter() - t0
    rows.append(("Load capability_matrix (Python)", t_matrix, "ok", "in-process"))

    imp = part = 0
    for c in matrix.get("categories", []):
        for it in c.get("items", []):
            s = it.get("status", "")
            if s == "implemented":
                imp += 1
            elif s == "partial":
                part += 1
    findings.append(f"Roadmap totals: {imp} implemented, {part} partial (PDF claims 10 caps all exercised).")

    # --- GET roadmap ---
    elapsed, code, roadmap = _request("GET", "/agents/roadmap", timeout=60.0)
    rows.append(("GET /api/v1/agents/roadmap", elapsed, "ok" if code == 200 else f"http_{code}", ""))
    if code != 200:
        findings.append(f"Roadmap HTTP failed: {code} {roadmap}")

    # --- GET status ---
    elapsed, code, status = _request("GET", "/agents/status", timeout=60.0)
    rows.append(("GET /api/v1/agents/status", elapsed, "ok" if code == 200 else f"http_{code}", ""))
    if code == 200 and isinstance(status, dict):
        findings.append(
            f"LLM: resolved={status.get('resolved_llm_backend')} model={status.get('active_llm_model')}"
        )

    # --- POST agents/run (PDF goal) ---
    elapsed, code, run = _request(
        "POST",
        "/agents/run",
        body={"goal": PDF_GOAL, "thread_id": "q3-pipeline-rescue-benchmark-001"},
        timeout=600.0,
    )
    ok_run = code == 200 and isinstance(run, dict)
    rows.append(
        (
            "POST /api/v1/agents/run (PDF NL goal)",
            elapsed,
            "ok" if ok_run else f"http_{code}",
            f"done={run.get('done') if isinstance(run, dict) else 'n/a'}",
        )
    )

    if ok_run:
        plan = run.get("plan") or []
        findings.append(f"Plan steps returned: {len(plan)} (PDF TC-01 expects 8).")
        if plan:
            findings.append(f"First step sample: id={plan[0].get('id', plan[0])}")
        findings.append(f"done={run.get('done')} pending_interrupt={run.get('pending_interrupt')}")
        err = run.get("error")
        if err:
            findings.append(f"Run error field: {err}")
        pr = run.get("plan_results") or {}
        if isinstance(pr, dict):
            for sid, res in list(pr.items())[:3]:
                if isinstance(res, dict):
                    findings.append(
                        f"  step {sid}: agent={res.get('agent')} status={res.get('status')} "
                        f"risk={res.get('risk')}"
                    )
        out_preview = ""
        if isinstance(pr, dict):
            for res in pr.values():
                if isinstance(res, dict) and res.get("output"):
                    out_preview = str(res.get("output", ""))[:200]
                    break
        if "[offline]" in out_preview or "Offline stub" in out_preview:
            findings.append("Executor used offline/stub LLM output (check model + API key).")
    else:
        findings.append(f"Run failed: HTTP {code} body={str(run)[:500]}")

    # --- GET interrupts/pending (may 403 if auth) ---
    elapsed, code, intr = _request("GET", "/agents/interrupts/pending", timeout=30.0)
    rows.append(
        (
            "GET /api/v1/agents/interrupts/pending",
            elapsed,
            "ok" if code == 200 else f"http_{code}",
            "",
        )
    )
    if code == 200 and isinstance(intr, dict):
        n = len(intr.get("items") or [])
        findings.append(f"Pending HITL interrupts: {n}")

    # --- Report ---
    print("=" * 72)
    print("OMNIFLOW PDF SCENARIO BENCHMARK — timing report")
    print("=" * 72)
    w_proc, w_sec, w_st, w_note = max(len(r[0]) for r in rows), 12, 10, 20
    print(f"{'Process':<{w_proc}}  {'Seconds':>{w_sec}}  {'Status':<{w_st}}  Note")
    print("-" * 72)
    total_http = 0.0
    for name, sec, st, note in rows:
        if name.startswith("GET") or name.startswith("POST"):
            total_http += sec
        print(f"{name:<{w_proc}}  {sec:>{w_sec}.3f}  {st:<{w_st}}  {note[:w_note]}")
    print("-" * 72)
    print(f"{'Sum (HTTP steps only)':<{w_proc}}  {total_http:>{w_sec}.3f}")
    print()
    print("Findings vs OmniFlow_Test_Scenario.pdf")
    print("-" * 72)
    for f in findings:
        print(f"  • {f}")
    print()
    print("PDF API gaps (document vs this codebase)")
    print("-" * 72)
    print("  • PDF: POST /agents/runs + crm_adapters[20] — Code: POST /agents/run {goal, thread_id} only.")
    print("  • PDF: GET/POST /agents/runs/{id}, /approve — Code: HITL via /agents/interrupts/*")
    print("  • PDF: 20 named CRM instances — Code: env registry (typically 0–4 providers + noop).")
    print("  • PDF: Mailchimp campaign_draft/send in run — Code: not wired as PDF describes.")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, ".")
    raise SystemExit(main())
