"""time off: leave_types, leave_allocations, leave_requests, holidays

Revision ID: 0008
Revises: 0007
Create Date: 2026-07-28

"""
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE leave_types (
            id                    UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name                  VARCHAR(255) NOT NULL,
            color                 VARCHAR(20)  NOT NULL,
            requires_allocation   BOOLEAN      NOT NULL DEFAULT true,
            is_active             BOOLEAN      NOT NULL DEFAULT true,
            created_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)
    op.execute("""
        COMMENT ON TABLE leave_types IS
        'Loại ngày nghỉ tự cấu hình. Xoá = is_active=false (soft delete).'
    """)
    op.execute("""
        COMMENT ON COLUMN leave_types.requires_allocation IS
        'true: phải có đủ leave_allocations mới gửi được đơn. false: không kiểm tra số dư (VD nghỉ ốm, nghỉ không lương).'
    """)

    op.execute("""
        CREATE TABLE leave_allocations (
            id             UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id    UUID          NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
            leave_type_id  UUID          NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT,
            days_granted   DECIMAL(5,1)  NOT NULL,
            valid_from     DATE          NOT NULL,
            valid_to       DATE          NOT NULL,
            note           TEXT,
            created_by     UUID          REFERENCES employees(id) ON DELETE SET NULL,
            created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

            CONSTRAINT chk_leave_allocations_days  CHECK (days_granted > 0),
            CONSTRAINT chk_leave_allocations_dates CHECK (valid_to >= valid_from)
        )
    """)
    op.execute("""
        COMMENT ON TABLE leave_allocations IS
        'Ngày nghỉ đã cấp tay. Số dư còn lại = tổng days_granted (còn hiệu lực) trừ tổng days_count các đơn pending/approved cùng loại.'
    """)
    op.execute("""
        COMMENT ON COLUMN leave_allocations.created_by IS
        'HR/Director đã cấp. NULL nếu người cấp bị xoá sau đó.'
    """)

    op.execute("""
        CREATE TABLE leave_requests (
            id             UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id    UUID          NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
            leave_type_id  UUID          NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT,
            date_from      DATE          NOT NULL,
            date_to        DATE          NOT NULL,
            half_day       VARCHAR(10),
            days_count     DECIMAL(5,1)  NOT NULL,
            reason         TEXT,
            status         VARCHAR(20)   NOT NULL DEFAULT 'pending',
            reviewed_by    UUID          REFERENCES employees(id) ON DELETE SET NULL,
            reviewed_at    TIMESTAMPTZ,
            created_by     UUID          NOT NULL REFERENCES employees(id) ON DELETE RESTRICT,
            created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

            CONSTRAINT chk_leave_requests_dates    CHECK (date_to >= date_from),
            CONSTRAINT chk_leave_requests_half_day CHECK (half_day IS NULL OR half_day IN ('morning', 'afternoon')),
            CONSTRAINT chk_leave_requests_status   CHECK (status IN ('pending', 'approved', 'rejected'))
        )
    """)
    op.execute("CREATE INDEX idx_leave_requests_employee_status ON leave_requests (employee_id, status)")
    op.execute("CREATE INDEX idx_leave_requests_dates ON leave_requests (date_from, date_to)")
    op.execute("""
        COMMENT ON TABLE leave_requests IS
        'Đơn xin nghỉ phép. half_day chỉ có giá trị khi date_from = date_to.'
    """)
    op.execute("""
        COMMENT ON COLUMN leave_requests.created_by IS
        'Ai tạo đơn -- khác employee_id nếu HR/Director tạo hộ nhân viên khác.'
    """)
    op.execute("""
        COMMENT ON COLUMN leave_requests.days_count IS
        'Tự tính: (date_to - date_from + 1) ngày, hoặc 0.5 nếu half_day khác NULL.'
    """)

    op.execute("""
        CREATE TABLE holidays (
            id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name        VARCHAR(255) NOT NULL,
            date_from   DATE         NOT NULL,
            date_to     DATE         NOT NULL,
            is_active   BOOLEAN      NOT NULL DEFAULT true,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

            CONSTRAINT chk_holidays_dates CHECK (date_to >= date_from)
        )
    """)
    op.execute("""
        COMMENT ON TABLE holidays IS
        'Ngày lễ công ty (có thể nhiều ngày liên tiếp, VD nghỉ Tết). Xoá = is_active=false.'
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS holidays")
    op.execute("DROP TABLE IF EXISTS leave_requests")
    op.execute("DROP TABLE IF EXISTS leave_allocations")
    op.execute("DROP TABLE IF EXISTS leave_types")
