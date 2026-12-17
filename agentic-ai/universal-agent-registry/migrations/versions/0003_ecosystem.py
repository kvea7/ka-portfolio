"""Add immutable ecosystem inventory snapshots."""
import sqlalchemy as sa
from alembic import op
revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("ecosystem_snapshots",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("scope", sa.String(240), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_ecosystem_snapshots_scope","ecosystem_snapshots",["scope"])

def downgrade():
    op.drop_index("ix_ecosystem_snapshots_scope", table_name="ecosystem_snapshots")
    op.drop_table("ecosystem_snapshots")
