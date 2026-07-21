"""audit_logs schema

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-21

"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE audit_logs (
            id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            table_name  VARCHAR(100) NOT NULL,
            record_id   UUID         NOT NULL,
            action      VARCHAR(10)  NOT NULL,
            old_values  JSONB,
            new_values  JSONB,
            changed_by  UUID         REFERENCES employees(id) ON DELETE SET NULL,
            changed_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            ip_address  INET,
            user_agent  TEXT,
            CONSTRAINT chk_audit_action CHECK (
                action IN ('INSERT', 'UPDATE', 'DELETE')
            ),
            CONSTRAINT chk_audit_values CHECK (
                (action = 'INSERT' AND old_values IS NULL)
                OR (action = 'DELETE' AND new_values IS NULL)
                OR action = 'UPDATE'
            )
        )
    """)
    op.execute("CREATE INDEX idx_audit_table_record ON audit_logs (table_name, record_id)")
    op.execute("CREATE INDEX idx_audit_changed_at ON audit_logs (changed_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_logs")
