"""devices, device_events, device_commands, attendance_records schema

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-19

"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE devices (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            office_id           UUID         REFERENCES offices(id) ON DELETE SET NULL,
            name                VARCHAR(100) NOT NULL,
            serial_number       VARCHAR(50)  NOT NULL,
            device_token        VARCHAR(64)  NOT NULL,
            ip_address          INET,
            port                INTEGER      NOT NULL DEFAULT 4370
                                             CHECK (port BETWEEN 1 AND 65535),
            firmware_version    VARCHAR(50),
            last_attlog_stamp   INTEGER      NOT NULL DEFAULT 0
                                             CHECK (last_attlog_stamp >= 0),
            last_online_at      TIMESTAMPTZ,
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_devices_serial UNIQUE (serial_number),
            CONSTRAINT uq_devices_token  UNIQUE (device_token)
        )
    """)

    op.execute("""
        CREATE TABLE device_events (
            id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            device_id        UUID         NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
            device_user_id   VARCHAR(50)  NOT NULL,
            event_type       VARCHAR(30)  NOT NULL,
            event_time       TIMESTAMPTZ  NOT NULL,
            verify_mode      VARCHAR(20),
            raw_payload      JSONB        NOT NULL,
            processed        BOOLEAN      NOT NULL DEFAULT false,
            processed_at     TIMESTAMPTZ,
            error            TEXT,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_device_events_type CHECK (
                event_type IN ('checkin', 'checkout', 'access_denied', 'device_online', 'device_offline')
            ),
            CONSTRAINT chk_device_events_verify CHECK (
                verify_mode IS NULL
                OR verify_mode IN ('face', 'fingerprint', 'card', 'password', 'unknown')
            )
        )
    """)

    op.execute("""
        CREATE TABLE device_commands (
            id            SERIAL       PRIMARY KEY,
            device_id     UUID         NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
            command_text  TEXT         NOT NULL,
            status        VARCHAR(20)  NOT NULL DEFAULT 'pending',
            result_code   INTEGER,
            result_text   TEXT,
            created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            sent_at       TIMESTAMPTZ,
            completed_at  TIMESTAMPTZ,
            CONSTRAINT chk_device_commands_status CHECK (
                status IN ('pending', 'sent', 'done', 'error')
            )
        )
    """)

    op.execute("""
        CREATE TABLE attendance_records (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id         UUID         NOT NULL REFERENCES employees(id)     ON DELETE RESTRICT,
            shift_id            UUID         NOT NULL REFERENCES shifts(id)        ON DELETE RESTRICT,
            date                DATE         NOT NULL,
            check_in_time       TIMESTAMPTZ,
            check_out_time      TIMESTAMPTZ,
            status              VARCHAR(20)  NOT NULL DEFAULT 'absent',
            type                VARCHAR(20)  NOT NULL,
            check_in_lat        DECIMAL(10,8),
            check_in_lng        DECIMAL(11,8),
            check_in_accuracy   DECIMAL(8,2),
            source_event_id     UUID         REFERENCES device_events(id) ON DELETE SET NULL,
            note                TEXT,
            created_by          UUID         REFERENCES employees(id) ON DELETE SET NULL,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_attendance_per_shift_day UNIQUE (employee_id, shift_id, date),
            CONSTRAINT chk_attendance_status CHECK (
                status IN ('on_time', 'late', 'absent', 'incomplete')
            ),
            CONSTRAINT chk_attendance_type CHECK (
                type IN ('onsite', 'remote', 'manual')
            ),
            CONSTRAINT chk_attendance_times CHECK (
                check_in_time IS NULL
                OR check_out_time IS NULL
                OR check_out_time > check_in_time
            ),
            CONSTRAINT chk_attendance_gps CHECK (
                (check_in_lat IS NULL) = (check_in_lng IS NULL)
            )
        )
    """)

    # ── indexes (docs/fuwa_ams_erd.sql §15) ──
    op.execute("CREATE INDEX idx_att_emp_date ON attendance_records (employee_id, date DESC)")
    op.execute("CREATE INDEX idx_att_date ON attendance_records (date DESC)")
    op.execute("CREATE INDEX idx_att_status_date ON attendance_records (status, date DESC)")
    # idx_att_emp_month: PostgreSQL requires functions in index expressions to be IMMUTABLE.
    # DATE_TRUNC without explicit cast is STABLE (resolves to timestamptz version), so we
    # explicitly cast to ::timestamp which resolves to the IMMUTABLE overload.
    op.execute("CREATE INDEX idx_att_emp_month ON attendance_records (employee_id, DATE_TRUNC('month', date::timestamp))")
    op.execute("""
        CREATE INDEX idx_devevt_unprocessed ON device_events (created_at) WHERE processed = false
    """)
    op.execute("CREATE INDEX idx_devevt_device_time ON device_events (device_id, event_time DESC)")
    op.execute("CREATE INDEX idx_devevt_user ON device_events (device_user_id)")
    op.execute("""
        CREATE INDEX idx_devcmd_pending ON device_commands (device_id, created_at) WHERE status = 'pending'
    """)
    op.execute("""
        CREATE INDEX idx_devices_online ON devices (last_online_at DESC) WHERE is_active = true
    """)

    # ── triggers (docs/fuwa_ams_erd.sql §16) ──
    op.execute("""
        CREATE TRIGGER trg_devices_updated_at
            BEFORE UPDATE ON devices
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at()
    """)
    op.execute("""
        CREATE TRIGGER trg_attendance_updated_at
            BEFORE UPDATE ON attendance_records
            FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS attendance_records")
    op.execute("DROP TABLE IF EXISTS device_commands")
    op.execute("DROP TABLE IF EXISTS device_events")
    op.execute("DROP TABLE IF EXISTS devices")
