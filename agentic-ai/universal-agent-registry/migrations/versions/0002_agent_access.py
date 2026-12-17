"""Agent access evidence and reports.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("agents", sa.Column("access_links", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("agents", sa.Column("access_hash", sa.String(length=64), nullable=False, server_default=""))
    op.create_table("access_reports",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("fingerprint", sa.String(64), sa.ForeignKey("agents.fingerprint"), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_access_reports_fingerprint", "access_reports", ["fingerprint"])

def downgrade():
    op.drop_index("ix_access_reports_fingerprint", table_name="access_reports")
    op.drop_table("access_reports")
    with op.batch_alter_table("agents") as batch:
        batch.drop_column("access_hash")
        batch.drop_column("access_links")
