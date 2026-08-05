"""integration_events + integration_clients -- change-feed outbox for Fuwa Integration Hub

Revision ID: 0010
Revises: 0009
Create Date: 2026-08-05

"""
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

_TRIGGER_TABLES = (
    ("employees", "employee"),
    ("departments", "department"),
    ("offices", "office"),
    ("shifts", "shift"),
    ("attendance_records", "attendance_record"),
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE integration_events (
            id           BIGSERIAL    PRIMARY KEY,
            entity_type  VARCHAR(30)  NOT NULL,
            entity_id    UUID         NOT NULL,
            action       VARCHAR(10)  NOT NULL,
            payload      JSONB        NOT NULL,
            occurred_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_integration_events_entity_type CHECK (
                entity_type IN ('attendance_record','employee','department','office','shift')
            ),
            CONSTRAINT chk_integration_events_action CHECK (action IN ('insert','update'))
        )
    """)
    op.execute("CREATE INDEX idx_integration_events_occurred_at ON integration_events (occurred_at)")

    op.execute("""
        CREATE TABLE integration_clients (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            client_id           VARCHAR(100) NOT NULL,
            client_secret_hash  VARCHAR(255) NOT NULL,
            name                VARCHAR(255) NOT NULL,
            scopes              TEXT[]       NOT NULL DEFAULT '{hr:read}',
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            last_used_at        TIMESTAMPTZ,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_integration_clients_client_id UNIQUE (client_id)
        )
    """)

    # Generic outbox trigger: TG_ARGV[0] carries the canonical entity_type for whichever
    # table this instance is attached to (see the per-table CREATE TRIGGER calls below).
    # Deliberately minimal (to_jsonb + INSERT only, no branching) -- this runs inside the
    # SAME transaction as the business write, so a bug here would roll back real attendance
    # data too. See docs/superpowers/specs/2026-08-05-integration-hub-attendance-api-design.md
    # section 2.3 for the full tradeoff reasoning.
    # Password hash must never leave employees via the outbox (security: prevents hash leakage to external clients).
    op.execute("""
        CREATE OR REPLACE FUNCTION fn_emit_integration_event()
        RETURNS TRIGGER AS $$
        BEGIN
            INSERT INTO integration_events (entity_type, entity_id, action, payload)
            VALUES (TG_ARGV[0], NEW.id, lower(TG_OP), to_jsonb(NEW) - 'password_hash');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    for table_name, entity_type in _TRIGGER_TABLES:
        op.execute(f"""
            CREATE TRIGGER trg_emit_integration_event_{table_name}
                AFTER INSERT OR UPDATE ON {table_name}
                FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('{entity_type}')
        """)

    # Backfill: seed an 'insert' event for every row that already existed when this
    # migration ran, so the Hub's very first sync (after_id=0) sees full history through
    # the same single mechanism instead of needing a separate bootstrap endpoint.
    for table_name, entity_type in _TRIGGER_TABLES:
        op.execute(f"""
            INSERT INTO integration_events (entity_type, entity_id, action, payload)
            SELECT '{entity_type}', id, 'insert', to_jsonb({table_name}) - 'password_hash' FROM {table_name}
        """)


def downgrade() -> None:
    for table_name, _entity_type in _TRIGGER_TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS trg_emit_integration_event_{table_name} ON {table_name}")
    op.execute("DROP FUNCTION IF EXISTS fn_emit_integration_event")
    op.execute("DROP TABLE IF EXISTS integration_clients")
    op.execute("DROP TABLE IF EXISTS integration_events")
