"""FinanceFlow Routes"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_permission
from src.auth.models import User
from src.db.session import get_db
from src.modules.finance.service import FinanceService

router = APIRouter()


class InvoiceRequest(BaseModel):
    """Create invoice request."""
    invoice_number: str
    client_name: str
    client_email: str
    amount: float
    due_date: datetime
    line_items: list
    description: str


class PaymentRequest(BaseModel):
    """Create payment request."""
    invoice_id: str
    amount: float
    payment_method: str


@router.get("/invoices")
async def list_invoices(
    current_user: User = Depends(require_permission("finance:invoices:view")),
    db: AsyncSession = Depends(get_db)
):
    """List all invoices."""
    invoices = await FinanceService.list_invoices(current_user.tenant_id, db)
    return [
        {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "amount": inv.amount,
            "client_name": inv.client_name,
            "client_email": inv.client_email,
            "status": inv.status,
            "due_date": inv.due_date.isoformat() if inv.due_date else None,
            "issue_date": inv.issue_date.isoformat() if inv.issue_date else None,
            "description": (inv.description or "")[:500] or None,
            "created_at": inv.created_at.isoformat() if inv.created_at else None,
        }
        for inv in invoices
    ]


@router.post("/invoices")
async def create_invoice(
    request: InvoiceRequest,
    current_user: User = Depends(require_permission("finance:invoices:create")),
    db: AsyncSession = Depends(get_db)
):
    """Create a new invoice."""
    invoice = await FinanceService.create_invoice(
        tenant_id=current_user.tenant_id,
        invoice_number=request.invoice_number,
        client_name=request.client_name,
        client_email=request.client_email,
        amount=request.amount,
        due_date=request.due_date,
        line_items=request.line_items,
        created_by=str(current_user.id),
        db=db
    )
    await db.commit()
    return {"id": invoice.id, "invoice_number": invoice.invoice_number}


@router.post("/invoices/{invoice_id}/pay")
async def pay_invoice(
    invoice_id: str,
    current_user: User = Depends(require_permission("finance:invoices:pay")),
    db: AsyncSession = Depends(get_db)
):
    """Send invoice for payment."""
    invoice = await FinanceService.send_invoice(invoice_id, db)
    await db.commit()
    return {"id": invoice.id, "status": invoice.status}


@router.get("/payments")
async def list_payments(
    current_user: User = Depends(require_permission("finance:payments:view")),
    db: AsyncSession = Depends(get_db)
):
    """List all payments."""
    return {"payments": []}


@router.post("/payments")
async def create_payment(
    request: PaymentRequest,
    current_user: User = Depends(require_permission("finance:payments:create")),
    db: AsyncSession = Depends(get_db)
):
    """Create a new payment."""
    payment = await FinanceService.create_payment(
        tenant_id=current_user.tenant_id,
        invoice_id=request.invoice_id,
        amount=request.amount,
        payment_method=request.payment_method,
        created_by=str(current_user.id),
        db=db
    )
    await db.commit()
    return {"id": payment.id, "status": payment.status}


@router.post("/payments/{payment_id}/approve")
async def approve_payment(
    payment_id: str,
    current_user: User = Depends(require_permission("finance:payments:approve")),
    db: AsyncSession = Depends(get_db)
):
    """Approve a payment."""
    payment = await FinanceService.approve_payment(
        payment_id=payment_id,
        approved_by=str(current_user.id),
        db=db
    )
    await db.commit()
    return {"id": payment.id, "status": payment.status}


@router.get("/metrics")
async def get_finance_metrics(
    current_user: User = Depends(require_permission("dashboard:kpis:view")),
    db: AsyncSession = Depends(get_db)
):
    """Get finance metrics."""
    metrics = await FinanceService.get_financial_metrics(current_user.tenant_id, db)
    return metrics
