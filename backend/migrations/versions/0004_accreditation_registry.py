"""Store the accredited colleges registry used by the catalog."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "accreditation_organizations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("short_title", sa.String(300), nullable=True),
        sa.Column("region", sa.String(160), nullable=False, server_default=""),
        sa.Column("address", sa.String(500), nullable=False, server_default=""),
        sa.Column("website", sa.String(500), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(120), nullable=True),
        sa.Column("ogrn", sa.String(20), nullable=True),
        sa.Column("inn", sa.String(20), nullable=True),
        sa.Column("kpp", sa.String(20), nullable=True),
        sa.Column("is_branch", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("head_org_id", sa.String(64), nullable=True),
        sa.Column("programs", sa.JSON(), nullable=False),
        sa.Column("certificate_id", sa.String(64), nullable=True),
        sa.Column("certificate_date", sa.Date(), nullable=True),
        sa.Column("actual", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_accreditation_organizations_actual", "accreditation_organizations", ["actual"])
    op.create_table(
        "accreditation_sync",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("release", sa.String(8), nullable=True),
        sa.Column("records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempted_at", sa.DateTime(), nullable=True),
        sa.Column("succeeded_at", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_table("accreditation_sync")
    op.drop_index("ix_accreditation_organizations_actual", table_name="accreditation_organizations")
    op.drop_table("accreditation_organizations")
