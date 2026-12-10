"""Index the programs selected in each existing plan."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"

plans = sa.table("user_plans", sa.column("id", sa.Integer), sa.column("selected_program_ids", sa.JSON))
programs = sa.table("programs", sa.column("id", sa.Integer))
links = sa.table("plan_programs", sa.column("plan_id", sa.Integer), sa.column("program_id", sa.Integer))


def upgrade():
    op.create_table(
        "plan_programs",
        sa.Column("plan_id", sa.Integer, sa.ForeignKey("user_plans.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("program_id", sa.Integer, sa.ForeignKey("programs.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_plan_programs_program_id", "plan_programs", ["program_id"])
    connection = op.get_bind()
    valid_ids = set(connection.scalars(sa.select(programs.c.id)))
    last_id = 0
    while batch := connection.execute(
        sa.select(plans).where(plans.c.id > last_id).order_by(plans.c.id).limit(500),
    ).all():
        pairs = [
            {"plan_id": plan.id, "program_id": program_id}
            for plan in batch for program_id in dict.fromkeys(plan.selected_program_ids or [])
            if program_id in valid_ids
        ]
        if pairs:
            connection.execute(links.insert(), pairs)
        last_id = batch[-1].id


def downgrade():
    op.drop_table("plan_programs")
