"""initial schema."""

from alembic import op
import sqlalchemy as sa

revision = '0001'
down_revision = None


def upgrade():
    op.create_table('directory_entries',
    sa.Column('id', sa.String(length=160), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('directory_sync',
    sa.Column('id', sa.String(length=40), nullable=False),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('attempted_at', sa.DateTime(), nullable=True),
    sa.Column('succeeded_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('metro_source_checks',
    sa.Column('source_id', sa.String(length=96), nullable=False),
    sa.Column('state', sa.String(length=24), nullable=False),
    sa.Column('attempted_at', sa.DateTime(), nullable=True),
    sa.Column('observed_at', sa.DateTime(), nullable=True),
    sa.Column('next_check_at', sa.DateTime(), nullable=True),
    sa.Column('fingerprint', sa.String(length=64), nullable=True),
    sa.Column('pages', sa.JSON(), nullable=False),
    sa.Column('changes', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('source_id')
    )
    op.create_index(op.f('ix_metro_source_checks_next_check_at'), 'metro_source_checks', ['next_check_at'], unique=False)
    op.create_table('metro_source_issues',
    sa.Column('source_id', sa.String(length=96), nullable=False),
    sa.Column('details', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('source_id')
    )
    op.create_table('programs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=100), nullable=False),
    sa.Column('type', sa.String(length=32), nullable=False),
    sa.Column('title', sa.String(length=220), nullable=False),
    sa.Column('institution', sa.String(length=200), nullable=False),
    sa.Column('industry', sa.String(length=120), nullable=False),
    sa.Column('city', sa.String(length=120), nullable=False),
    sa.Column('format', sa.String(length=64), nullable=False),
    sa.Column('allowed_roles', sa.JSON(), nullable=False),
    sa.Column('allowed_fgos', sa.JSON(), nullable=False),
    sa.Column('min_grade', sa.Integer(), nullable=True),
    sa.Column('max_grade', sa.Integer(), nullable=True),
    sa.Column('min_gpa', sa.Float(), nullable=True),
    sa.Column('min_exam_score', sa.Integer(), nullable=True),
    sa.Column('annual_cost_rub', sa.Integer(), nullable=False),
    sa.Column('living_cost_10m_rub', sa.Integer(), nullable=False),
    sa.Column('budget_places', sa.Integer(), nullable=False),
    sa.Column('deadline_date', sa.Date(), nullable=False),
    sa.Column('benefit_note', sa.Text(), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('source_url', sa.String(length=500), nullable=False),
    sa.Column('last_checked_at', sa.DateTime(), nullable=True),
    sa.Column('rules_hash', sa.String(length=64), nullable=False),
    sa.Column('is_synthetic', sa.Boolean(), nullable=True),
    sa.Column('is_partner', sa.Boolean(), nullable=True),
    sa.Column('is_tbank_eco', sa.Boolean(), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_programs_id'), 'programs', ['id'], unique=False)
    op.create_index(op.f('ix_programs_slug'), 'programs', ['slug'], unique=True)
    op.create_table('topics',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=80), nullable=False),
    sa.Column('title', sa.String(length=160), nullable=False),
    sa.Column('category', sa.String(length=80), nullable=False),
    sa.Column('base_hours', sa.Integer(), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_topics_id'), 'topics', ['id'], unique=False)
    op.create_index(op.f('ix_topics_slug'), 'topics', ['slug'], unique=True)
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('display_name', sa.String(length=120), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_index(op.f('ix_users_id'), 'users', ['id'], unique=False)
    op.create_table('action_templates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('topic_id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=220), nullable=False),
    sa.Column('action_type', sa.String(length=32), nullable=False),
    sa.Column('hours', sa.Integer(), nullable=False),
    sa.Column('deliverable', sa.Text(), nullable=False),
    sa.Column('url', sa.String(length=500), nullable=False),
    sa.Column('is_tbank_eco', sa.Boolean(), nullable=True),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_action_templates_id'), 'action_templates', ['id'], unique=False)
    op.create_index(op.f('ix_action_templates_topic_id'), 'action_templates', ['topic_id'], unique=False)
    op.create_table('profiles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('parent_user_id', sa.Integer(), nullable=True),
    sa.Column('label', sa.String(length=120), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('grade', sa.Integer(), nullable=True),
    sa.Column('fgos_code', sa.String(length=32), nullable=True),
    sa.Column('fgos_name', sa.String(length=200), nullable=True),
    sa.Column('industry', sa.String(length=120), nullable=False),
    sa.Column('target_profession', sa.String(length=120), nullable=True),
    sa.Column('goal_mode', sa.String(length=32), nullable=False),
    sa.Column('city', sa.String(length=120), nullable=False),
    sa.Column('format_pref', sa.String(length=64), nullable=False),
    sa.Column('gpa', sa.Float(), nullable=True),
    sa.Column('budget_rub', sa.Integer(), nullable=False),
    sa.Column('hours_per_week', sa.Integer(), nullable=False),
    sa.Column('target_year', sa.Integer(), nullable=False),
    sa.Column('interests', sa.JSON(), nullable=False),
    sa.Column('skills', sa.JSON(), nullable=False),
    sa.Column('quiz_answers', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['parent_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_profiles_id'), 'profiles', ['id'], unique=False)
    op.create_index(op.f('ix_profiles_parent_user_id'), 'profiles', ['parent_user_id'], unique=False)
    op.create_index(op.f('ix_profiles_user_id'), 'profiles', ['user_id'], unique=False)
    op.create_table('program_requirements',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('program_id', sa.Integer(), nullable=False),
    sa.Column('topic_id', sa.Integer(), nullable=False),
    sa.Column('is_mandatory', sa.Boolean(), nullable=True),
    sa.Column('required_hours', sa.Integer(), nullable=False),
    sa.Column('note', sa.String(length=255), nullable=False),
    sa.ForeignKeyConstraint(['program_id'], ['programs.id'], ),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_program_requirements_id'), 'program_requirements', ['id'], unique=False)
    op.create_index(op.f('ix_program_requirements_program_id'), 'program_requirements', ['program_id'], unique=False)
    op.create_index(op.f('ix_program_requirements_topic_id'), 'program_requirements', ['topic_id'], unique=False)
    op.create_table('program_source_checks',
    sa.Column('program_id', sa.Integer(), nullable=False),
    sa.Column('attempted_at', sa.DateTime(), nullable=False),
    sa.Column('content_hash', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('changed_at', sa.DateTime(), nullable=True),
    sa.Column('rules_verified_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['program_id'], ['programs.id'], ),
    sa.PrimaryKeyConstraint('program_id')
    )
    op.create_table('rule_snapshots',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('program_id', sa.Integer(), nullable=False),
    sa.Column('checked_at', sa.DateTime(), nullable=True),
    sa.Column('rules_hash', sa.String(length=64), nullable=False),
    sa.Column('extracted_json', sa.JSON(), nullable=False),
    sa.Column('diff_summary', sa.Text(), nullable=False),
    sa.Column('parser_mode', sa.String(length=32), nullable=False),
    sa.ForeignKeyConstraint(['program_id'], ['programs.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_rule_snapshots_id'), 'rule_snapshots', ['id'], unique=False)
    op.create_index(op.f('ix_rule_snapshots_program_id'), 'rule_snapshots', ['program_id'], unique=False)
    op.create_table('achievements',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('profile_id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('kind', sa.String(length=32), nullable=False),
    sa.Column('proof_url_or_code', sa.String(length=500), nullable=False),
    sa.Column('verification_status', sa.String(length=32), nullable=False),
    sa.Column('verification_details', sa.Text(), nullable=False),
    sa.Column('covered_topic_slugs', sa.JSON(), nullable=False),
    sa.Column('bonus_points', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['profile_id'], ['profiles.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_achievements_id'), 'achievements', ['id'], unique=False)
    op.create_index(op.f('ix_achievements_profile_id'), 'achievements', ['profile_id'], unique=False)
    op.create_table('profile_shares',
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('profile_id', sa.Integer(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['profile_id'], ['profiles.id'], ),
    sa.PrimaryKeyConstraint('code_hash')
    )
    op.create_table('user_plans',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('profile_id', sa.Integer(), nullable=False),
    sa.Column('selected_program_ids', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('total_hours', sa.Integer(), nullable=False),
    sa.Column('remaining_hours', sa.Integer(), nullable=False),
    sa.Column('saved_hours', sa.Integer(), nullable=False),
    sa.Column('saved_percent', sa.Integer(), nullable=False),
    sa.Column('weeks_needed', sa.Integer(), nullable=False),
    sa.Column('weeks_available', sa.Integer(), nullable=False),
    sa.Column('alert_title', sa.String(length=220), nullable=True),
    sa.Column('alert_message', sa.Text(), nullable=True),
    sa.Column('overload_options', sa.JSON(), nullable=False),
    sa.Column('shared_topics', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['profile_id'], ['profiles.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_user_plans_id'), 'user_plans', ['id'], unique=False)
    op.create_index(op.f('ix_user_plans_profile_id'), 'user_plans', ['profile_id'], unique=False)
    op.create_table('plan_steps',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('plan_id', sa.Integer(), nullable=False),
    sa.Column('order_index', sa.Integer(), nullable=False),
    sa.Column('topic_id', sa.Integer(), nullable=False),
    sa.Column('topic_slug', sa.String(length=80), nullable=False),
    sa.Column('topic_title', sa.String(length=160), nullable=False),
    sa.Column('action_title', sa.String(length=220), nullable=False),
    sa.Column('action_type', sa.String(length=32), nullable=False),
    sa.Column('deliverable', sa.Text(), nullable=False),
    sa.Column('action_url', sa.String(length=500), nullable=False),
    sa.Column('is_tbank_eco', sa.Boolean(), nullable=True),
    sa.Column('program_ids', sa.JSON(), nullable=False),
    sa.Column('program_titles', sa.JSON(), nullable=False),
    sa.Column('hours', sa.Integer(), nullable=False),
    sa.Column('week_number', sa.Integer(), nullable=False),
    sa.Column('due_date', sa.Date(), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('is_mandatory', sa.Boolean(), nullable=True),
    sa.Column('is_shared', sa.Boolean(), nullable=True),
    sa.Column('added_by_rule_change', sa.Boolean(), nullable=True),
    sa.Column('covered_by_achievement', sa.String(length=200), nullable=True),
    sa.ForeignKeyConstraint(['plan_id'], ['user_plans.id'], ),
    sa.ForeignKeyConstraint(['topic_id'], ['topics.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_plan_steps_id'), 'plan_steps', ['id'], unique=False)
    op.create_index(op.f('ix_plan_steps_plan_id'), 'plan_steps', ['plan_id'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_plan_steps_plan_id'), table_name='plan_steps')
    op.drop_index(op.f('ix_plan_steps_id'), table_name='plan_steps')
    op.drop_table('plan_steps')
    op.drop_index(op.f('ix_user_plans_profile_id'), table_name='user_plans')
    op.drop_index(op.f('ix_user_plans_id'), table_name='user_plans')
    op.drop_table('user_plans')
    op.drop_table('profile_shares')
    op.drop_index(op.f('ix_achievements_profile_id'), table_name='achievements')
    op.drop_index(op.f('ix_achievements_id'), table_name='achievements')
    op.drop_table('achievements')
    op.drop_index(op.f('ix_rule_snapshots_program_id'), table_name='rule_snapshots')
    op.drop_index(op.f('ix_rule_snapshots_id'), table_name='rule_snapshots')
    op.drop_table('rule_snapshots')
    op.drop_table('program_source_checks')
    op.drop_index(op.f('ix_program_requirements_topic_id'), table_name='program_requirements')
    op.drop_index(op.f('ix_program_requirements_program_id'), table_name='program_requirements')
    op.drop_index(op.f('ix_program_requirements_id'), table_name='program_requirements')
    op.drop_table('program_requirements')
    op.drop_index(op.f('ix_profiles_user_id'), table_name='profiles')
    op.drop_index(op.f('ix_profiles_parent_user_id'), table_name='profiles')
    op.drop_index(op.f('ix_profiles_id'), table_name='profiles')
    op.drop_table('profiles')
    op.drop_index(op.f('ix_action_templates_topic_id'), table_name='action_templates')
    op.drop_index(op.f('ix_action_templates_id'), table_name='action_templates')
    op.drop_table('action_templates')
    op.drop_index(op.f('ix_users_id'), table_name='users')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_topics_slug'), table_name='topics')
    op.drop_index(op.f('ix_topics_id'), table_name='topics')
    op.drop_table('topics')
    op.drop_index(op.f('ix_programs_slug'), table_name='programs')
    op.drop_index(op.f('ix_programs_id'), table_name='programs')
    op.drop_table('programs')
    op.drop_table('metro_source_issues')
    op.drop_index(op.f('ix_metro_source_checks_next_check_at'), table_name='metro_source_checks')
    op.drop_table('metro_source_checks')
    op.drop_table('directory_sync')
    op.drop_table('directory_entries')
