"""PureLens tables: suppliers, samples (cases), complaints, verdicts."""

from alembic import op
import sqlalchemy as sa


revision = "003_purelens"
down_revision = "002_phase2_modules"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "purelens_suppliers",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("region", sa.String(), nullable=True),
        sa.Column("licence_status", sa.String(), nullable=True),
        sa.Column("prior_violations", sa.Integer(), nullable=True),
        sa.Column("doc_completeness", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_purelens_suppliers_tenant", "purelens_suppliers", ["tenant_id"])
    op.create_index("idx_purelens_suppliers_name", "purelens_suppliers", ["name"])

    op.create_table(
        "purelens_samples",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("sample_code", sa.String(), nullable=False),
        sa.Column("supplier_id", sa.String(), nullable=True),
        sa.Column("region", sa.String(), nullable=True),
        sa.Column("gps", sa.String(), nullable=True),
        sa.Column("collected_at", sa.String(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(), nullable=True),
        sa.Column("preliminary_tier", sa.String(), nullable=True),
        sa.Column("seed_signals", sa.String(), nullable=True),
        sa.Column("demo_key", sa.String(), nullable=True),
        sa.Column("photo_data_url", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["supplier_id"], ["purelens_suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_purelens_samples_tenant", "purelens_samples", ["tenant_id"])
    op.create_index("idx_purelens_samples_code", "purelens_samples", ["sample_code"])
    op.create_index("idx_purelens_samples_demo", "purelens_samples", ["demo_key"])

    op.create_table(
        "purelens_complaints",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("supplier_id", sa.String(), nullable=True),
        sa.Column("region", sa.String(), nullable=True),
        sa.Column("channel", sa.String(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("reported_at", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["supplier_id"], ["purelens_suppliers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_purelens_complaints_tenant", "purelens_complaints", ["tenant_id"])

    op.create_table(
        "purelens_verdicts",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("tenant_id", sa.String(), nullable=False),
        sa.Column("sample_id", sa.String(), nullable=False),
        sa.Column("tier", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=True),
        sa.Column("interrupt_id", sa.String(), nullable=True),
        sa.Column("dossier_summary", sa.Text(), nullable=True),
        sa.Column("source", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["sample_id"], ["purelens_samples.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_purelens_verdicts_tenant", "purelens_verdicts", ["tenant_id"])
    op.create_index("idx_purelens_verdicts_sample", "purelens_verdicts", ["sample_id"])


def downgrade() -> None:
    op.drop_table("purelens_verdicts")
    op.drop_table("purelens_complaints")
    op.drop_table("purelens_samples")
    op.drop_table("purelens_suppliers")
