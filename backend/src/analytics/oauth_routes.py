"""Google / Microsoft OAuth for Sheets & Excel Online push (token vault + start URLs)."""

from __future__ import annotations

import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.config import settings
from src.db.session import get_db
from src.workflow.omni_models import OmniOAuthToken

router = APIRouter(prefix="/oauth", tags=["AnalyticsOAuth"])


def _state_token(user: User, provider: str) -> str:
    return jwt.encode(
        {
            "uid": str(user.id),
            "tid": str(user.tenant_id),
            "p": provider,
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        },
        settings.JWT_SECRET_KEY,
        algorithm="HS256",
    )


def _decode_state(state: str) -> Dict[str, Any]:
    try:
        return jwt.decode(state, settings.JWT_SECRET_KEY, algorithms=["HS256"])
    except Exception as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"invalid state: {e}") from e


@router.get("/google/start-url")
async def google_oauth_start_url(
    current_user: User = Depends(require_user("workflow:trigger:create")),
) -> Dict[str, str]:
    cid = (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", None) or "").strip()
    if not cid:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GOOGLE_OAUTH_CLIENT_ID not configured",
        )
    redir = (getattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", None) or "").strip()
    if not redir:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GOOGLE_OAUTH_REDIRECT_URI not configured",
        )
    st = _state_token(current_user, "google_sheets")
    q = urllib.parse.urlencode(
        {
            "client_id": cid,
            "redirect_uri": redir,
            "response_type": "code",
            "access_type": "offline",
            "prompt": "consent",
            "scope": "https://www.googleapis.com/auth/spreadsheets https://www.googleapis.com/auth/drive.file",
            "state": st,
        }
    )
    return {"authorize_url": f"https://accounts.google.com/o/oauth2/v2/auth?{q}"}


@router.get("/google/callback")
async def google_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    payload = _decode_state(state)
    cid = (getattr(settings, "GOOGLE_OAUTH_CLIENT_ID", None) or "").strip()
    sec = (getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", None) or "").strip()
    redir = (getattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", None) or "").strip()
    if not cid or not sec or not redir:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Google OAuth not configured")
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": cid,
                "client_secret": sec,
                "redirect_uri": redir,
                "grant_type": "authorization_code",
            },
        )
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=r.text[:500])
    tok = r.json()
    exp = tok.get("expires_in")
    expires_at = None
    if isinstance(exp, int):
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=exp)
    uid = str(payload["uid"])
    tid = str(payload["tid"])
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == tid,
        OmniOAuthToken.user_id == uid,
        OmniOAuthToken.provider == "google_sheets",
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        row = existing
    else:
        row = OmniOAuthToken(
            id=str(uuid.uuid4()),
            tenant_id=tid,
            user_id=uid,
            provider="google_sheets",
            access_token="",
            refresh_token=None,
            expires_at=None,
            meta_json={},
        )
        db.add(row)
    row.access_token = tok.get("access_token", "")
    row.refresh_token = tok.get("refresh_token") or row.refresh_token
    row.expires_at = expires_at
    row.meta_json = {"token_type": tok.get("token_type"), "scope": tok.get("scope")}
    await db.commit()
    fe = (getattr(settings, "OAUTH_SUCCESS_REDIRECT_FRONTEND", None) or "http://localhost:3000/settings").strip()
    return RedirectResponse(url=f"{fe}?oauth=google_sheets_ok", status_code=302)


@router.get("/microsoft/start-url")
async def microsoft_oauth_start_url(
    current_user: User = Depends(require_user("workflow:trigger:create")),
) -> Dict[str, str]:
    cid = (getattr(settings, "MICROSOFT_OAUTH_CLIENT_ID", None) or "").strip()
    if not cid:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MICROSOFT_OAUTH_CLIENT_ID not configured",
        )
    redir = (getattr(settings, "MICROSOFT_OAUTH_REDIRECT_URI", None) or "").strip()
    if not redir:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MICROSOFT_OAUTH_REDIRECT_URI not configured",
        )
    st = _state_token(current_user, "microsoft_excel")
    q = urllib.parse.urlencode(
        {
            "client_id": cid,
            "response_type": "code",
            "redirect_uri": redir,
            "response_mode": "query",
            "scope": "offline_access Files.ReadWrite openid profile",
            "state": st,
        }
    )
    return {
        "authorize_url": f"https://login.microsoftonline.com/common/oauth2/v2.0/authorize?{q}"
    }


@router.get("/microsoft/callback")
async def microsoft_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    payload = _decode_state(state)
    cid = (getattr(settings, "MICROSOFT_OAUTH_CLIENT_ID", None) or "").strip()
    sec = (getattr(settings, "MICROSOFT_OAUTH_CLIENT_SECRET", None) or "").strip()
    redir = (getattr(settings, "MICROSOFT_OAUTH_REDIRECT_URI", None) or "").strip()
    if not cid or not sec or not redir:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Microsoft OAuth not configured")
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            "https://login.microsoftonline.com/common/oauth2/v2.0/token",
            data={
                "client_id": cid,
                "client_secret": sec,
                "code": code,
                "redirect_uri": redir,
                "grant_type": "authorization_code",
            },
        )
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=r.text[:500])
    tok = r.json()
    exp = tok.get("expires_in")
    expires_at = None
    if isinstance(exp, int):
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=exp)
    uid = str(payload["uid"])
    tid = str(payload["tid"])
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == tid,
        OmniOAuthToken.user_id == uid,
        OmniOAuthToken.provider == "microsoft_excel",
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        row = existing
    else:
        row = OmniOAuthToken(
            id=str(uuid.uuid4()),
            tenant_id=tid,
            user_id=uid,
            provider="microsoft_excel",
            access_token="",
            refresh_token=None,
            expires_at=None,
            meta_json={},
        )
        db.add(row)
    row.access_token = tok.get("access_token", "")
    row.refresh_token = tok.get("refresh_token") or row.refresh_token
    row.expires_at = expires_at
    row.meta_json = {"token_type": tok.get("token_type"), "scope": tok.get("scope")}
    await db.commit()
    fe = (getattr(settings, "OAUTH_SUCCESS_REDIRECT_FRONTEND", None) or "http://localhost:3000/settings").strip()
    return RedirectResponse(url=f"{fe}?oauth=microsoft_excel_ok", status_code=302)


@router.get("/status")
async def oauth_link_status(
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == str(current_user.tenant_id),
        OmniOAuthToken.user_id == str(current_user.id),
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "linked": [
            {
                "provider": r.provider,
                "expires_at": r.expires_at.isoformat() if r.expires_at else None,
                "has_refresh": bool(r.refresh_token),
            }
            for r in rows
        ]
    }


class GoogleSheetAppendBody(BaseModel):
    spreadsheet_id: str = Field(..., min_length=8, max_length=128)
    range_a1: str = Field("Sheet1!A1", max_length=64)
    values: list[list[Any]] = Field(..., description="Rows of cells to append")


@router.post("/google/append-sheet")
async def google_append_sheet(
    body: GoogleSheetAppendBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Append rows to a spreadsheet using stored OAuth token (push)."""
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == str(current_user.tenant_id),
        OmniOAuthToken.user_id == str(current_user.id),
        OmniOAuthToken.provider == "google_sheets",
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if not row or not row.access_token:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Link Google Sheets first (oauth/start-url)")
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{urllib.parse.quote(body.spreadsheet_id)}"
        f"/values/{urllib.parse.quote(body.range_a1)}:append?valueInputOption=USER_ENTERED"
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            url,
            headers={"Authorization": f"Bearer {row.access_token}"},
            json={"values": body.values},
        )
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=r.text[:800])
    return {"ok": True, "updated": r.json()}


class MicrosoftExcelTableAppendBody(BaseModel):
    drive_item_id: str = Field(..., min_length=4, max_length=256)
    table_name: str = Field("Table1", min_length=1, max_length=128)
    values: list[list[Any]] = Field(..., description="Rows to append to the Excel table")


@router.post("/microsoft/table-rows-add")
async def microsoft_excel_table_rows_add(
    body: MicrosoftExcelTableAppendBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Append rows to a named table via Microsoft Graph (stored microsoft_excel OAuth token)."""
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == str(current_user.tenant_id),
        OmniOAuthToken.user_id == str(current_user.id),
        OmniOAuthToken.provider == "microsoft_excel",
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if not row or not row.access_token:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Link Microsoft Excel first (/api/v1/analytics/oauth/microsoft/start-url)",
        )
    safe_name = body.table_name.replace("'", "''")
    path = (
        f"https://graph.microsoft.com/v1.0/me/drive/items/{body.drive_item_id}"
        f"/workbook/tables('{safe_name}')/rows/add"
    )
    async with httpx.AsyncClient(timeout=45.0) as client:
        r = await client.post(
            path,
            headers={"Authorization": f"Bearer {row.access_token}"},
            json={"values": body.values},
        )
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=r.text[:1200])
    return {"ok": True, "graph": r.json()}


class MicrosoftExcelRangePatchBody(BaseModel):
    drive_item_id: str = Field(..., min_length=4, max_length=256)
    worksheet_name: str = Field("Sheet1", min_length=1, max_length=128)
    address: str = Field("A1", min_length=1, max_length=32, description="Top-left A1 range")
    values: list[list[Any]] = Field(..., description="2D values to write at address")


@router.patch("/microsoft/range-values")
async def microsoft_excel_range_patch(
    body: MicrosoftExcelRangePatchBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """PATCH a worksheet range (append-style layouts: pick next empty row client-side)."""
    stmt = select(OmniOAuthToken).where(
        OmniOAuthToken.tenant_id == str(current_user.tenant_id),
        OmniOAuthToken.user_id == str(current_user.id),
        OmniOAuthToken.provider == "microsoft_excel",
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if not row or not row.access_token:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Link Microsoft Excel first (/api/v1/analytics/oauth/microsoft/start-url)",
        )
    ws = body.worksheet_name.replace("'", "''")
    addr = body.address.replace("'", "''")
    path = (
        f"https://graph.microsoft.com/v1.0/me/drive/items/{body.drive_item_id}"
        f"/workbook/worksheets('{ws}')/range(address='{addr}')"
    )
    async with httpx.AsyncClient(timeout=45.0) as client:
        r = await client.patch(
            path,
            headers={"Authorization": f"Bearer {row.access_token}"},
            json={"values": body.values},
        )
    if r.status_code >= 400:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=r.text[:1200])
    return {"ok": True, "graph": r.json()}
