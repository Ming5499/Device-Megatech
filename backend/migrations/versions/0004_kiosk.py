"""kiosk_tokens + visitor_logs schema

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-23

"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE kiosk_tokens (
            id            UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            token         VARCHAR(64)  NOT NULL,
            device_id     UUID         REFERENCES devices(id)   ON DELETE SET NULL,
            office_id     UUID         REFERENCES offices(id)   ON DELETE SET NULL,
            created_by    UUID         NOT NULL REFERENCES employees(id) ON DELETE RESTRICT,
            last_used_at  TIMESTAMPTZ,
            is_active     BOOLEAN      NOT NULL DEFAULT true,
            created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_kiosk_tokens_token UNIQUE (token)
        )
    """)
    op.execute("""
        CREATE TABLE visitor_logs (
            id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            kiosk_token_id  UUID         REFERENCES kiosk_tokens(id) ON DELETE SET NULL,
            device_id       UUID         REFERENCES devices(id)      ON DELETE SET NULL,
            office_id       UUID         REFERENCES offices(id)      ON DELETE SET NULL,
            visitor_name    VARCHAR(255) NOT NULL,
            id_number       VARCHAR(50),
            vehicle_plate   VARCHAR(20),
            purpose         TEXT,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("CREATE INDEX idx_visitorlog_device_time ON visitor_logs (device_id, created_at DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS visitor_logs")
    op.execute("DROP TABLE IF EXISTS kiosk_tokens")
