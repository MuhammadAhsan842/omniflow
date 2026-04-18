"""Finance module business logic."""

import logging
from datetime import datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)
from src.modules.finance.models import Invoice, Payment, FinancialReport, InvoiceStatus, PaymentStatus
from src.events.producer import publish_event, EventType


class FinanceService:
    """Finance management business logic."""

    @staticmethod
    async def create_invoice(
        tenant_id: str,
        invoice_number: str,
        client_name: str,
        client_email: str,
        amount: float,
        due_date: datetime,
        line_items: list,
        created_by: str,
        db: AsyncSession
    ) -> Invoice:
        """Create a new invoice."""
        invoice = Invoice(
            tenant_id=tenant_id,
            invoice_number=invoice_number,
            client_name=client_name,
            client_email=client_email,
            amount=amount,
            due_date=due_date,
            line_items=line_items,
            created_by=created_by,
            status="draft"
        )
        db.add(invoice)
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            user_id=created_by,
            data={"action": "invoice_created", "invoice_id": invoice.id, "amount": amount}
        )

        return invoice

    @staticmethod
    async def send_invoice(invoice_id: str, db: AsyncSession) -> Invoice:
        """Send invoice to client."""
        invoice = await db.get(Invoice, invoice_id)
        invoice.status = "sent"
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=invoice.tenant_id,
            data={"action": "invoice_sent", "invoice_id": invoice_id, "client": invoice.client_email}
        )

        return invoice

    @staticmethod
    async def list_invoices(tenant_id: str, db: AsyncSession) -> list[Invoice]:
        """List all invoices for tenant."""
        stmt = select(Invoice).where(Invoice.tenant_id == tenant_id).order_by(Invoice.created_at.desc())
        result = await db.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def create_payment(
        tenant_id: str,
        invoice_id: str,
        amount: float,
        payment_method: str,
        created_by: str,
        db: AsyncSession
    ) -> Payment:
        """Create a new payment."""
        payment = Payment(
            tenant_id=tenant_id,
            invoice_id=invoice_id,
            amount=amount,
            payment_method=payment_method,
            payment_date=datetime.utcnow(),
            created_by=created_by,
            status="pending"
        )
        db.add(payment)
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            user_id=created_by,
            data={"action": "payment_created", "payment_id": payment.id, "amount": amount}
        )

        return payment

    @staticmethod
    async def approve_payment(payment_id: str, approved_by: str, db: AsyncSession) -> Payment:
        """Approve a payment."""
        payment = await db.get(Payment, payment_id)
        payment.status = "processing"
        payment.approved_by = approved_by
        await db.flush()

        invoice = await db.get(Invoice, payment.invoice_id)
        invoice.status = "partially_paid" if payment.amount < invoice.amount else "paid"

        await publish_event(
            event_type=EventType.WORKFLOW_APPROVED,
            tenant_id=payment.tenant_id,
            user_id=approved_by,
            data={"action": "payment_approved", "payment_id": payment_id, "amount": payment.amount}
        )

        return payment

    @staticmethod
    async def get_financial_metrics(tenant_id: str, db: AsyncSession) -> dict:
        """Get finance metrics."""
        try:
            # Total invoices and revenue
            invoice_stmt = select(func.count(Invoice.id), func.sum(Invoice.amount)).where(
                Invoice.tenant_id == tenant_id
            )
            invoice_result = await db.execute(invoice_stmt)
            row0 = invoice_result.first()
            if row0 is None:
                invoice_count, total_revenue = 0, None
            else:
                invoice_count, total_revenue = row0[0], row0[1]

            # Paid invoices
            paid_stmt = select(func.sum(Invoice.amount)).where(
                (Invoice.tenant_id == tenant_id) & (Invoice.status.in_(["paid", "partially_paid"]))
            )
            paid_result = await db.execute(paid_stmt)
            paid_amount = paid_result.scalar() or 0

            # Overdue invoices
            overdue_stmt = select(func.count(Invoice.id)).where(
                (Invoice.tenant_id == tenant_id)
                & (Invoice.status == "overdue")
                & (Invoice.due_date < datetime.utcnow())
            )
            overdue_result = await db.execute(overdue_stmt)
            overdue_count = overdue_result.scalar() or 0

            tr = float(total_revenue or 0)
            pa = float(paid_amount)
            return {
                "total_invoices": int(invoice_count or 0),
                "total_revenue": tr,
                "paid_amount": pa,
                "outstanding_amount": float(tr - pa),
                "overdue_invoices": int(overdue_count),
                "collection_rate": (pa / (tr if tr else 1.0)) * 100,
            }
        except Exception as e:
            logger.warning("get_financial_metrics degraded (missing tables or DB error): %s", e)
            return {
                "total_invoices": 0,
                "total_revenue": 0.0,
                "paid_amount": 0.0,
                "outstanding_amount": 0.0,
                "overdue_invoices": 0,
                "collection_rate": 0.0,
            }
