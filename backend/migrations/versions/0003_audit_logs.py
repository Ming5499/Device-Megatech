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

    # ERD §14: "Revoke UPDATE/DELETE từ app user sau khi tạo" -- immutable audit trail, tamper-
    # resistant even if the app's own DB credentials are compromised. CURRENT_USER (not a
    # hardcoded role name) targets whichever role runs this migration -- by this project's
    # convention that's the same role the app connects as at runtime. Table ownership (DROP,
    # ALTER) is unaffected by this REVOKE.
    #
    # DELETE-only, not UPDATE: audit_logs.changed_by REFERENCES employees(id) ON DELETE SET
    # NULL, and Postgres enforces that SET NULL action as an internal UPDATE on audit_logs --
    # which requires the deleting role to hold UPDATE privilege on audit_logs, independent of
    # whether any row actually references the employee being deleted. Revoking UPDATE here
    # breaks every employees DELETE (confirmed: broke a test that hard-deletes a throwaway
    # employee). Revoking DELETE alone still blocks outright destruction of audit rows while
    # leaving that FK action able to fire. See docs/decisions.md, [database, security],
    # 2026-07-21, for the full tradeoff (an UPDATE could still rewrite old_values/new_values --
    # weaker than full immutability, but doesn't break employee deletion).
    op.execute("REVOKE DELETE ON audit_logs FROM CURRENT_USER")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_logs")
