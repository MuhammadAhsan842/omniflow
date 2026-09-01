"""
Enterprise connector catalog — dynamic status from env + live probes (no secrets in response).

Maps the OmniFlow integrations story (Growth / Finance / Talent / Market) to real configuration
and HTTP reachability where credentials exist.
"""

from __future__ import annotations

import asyncio
import base64
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple

from src.config import settings
from src.integrations.extras_routes import crm_provider_health_rows

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]

ConnectorStatus = Literal["connected", "degraded", "off"]


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


def _mailchimp_dc(api_key: str) -> str:
    if "-" in api_key:
        return api_key.rsplit("-", 1)[-1].strip() or "us1"
    return "us1"


async def _probe_stripe() -> Tuple[bool, str, Optional[int]]:
    key = (settings.STRIPE_API_KEY or "").strip()
    if not key:
        return False, "No STRIPE_API_KEY", None
    if httpx is None:
        return False, "httpx not installed", None
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(
                "https://api.stripe.com/v1/balance",
                headers={"Authorization": f"Bearer {key}"},
            )
        ms = _ms(t0)
        if r.status_code < 400:
            return True, f"Balance API · {ms} ms", ms
        return False, f"HTTP {r.status_code}", ms
    except Exception as e:
        return False, str(e)[:120], _ms(t0)


async def _probe_bamboohr() -> Tuple[bool, str, Optional[int]]:
    sub = (settings.BAMBOOHR_SUBDOMAIN or "").strip()
    key = (settings.BAMBOOHR_API_KEY or "").strip()
    if not key:
        return False, "No BAMBOOHR_API_KEY", None
    if not sub:
        return False, "Set BAMBOOHR_SUBDOMAIN for live directory API", None
    if httpx is None:
        return False, "httpx not installed", None
    url = f"https://api.bamboohr.com/api/gateway.php/{sub}/v1/employees/directory"
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=18.0) as client:
            r = await client.get(url, auth=(key, "x"))
        ms = _ms(t0)
        if r.status_code < 400:
            return True, f"Directory API · {ms} ms", ms
        return False, f"HTTP {r.status_code}", ms
    except Exception as e:
        return False, str(e)[:120], _ms(t0)


async def _probe_mailchimp() -> Tuple[bool, str, Optional[int]]:
    key = (settings.MAILCHIMP_API_KEY or "").strip()
    if not key:
        return False, "No MAILCHIMP_API_KEY", None
    if httpx is None:
        return False, "httpx not installed", None
    dc = _mailchimp_dc(key)
    auth = base64.b64encode(f"anystring:{key}".encode()).decode()
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(
                f"https://{dc}.api.mailchimp.com/3.0/",
                headers={"Authorization": f"Basic {auth}"},
            )
        ms = _ms(t0)
        if r.status_code < 400:
            return True, f"Marketing API · {ms} ms", ms
        return False, f"HTTP {r.status_code}", ms
    except Exception as e:
        return False, str(e)[:120], _ms(t0)


async def _probe_slack_bot() -> Tuple[bool, str, Optional[int]]:
    tok = (settings.SLACK_BOT_TOKEN or "").strip()
    if not tok:
        return False, "", None
    if httpx is None:
        return False, "httpx not installed", None
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.post(
                "https://slack.com/api/auth.test",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ms = _ms(t0)
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        ok = r.status_code < 400 and bool(body.get("ok"))
        if ok:
            team = body.get("team", "") or body.get("url", "")
            return True, (f"auth.test OK · {ms} ms" + (f" · {team}" if team else ""))[:160], ms
        return False, f"auth.test failed · HTTP {r.status_code}", ms
    except Exception as e:
        return False, str(e)[:120], _ms(t0)


async def _probe_open_api(
    url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 12.0
) -> Tuple[bool, str, Optional[int]]:
    """GET a credential-free open-data API; success is any non-error HTTP status.

    Powers the prospecting connectors (NPI Registry, GLEIF, SEC EDGAR) — open
    government / open-data APIs that need no key, so status is purely reachability.
    """
    if httpx is None:
        return False, "httpx not installed", None
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            r = await client.get(url, headers=headers or {})
        ms = _ms(t0)
        if r.status_code < 400:
            return True, f"{ms} ms", ms
        return False, f"HTTP {r.status_code}", ms
    except Exception as e:
        return False, str(e)[:120], _ms(t0)


def _crm_row(crm_map: Dict[str, Any], provider: str) -> Optional[Dict[str, Any]]:
    return crm_map.get(provider.lower())


def _merge_status(
    has_creds: bool,
    probe_ok: Optional[bool],
    probe_detail: str,
    fallback_detail: str,
) -> Tuple[ConnectorStatus, str]:
    if not has_creds:
        return "off", fallback_detail
    if probe_ok is True:
        return "connected", probe_detail or "Reachable"
    if probe_ok is False:
        return "degraded", probe_detail or "Probe failed"
    # creds but no probe run
    return "degraded", probe_detail or "Partial configuration"


def _oss_connector(
    cid: str, icon: str, name: str, category: str, detail: str
) -> Dict[str, Any]:
    """An open-source, self-hostable connector — `off` until an instance is configured."""
    return {
        "id": cid,
        "icon": icon,
        "name": name,
        "category": category,
        "status": "off",
        "detail": detail,
        "latency_ms": None,
        "oss": True,
    }


async def build_integration_catalog() -> Dict[str, Any]:
    crm_rows = await crm_provider_health_rows()
    crm_map: Dict[str, Any] = {}
    for row in crm_rows:
        pid = str(row.get("provider") or "").strip().lower()
        if pid:
            crm_map[pid] = row

    (
        stripe_t, bh_t, mc_t, slack_t,
        npi_t, gleif_t, sec_t,
    ) = await asyncio.gather(
        _probe_stripe(),
        _probe_bamboohr(),
        _probe_mailchimp(),
        _probe_slack_bot(),
        _probe_open_api(
            "https://npiregistry.cms.hhs.gov/api/?version=2.1&city=Hartford&state=CT&limit=1"
        ),
        _probe_open_api("https://api.gleif.org/api/v1/lei-records?page%5Bsize%5D=1"),
        _probe_open_api(
            "https://data.sec.gov/submissions/CIK0000320193.json",
            headers={"User-Agent": "OmniFlow/1.0 integrations@omniflow.dev"},
        ),
    )

    # --- Salesforce (CRM registry probe) ---
    sf_row = _crm_row(crm_map, "salesforce")
    sf_status: ConnectorStatus
    sf_detail: str
    sf_ms: Optional[int] = None
    has_sf = bool(
        (getattr(settings, "SALESFORCE_INSTANCE_URL", None) or "").strip()
        and (getattr(settings, "SALESFORCE_ACCESS_TOKEN", None) or "").strip()
    )
    if sf_row:
        sf_ms = sf_row.get("latency_ms")
        if sf_row.get("error"):
            sf_status = "degraded" if has_sf else "off"
            sf_detail = str(sf_row.get("error"))[:140]
        elif sf_row.get("ok") is False:
            sf_status = "degraded"
            sf_detail = "CRM health probe reported not OK"
        else:
            sf_status = "connected"
            sf_detail = f"REST API probe · {sf_ms} ms" if sf_ms is not None else "REST API probe OK"
    elif has_sf:
        sf_status = "degraded"
        sf_detail = "Credentials set but Salesforce not in CRM registry probe list"
    else:
        sf_status = "off"
        sf_detail = "Set SALESFORCE_INSTANCE_URL + SALESFORCE_ACCESS_TOKEN"

    # --- Twenty CRM (open-source CRM; live status via the CRM registry probe) ---
    tw_row = _crm_row(crm_map, "twenty")
    tw_status: ConnectorStatus
    tw_detail: str
    tw_ms: Optional[int] = None
    if tw_row:
        tw_ms = tw_row.get("latency_ms")
        if tw_row.get("error"):
            tw_status = "degraded"
            tw_detail = str(tw_row.get("error"))[:140]
        elif tw_row.get("ok") is False:
            tw_status = "degraded"
            tw_detail = "CRM health probe reported not OK"
        else:
            tw_status = "connected"
            tw_detail = (
                f"Twenty API probe · {tw_ms} ms" if tw_ms is not None else "Twenty API probe OK"
            )
    else:
        tw_status = "off"
        tw_detail = "Open-source CRM — connect a Twenty instance to go live"

    # --- QuickBooks ---
    qb_id = (settings.QUICKBOOKS_CLIENT_ID or "").strip()
    qb_sec = (settings.QUICKBOOKS_CLIENT_SECRET or "").strip()
    if qb_id and qb_sec:
        qb_status: ConnectorStatus = "degraded"
        qb_detail = "OAuth app configured; complete company (realm) authorization for live QBO API"
    elif qb_id or qb_sec:
        qb_status = "degraded"
        qb_detail = "Partial QUICKBOOKS_CLIENT_ID / QUICKBOOKS_CLIENT_SECRET"
    else:
        qb_status = "off"
        qb_detail = "Set QUICKBOOKS_CLIENT_ID and QUICKBOOKS_CLIENT_SECRET"

    # --- BambooHR ---
    has_bh_key = bool((settings.BAMBOOHR_API_KEY or "").strip())
    bh_ok, bh_detail, bh_ms = bh_t
    bh_status, bh_line = _merge_status(
        has_bh_key,
        bh_ok if has_bh_key else None,
        bh_detail,
        "Set BAMBOOHR_API_KEY (+ BAMBOOHR_SUBDOMAIN for directory)",
    )

    # --- Mailchimp ---
    has_mc = bool((settings.MAILCHIMP_API_KEY or "").strip())
    mc_ok, mc_detail, mc_ms = mc_t
    mc_status, mc_line = _merge_status(
        has_mc,
        mc_ok if has_mc else None,
        mc_detail,
        "Set MAILCHIMP_API_KEY",
    )

    # --- Slack (bot and/or slash bridge) ---
    signing = bool((settings.SLACK_SIGNING_SECRET or "").strip())
    bot_ok, bot_detail, bot_ms = slack_t
    has_slack = signing or bool((settings.SLACK_BOT_TOKEN or "").strip())
    if (settings.SLACK_BOT_TOKEN or "").strip():
        if bot_ok:
            slack_status: ConnectorStatus = "connected"
            slack_detail = bot_detail
            slack_ms = bot_ms
        else:
            slack_status = "degraded"
            slack_detail = bot_detail or "Bot token present but auth.test failed"
            slack_ms = bot_ms
    elif signing:
        slack_status = "connected"
        slack_detail = "Slash commands signing secret configured (POST /integrations/slack/commands)"
        slack_ms = None
    else:
        slack_status = "off"
        slack_detail = "Set SLACK_SIGNING_SECRET and/or SLACK_BOT_TOKEN"
        slack_ms = None

    # --- Google Ads ---
    gad_tok = bool((settings.GOOGLE_ADS_DEVELOPER_TOKEN or "").strip())
    gad_oauth = bool((settings.GOOGLE_OAUTH_CLIENT_ID or "").strip())
    if gad_tok and gad_oauth:
        ga_status: ConnectorStatus = "degraded"
        ga_detail = "Developer token + Google OAuth client present; link Ads customer + refresh token for API calls"
    elif gad_tok:
        ga_status = "degraded"
        ga_detail = "GOOGLE_ADS_DEVELOPER_TOKEN set; add GOOGLE_OAUTH_* for OAuth-based Ads API"
    elif gad_oauth:
        ga_status = "degraded"
        ga_detail = "Google OAuth configured; add GOOGLE_ADS_DEVELOPER_TOKEN for Ads API"
    else:
        ga_status = "off"
        ga_detail = "Set GOOGLE_ADS_DEVELOPER_TOKEN and Google OAuth (see analytics/oauth routes)"

    # --- DocuSign ---
    ds_id = bool((settings.DOCUSIGN_CLIENT_ID or "").strip())
    if ds_id:
        ds_status: ConnectorStatus = "degraded"
        ds_detail = "Integration key (DOCUSIGN_CLIENT_ID) set; complete JWT / consent for envelope API"
    else:
        ds_status = "off"
        ds_detail = "Set DOCUSIGN_CLIENT_ID (and secrets via env for JWT flow)"

    # --- Stripe ---
    has_stripe = bool((settings.STRIPE_API_KEY or "").strip())
    st_ok, st_detail, st_ms = stripe_t
    st_status, st_line = _merge_status(
        has_stripe,
        st_ok if has_stripe else None,
        st_detail,
        "Set STRIPE_API_KEY",
    )

    # --- Prospecting data sources (an Apollo-style B2B lead stack, open APIs) ---
    npi_ok, npi_info, npi_ms = npi_t
    if npi_ok:
        npi_status: ConnectorStatus = "connected"
        npi_detail = f"NPI Registry live · {npi_info} · every US provider & practice (CMS)"
    else:
        npi_status = "degraded"
        npi_detail = f"NPI Registry unreachable · {npi_info}"

    gleif_ok, gleif_info, gleif_ms = gleif_t
    if gleif_ok:
        gleif_status: ConnectorStatus = "connected"
        gleif_detail = f"GLEIF LEI API live · {gleif_info} · 2.7M+ verified legal entities"
    else:
        gleif_status = "degraded"
        gleif_detail = f"GLEIF LEI API unreachable · {gleif_info}"

    sec_ok, sec_info, sec_ms = sec_t
    if sec_ok:
        sec_status: ConnectorStatus = "connected"
        sec_detail = f"SEC EDGAR data API live · {sec_info} · US public-company filings"
    else:
        sec_status = "degraded"
        sec_detail = f"SEC EDGAR data API unreachable · {sec_info}"

    oc_token = (getattr(settings, "OPENCORPORATES_API_TOKEN", "") or "").strip()
    if oc_token:
        oc_status: ConnectorStatus = "degraded"
        oc_detail = "API token set — open company-registry API ready (200M+ companies)"
    else:
        oc_status = "off"
        oc_detail = (
            "Set OPENCORPORATES_API_TOKEN — open company registry (200M+ companies, 140+ jurisdictions)"
        )

    ch_key = (getattr(settings, "COMPANIES_HOUSE_API_KEY", "") or "").strip()
    if ch_key:
        ch_status: ConnectorStatus = "degraded"
        ch_detail = "API key set — UK official company register ready"
    else:
        ch_status = "off"
        ch_detail = "Set COMPANIES_HOUSE_API_KEY — free UK official company register API"

    connectors: List[Dict[str, Any]] = [
        {
            "id": "salesforce",
            "icon": "☁️",
            "name": "Salesforce",
            "category": "CRM · GrowthFlow · Real-time",
            "status": sf_status,
            "detail": sf_detail,
            "latency_ms": sf_ms,
        },
        {
            "id": "quickbooks",
            "icon": "💰",
            "name": "QuickBooks",
            "category": "Accounting · FinanceFlow · Real-time",
            "status": qb_status,
            "detail": qb_detail,
            "latency_ms": None,
        },
        {
            "id": "bamboohr",
            "icon": "👥",
            "name": "BambooHR",
            "category": "HRIS · TalentFlow · Hourly",
            "status": bh_status,
            "detail": bh_line,
            "latency_ms": bh_ms,
        },
        {
            "id": "mailchimp",
            "icon": "📧",
            "name": "Mailchimp",
            "category": "Marketing · MarketFlow · Real-time",
            "status": mc_status,
            "detail": mc_line,
            "latency_ms": mc_ms,
        },
        {
            "id": "slack",
            "icon": "💬",
            "name": "Slack",
            "category": "Communication · All Modules · Real-time",
            "status": slack_status,
            "detail": slack_detail,
            "latency_ms": slack_ms,
        },
        {
            "id": "google_ads",
            "icon": "📢",
            "name": "Google Ads",
            "category": "Advertising · MarketFlow · Hourly",
            "status": ga_status,
            "detail": ga_detail,
            "latency_ms": None,
        },
        {
            "id": "docusign",
            "icon": "✍️",
            "name": "DocuSign",
            "category": "E-Signature · GrowthFlow · Event-driven",
            "status": ds_status,
            "detail": ds_detail,
            "latency_ms": None,
        },
        {
            "id": "stripe",
            "icon": "💳",
            "name": "Stripe",
            "category": "Payments · FinanceFlow · Real-time",
            "status": st_status,
            "detail": st_line,
            "latency_ms": st_ms,
        },
        # --- Open-source alternatives (self-hostable; no vendor lock-in) ---
        {
            "id": "twenty",
            "icon": "🟣",
            "name": "Twenty CRM",
            "category": "CRM · Open-source · GrowthFlow",
            "status": tw_status,
            "detail": tw_detail,
            "latency_ms": tw_ms,
            "oss": True,
        },
        _oss_connector(
            "akaunting",
            "📒",
            "Akaunting",
            "Accounting · Open-source · FinanceFlow",
            "Open-source accounting — alternative to QuickBooks. Self-hostable; connect during onboarding.",
        ),
        _oss_connector(
            "orangehrm",
            "🧑‍💼",
            "OrangeHRM",
            "HRIS · Open-source · TalentFlow",
            "Open-source HR system — alternative to BambooHR. Self-hostable; connect during onboarding.",
        ),
        _oss_connector(
            "listmonk",
            "📨",
            "Listmonk",
            "Email marketing · Open-source · MarketFlow",
            "Open-source newsletters & campaigns — alternative to Mailchimp. Self-hostable.",
        ),
        _oss_connector(
            "mattermost",
            "🗨️",
            "Mattermost",
            "Messaging · Open-source · All modules",
            "Open-source team messaging — alternative to Slack. Self-hostable; same slash-command bridge.",
        ),
        _oss_connector(
            "matomo",
            "📊",
            "Matomo",
            "Analytics · Open-source · MarketFlow",
            "Open-source, privacy-first analytics — alternative to Google Ads / Analytics. Self-hostable.",
        ),
        _oss_connector(
            "documenso",
            "🖋️",
            "Documenso",
            "E-signature · Open-source · GrowthFlow",
            "Open-source e-signature — alternative to DocuSign. Self-hostable.",
        ),
        _oss_connector(
            "lago",
            "🧾",
            "Lago",
            "Billing · Open-source · FinanceFlow",
            "Open-source billing & metering — alternative to Stripe Billing. Self-hostable.",
        ),
        # --- Prospecting data sources (Apollo alternative — open APIs, no lock-in) ---
        {
            "id": "npi_registry",
            "icon": "🩺",
            "name": "NPPES NPI Registry",
            "category": "Prospect data · Open API · GrowthFlow",
            "status": npi_status,
            "detail": npi_detail,
            "latency_ms": npi_ms,
        },
        {
            "id": "gleif",
            "icon": "🌐",
            "name": "GLEIF LEI",
            "category": "Firmographics · Open API · GrowthFlow",
            "status": gleif_status,
            "detail": gleif_detail,
            "latency_ms": gleif_ms,
        },
        {
            "id": "sec_edgar",
            "icon": "📈",
            "name": "SEC EDGAR",
            "category": "Firmographics · Open API · GrowthFlow",
            "status": sec_status,
            "detail": sec_detail,
            "latency_ms": sec_ms,
        },
        {
            "id": "opencorporates",
            "icon": "🏛️",
            "name": "OpenCorporates",
            "category": "Company registry · Open data · GrowthFlow",
            "status": oc_status,
            "detail": oc_detail,
            "latency_ms": None,
        },
        {
            "id": "companies_house",
            "icon": "🇬🇧",
            "name": "Companies House (UK)",
            "category": "Company registry · Open API · GrowthFlow",
            "status": ch_status,
            "detail": ch_detail,
            "latency_ms": None,
        },
        _oss_connector(
            "searxng",
            "🔎",
            "SearXNG",
            "Prospect search · Open-source · GrowthFlow",
            "Open-source meta-search — programmatic web/SERP discovery for prospecting. "
            "Self-hostable; set SEARXNG_URL.",
        ),
        _oss_connector(
            "wappalyzer",
            "🧩",
            "Wappalyzer",
            "Prospect enrichment · Open-source · GrowthFlow",
            "Open-source tech-stack detection — enrich prospects by the software a company runs. "
            "Self-hostable.",
        ),
    ]

    counts: Dict[str, int] = {"connected": 0, "degraded": 0, "off": 0}
    for c in connectors:
        counts[c["status"]] = counts.get(c["status"], 0) + 1

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total": len(connectors),
            **counts,
        },
        "connectors": connectors,
        "notes": (
            "Status is derived from server environment and optional live probes; "
            "no secrets are returned. `degraded` often means credentials are partial or OAuth must be completed."
        ),
    }
