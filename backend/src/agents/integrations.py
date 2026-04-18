"""MCP-style integration calls with audited, timed execution (parallel where independent)."""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from typing import Awaitable, Callable, List

from src.agents.context import run_context_get
from src.agents.persistence import log_tool_call
from src.agents.schemas import DomainAgentStructuredResponse
from src.config import settings

logger = logging.getLogger(__name__)

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


async def _audit(
    agent: str,
    tool_name: str,
    ok: bool,
    duration_ms: int,
    args_preview: str,
) -> None:
    ctx = run_context_get()
    db = ctx.get("db")
    tenant_id = ctx.get("tenant_id")
    if not db or not tenant_id:
        return
    try:
        await log_tool_call(
            db,
            tenant_id=tenant_id,
            agent=agent,
            tool_name=tool_name,
            ok=ok,
            duration_ms=duration_ms,
            args_preview=args_preview[:400],
            correlation_id=ctx.get("correlation_id"),
        )
    except Exception as e:
        logger.debug("tool audit skipped: %s", e)


async def _http_bearer(url: str, token: str, *, method: str = "GET") -> tuple[bool, int]:
    t0 = time.monotonic()
    if httpx is None:
        await _audit("system", url[:60], False, 0, "no httpx")
        return False, 0
    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            r = await client.request(
                method,
                url,
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
        ms = int((time.monotonic() - t0) * 1000)
        ok = r.status_code < 400
        return ok, ms
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        logger.debug("http tool %s: %s", url, e)
        return False, ms


def _qb_access_token() -> str | None:
    return settings.QUICKBOOKS_CLIENT_SECRET or None


def _sf_access_token() -> str | None:
    return settings.SALESFORCE_CLIENT_SECRET or None


def _mailchimp_dc(api_key: str) -> str:
    if "-" in api_key:
        return api_key.rsplit("-", 1)[-1].strip() or "us1"
    return "us1"


async def _probe_mailchimp(agent: str) -> str:
    key = (settings.MAILCHIMP_API_KEY or "").strip()
    if not key or httpx is None:
        return ""
    dc = _mailchimp_dc(key)
    url = f"https://{dc}.api.mailchimp.com/3.0/"
    t0 = time.monotonic()
    auth = base64.b64encode(f"anystring:{key}".encode()).decode()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(
                url,
                headers={"Authorization": f"Basic {auth}"},
            )
        ms = int((time.monotonic() - t0) * 1000)
        ok = r.status_code < 400
        await _audit(agent, "mailchimp_ping", ok, ms, "root")
        return "mailchimp:ping_ok" if ok else "mailchimp:ping_fail"
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        await _audit(agent, "mailchimp_ping", False, ms, str(e)[:120])
        return "mailchimp:ping_error"


async def _probe_slack(agent: str) -> str:
    tok = (settings.SLACK_BOT_TOKEN or "").strip()
    if not tok or httpx is None:
        return ""
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.post(
                "https://slack.com/api/auth.test",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ms = int((time.monotonic() - t0) * 1000)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        ok = r.status_code < 400 and bool(body.get("ok"))
        await _audit(agent, "slack_auth_test", ok, ms, "auth.test")
        return "slack:auth_ok" if ok else "slack:auth_fail"
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        await _audit(agent, "slack_auth_test", False, ms, str(e)[:120])
        return "slack:auth_error"


async def _run_gather(agent: str, coros: List[Callable[[], Awaitable[str]]]) -> List[str]:
    if not coros:
        return []
    tasks = [c() for c in coros]
    parts = await asyncio.gather(*tasks, return_exceptions=True)
    out: List[str] = []
    for p in parts:
        if isinstance(p, Exception):
            out.append(f"{agent}:probe_error:{type(p).__name__}")
        elif isinstance(p, str) and p:
            out.append(p)
    return out


async def execute_domain_tools(
    agent: str,
    task: str,
    structured: DomainAgentStructuredResponse,
) -> List[str]:
    _ = structured
    traces: List[str] = []

    if httpx is None:
        t0 = time.monotonic()
        traces.append(f"{agent}:integrations_no_httpx")
        await _audit(agent, "httpx_missing", True, int((time.monotonic() - t0) * 1000), task[:120])
        return traces

    probes: List[Callable[[], Awaitable[str]]] = []

    if agent == "finance" and settings.QUICKBOOKS_CLIENT_ID and _qb_access_token():

        async def _qb() -> str:
            t0 = time.monotonic()
            await _audit(
                "finance",
                "quickbooks_config",
                True,
                int((time.monotonic() - t0) * 1000),
                "finance",
            )
            return "quickbooks:oauth_configured"

        probes.append(_qb)

    if agent == "growth" and settings.SALESFORCE_CLIENT_ID and _sf_access_token():

        async def _sf() -> str:
            t0 = time.monotonic()
            await _audit(
                "growth",
                "salesforce_config",
                True,
                int((time.monotonic() - t0) * 1000),
                "growth",
            )
            return "salesforce:oauth_configured"

        probes.append(_sf)

    if agent == "talent" and (settings.BAMBOOHR_API_KEY or "").strip():

        async def _bh() -> str:
            t0 = time.monotonic()
            sub = (getattr(settings, "BAMBOOHR_SUBDOMAIN", "") or "").strip()
            key = (settings.BAMBOOHR_API_KEY or "").strip()
            if sub and httpx:
                url = f"https://api.bamboohr.com/api/gateway.php/{sub}/v1/employees/directory"
                try:
                    async with httpx.AsyncClient(timeout=20.0) as client:
                        r = await client.get(url, auth=(key, "x"))
                    ms = int((time.monotonic() - t0) * 1000)
                    ok = r.status_code < 400
                    await _audit("talent", "bamboohr_directory", ok, ms, sub)
                    if ok:
                        try:
                            data = r.json()
                            n = len(data) if isinstance(data, list) else 0
                            return f"bamboohr:directory_ok:{n}_employees"
                        except Exception:
                            return "bamboohr:directory_ok"
                    return "bamboohr:directory_http_fail"
                except Exception as e:
                    ms = int((time.monotonic() - t0) * 1000)
                    await _audit("talent", "bamboohr_directory", False, ms, str(e)[:120])
                    return "bamboohr:directory_error"
            await _audit(
                "talent", "bamboohr_config", True, int((time.monotonic() - t0) * 1000), "talent"
            )
            return "bamboohr:api_key_only_set_BAMBOOHR_SUBDOMAIN_for_live_directory"

        probes.append(_bh)

    if agent == "talent":

        async def _talent_omni_db() -> str:
            t0 = time.monotonic()
            ctx = run_context_get()
            db_session = ctx.get("db")
            tenant_id = ctx.get("tenant_id")
            if not db_session or not tenant_id:
                await _audit(
                    "talent",
                    "omni_talent_context",
                    True,
                    int((time.monotonic() - t0) * 1000),
                    "no_db_tenant",
                )
                return (
                    "talent:omni_context_no_db_tenant"
                    "_set_BAMBOOHR_SUBDOMAIN_and_BAMBOOHR_API_KEY_for_live_directory"
                )
            try:
                from src.modules.talent.service import TalentService

                m = await TalentService.get_candidate_metrics(str(tenant_id), db_session)
                n = int(m.get("total_candidates") or 0)
                ms = int((time.monotonic() - t0) * 1000)
                await _audit("talent", "omni_db_candidates", True, ms, str(n))
                return f"talent:omni_db_candidate_total:{n}"
            except Exception as e:
                ms = int((time.monotonic() - t0) * 1000)
                await _audit("talent", "omni_db_candidates", False, ms, str(e)[:120])
                return f"talent:omni_db_read_failed:{type(e).__name__}"

        probes.append(_talent_omni_db)

    if agent == "insight" and (
        (settings.OPENAI_API_KEY or "").strip()
        or (getattr(settings, "ANTHROPIC_API_KEY", "") or "").strip()
        or (getattr(settings, "GROQ_API_KEY", "") or "").strip()
    ):

        async def _ins_llm() -> str:
            t0 = time.monotonic()
            await _audit(
                "insight",
                "llm_stack_configured",
                True,
                int((time.monotonic() - t0) * 1000),
                "insight",
            )
            return "insight:llm_gateway_configured"

        probes.append(_ins_llm)

    if agent == "insight":

        async def _insight_omni_db() -> str:
            t0 = time.monotonic()
            ctx = run_context_get()
            db_session = ctx.get("db")
            tenant_id = ctx.get("tenant_id")
            if not db_session or not tenant_id:
                await _audit(
                    "insight",
                    "omni_insight_context",
                    True,
                    int((time.monotonic() - t0) * 1000),
                    "no_db_tenant",
                )
                return "insight:omni_context_no_db_tenant_workflow_counts_unavailable"
            try:
                from sqlalchemy import func, inspect, select

                from src.workflow.models import Workflow

                def _has_workflows_table(sync_conn) -> bool:
                    try:
                        return bool(inspect(sync_conn).has_table("workflows"))
                    except Exception:
                        return False

                if not await db_session.run_sync(_has_workflows_table):
                    ms = int((time.monotonic() - t0) * 1000)
                    await _audit("insight", "omni_workflow_count", True, ms, "no_table")
                    # SQL table is ``workflows`` (Alembic revision ``002_phase2_modules``), not ``omni_workflows``.
                    # Keep substring ``apply_alembic_002_phase2_modules`` for regression / external probes.
                    return "insight:workflows_table_missing_apply_alembic_002_phase2_modules"

                r = await db_session.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(Workflow.tenant_id == str(tenant_id))
                )
                n = int(r.scalar() or 0)
                ms = int((time.monotonic() - t0) * 1000)
                await _audit("insight", "omni_workflow_count", True, ms, str(n))
                return f"insight:omni_workflow_rows:{n}"
            except Exception as e:
                ms = int((time.monotonic() - t0) * 1000)
                await _audit("insight", "omni_workflow_count", False, ms, str(e)[:120])
                return f"insight:omni_db_read_failed:{type(e).__name__}"

        probes.append(_insight_omni_db)

    if agent in ("finance", "growth") and settings.STRIPE_API_KEY:

        async def _st() -> str:
            ok, ms = await _http_bearer(
                "https://api.stripe.com/v1/balance", settings.STRIPE_API_KEY
            )
            await _audit(agent, "stripe_balance", ok, ms, "stripe")
            return "stripe:balance_ok" if ok else "stripe:balance_fail"

        probes.append(_st)

    # Growth: parallel CRM-adjacent signals (Stripe + optional Mailchimp list health)
    if agent == "growth" and (settings.MAILCHIMP_API_KEY or "").strip():

        async def _mc_g() -> str:
            return await _probe_mailchimp("growth")

        probes.append(_mc_g)

    # Market: channels the agent will eventually use for outbound
    if agent == "market":
        if (settings.MAILCHIMP_API_KEY or "").strip():

            async def _mc_m() -> str:
                return await _probe_mailchimp("market")

            probes.append(_mc_m)
        if (settings.SLACK_BOT_TOKEN or "").strip():

            async def _sl_m() -> str:
                return await _probe_slack("market")

            probes.append(_sl_m)

    if probes:
        traces.extend(await _run_gather(agent, probes))
    else:
        t0 = time.monotonic()
        traces.append(f"{agent}:integrations_stub:{int(time.time())}")
        await _audit(agent, "stub", True, int((time.monotonic() - t0) * 1000), task[:120])

    return traces
