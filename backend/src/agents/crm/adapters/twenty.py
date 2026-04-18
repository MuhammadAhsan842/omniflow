"""Twenty CRM Core REST — provider id `twenty`."""

from __future__ import annotations

import re
from typing import Any, Dict

from src.agents.crm.base import CRMProvider
from src.debug_agent_ndjson import agent_debug_log
from src.integrations.twenty_client import TwentyRestClient

# Optional fields safe to send on POST /rest/companies (camelCase per Twenty REST).
_COMPANY_OPTIONAL_FIELDS = frozenset(
    {
        "domainName",
        "employees",
        "linkedinLink",
        "addressCity",
        "addressCountry",
        "annualRecurringRevenue",
        "idealCustomerProfile",
    }
)

# Person-only keys that must never be POSTed to /rest/companies (Twenty rejects firstName on company).
_PERSON_ONLY_KEYS = frozenset(
    {
        "firstName",
        "lastName",
        "first_name",
        "last_name",
        "givenName",
        "familyName",
        "given_name",
        "family_name",
        "email",
        "mail",
        "work_email",
        "contact_email",
        "jobTitle",
        "job_title",
    }
)

_ORG_NAME_SUFFIX = re.compile(
    r"\b(inc\.?|llc|ltd\.?|corp\.?|corporation|company|plc|gmbh|group|holdings|ventures)\.?\s*$",
    re.IGNORECASE,
)


def _looks_like_organization_display_name(name: str) -> bool:
    s = (name or "").strip()
    if not s or len(s) > 120:
        return True
    return bool(_ORG_NAME_SUFFIX.search(s))


def _flatten_crm_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Merge nested person/contact blobs LLMs often emit under `person` / `contact` / `record`."""
    out: Dict[str, Any] = dict(payload)
    for key in ("person", "contact", "properties", "record", "fields"):
        inner = payload.get(key)
        if isinstance(inner, dict):
            for ik, iv in inner.items():
                if ik not in out or out.get(ik) in (None, "", []):
                    out[ik] = iv
    # Common LLM aliases → canonical keys used by _person_body
    for src, dst in (
        ("fullName", "name"),
        ("full_name", "name"),
        ("displayName", "name"),
        ("display_name", "name"),
        ("contact_name", "name"),
        ("lead_name", "name"),
    ):
        if src in out and dst not in out:
            out[dst] = out[src]
        elif src in out and out.get(dst) in (None, "", []):
            out[dst] = out[src]
    return out


def _split_full_name(s: str) -> tuple[str | None, str | None]:
    parts = str(s).strip().split(None, 1)
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    return parts[0], parts[1]


def _person_body(payload: Dict[str, Any]) -> Dict[str, Any]:
    body: Dict[str, Any] = {}
    fn = (
        payload.get("firstName")
        or payload.get("first_name")
        or payload.get("givenName")
        or payload.get("given_name")
    )
    ln = (
        payload.get("lastName")
        or payload.get("last_name")
        or payload.get("familyName")
        or payload.get("family_name")
    )
    raw_name = payload.get("name")
    company_signal = bool(
        payload.get("company_name")
        or payload.get("domainName")
        or payload.get("employees")
        or (isinstance(raw_name, str) and _looks_like_organization_display_name(str(raw_name)))
    )
    has_contact_anchor = bool(
        payload.get("email")
        or payload.get("mail")
        or payload.get("work_email")
        or payload.get("contact_email")
        or payload.get("jobTitle")
        or payload.get("job_title")
        or payload.get("companyId")
        or payload.get("company_id")
    )
    # Split "Jane Doe" into first/last for create_lead when it clearly isn't a legal entity name.
    allow_name_split = has_contact_anchor or (
        isinstance(raw_name, str)
        and raw_name.strip()
        and not company_signal
        and " " in raw_name.strip()
        and "@" not in raw_name
        and len(raw_name) < 120
    )
    if not fn and not ln and allow_name_split and isinstance(raw_name, str) and raw_name.strip() and not company_signal:
        if "@" not in raw_name:
            a, b = _split_full_name(raw_name)
            fn = fn or a
            ln = ln or b
    if fn:
        body["firstName"] = str(fn).strip()
    if ln:
        body["lastName"] = str(ln).strip()
    em = (
        payload.get("email")
        or payload.get("mail")
        or payload.get("work_email")
        or payload.get("contact_email")
    )
    if em:
        body["email"] = str(em).strip()
    jt = payload.get("jobTitle") or payload.get("job_title")
    if jt:
        body["jobTitle"] = str(jt).strip()
    cid = payload.get("companyId") or payload.get("company_id")
    if cid:
        body["companyId"] = str(cid).strip()
    return body


def _is_contact_intent(payload: Dict[str, Any]) -> bool:
    flat = _flatten_crm_payload(payload)
    b = _person_body(flat)
    return bool(b.get("firstName") or b.get("lastName") or b.get("email"))


def person_intent_for_create_lead(payload: Dict[str, Any]) -> bool:
    """
    True when create_lead should hit POST /rest/people (not companies).
    Exported for CRM gateway routing when the LLM picks provider `rest` but Twenty is attached.
    """
    return _is_contact_intent(payload)


def _person_body_for_create(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _person_body(_flatten_crm_payload(payload))


class TwentyCRM(CRMProvider):
    provider_id = "twenty"
    display_name = "Twenty CRM"

    def describe_for_planner(self) -> str:
        return (
            f"{self.display_name} (`{self.provider_id}`): operations [health, query, search_contacts, create_lead]. "
            "**Twenty REST:** `create_lead` with person fields (`firstName`/`lastName`/`email`/`jobTitle`, "
            "aliases `givenName`, `full_name`, nested `person`{{...}}`) → POST `/rest/people`. "
            "Company-only: `name` or `company_name` only (+ optional domainName, employees, …) → POST `/rest/companies`. "
            "`search_contacts` → GET `/rest/people` (never companies). Use `query` + `path` for companies/opportunities."
        )

    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        c = TwentyRestClient()
        if not c.configured():
            return {
                "ok": False,
                "provider": self.provider_id,
                "error": "TWENTY_SERVER_URL and TWENTY_API_KEY required",
            }
        op = (operation or "").strip().lower()
        if op == "health":
            hz = await c.healthz()
            return {"ok": hz.get("ok"), "provider": self.provider_id, "healthz": hz}
        if op == "create_lead":
            flat = _flatten_crm_payload(payload)
            contact = _is_contact_intent(payload)
            agent_debug_log(
                "H1",
                "twenty.TwentyCRM.call:create_lead",
                "branch_select",
                {
                    "contact_intent": contact,
                    "payload_keys": sorted(str(k) for k in flat.keys())[:24],
                },
            )
            if contact:
                body = _person_body_for_create(payload)
                if not (body.get("firstName") or body.get("lastName") or body.get("email")):
                    agent_debug_log(
                        "H1",
                        "twenty.TwentyCRM.call:create_lead",
                        "person_rejected_empty_body",
                        {"has_first": bool(body.get("firstName"))},
                    )
                    return {
                        "ok": False,
                        "provider": self.provider_id,
                        "error": "create_lead: person intent but missing firstName, lastName, and email after flatten",
                    }
                agent_debug_log(
                    "H1",
                    "twenty.TwentyCRM.call:create_lead",
                    "create_person",
                    {"body_keys": sorted(body.keys())},
                )
                return await c.create_person(body)
            name = str(flat.get("name") or flat.get("company_name") or "Lead").strip()
            extra = {
                k: v
                for k, v in flat.items()
                if k in _COMPANY_OPTIONAL_FIELDS
                and k not in _PERSON_ONLY_KEYS
                and v is not None
                and str(v).strip() != ""
            }
            agent_debug_log(
                "H1",
                "twenty.TwentyCRM.call:create_lead",
                "create_company",
                {"name_len": len(name), "extra_keys": sorted(extra.keys())},
            )
            return await c.create_company(str(name), extra=extra or None)
        if op == "search_contacts":
            path = (payload.get("path") or "").strip()
            method = (payload.get("method") or "GET").upper()
            pl = path.replace("\\", "/").lower()
            # Contact search is people-only; never forward GraphQL or company collection paths.
            if path and ("graphql" in pl or "/metadata/" in pl):
                agent_debug_log(
                    "H4",
                    "twenty.TwentyCRM.call:search_contacts",
                    "non_people_path_redirect_list_people",
                    {"path_prefix": pl[:80]},
                )
                return await c.list_people()
            if path and "/companies" in pl and "/people" not in pl:
                agent_debug_log(
                    "H4",
                    "twenty.TwentyCRM.call:search_contacts",
                    "redirect_companies_to_list_people",
                    {"path_prefix": pl[:80]},
                )
                return await c.list_people()
            if path and "/people" in pl:
                agent_debug_log(
                    "H4",
                    "twenty.TwentyCRM.call:search_contacts",
                    "custom_people_path",
                    {"path_prefix": pl[:80]},
                )
                return await c.request(method, path, json_body=payload.get("body"))
            agent_debug_log("H4", "twenty.TwentyCRM.call:search_contacts", "list_people_default", {})
            return await c.list_people()
        if op == "query":
            path = payload.get("path") or f"{c.rest_prefix}/companies"
            method = payload.get("method") or "GET"
            return await c.request(method, path, json_body=payload.get("body"))
        return {
            "ok": False,
            "provider": self.provider_id,
            "error": f"unsupported operation '{operation}'",
        }
