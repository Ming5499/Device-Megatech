"""employees.fingerprint_enrolled_at + face_enrolled_at (DEV-09)

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-25

"""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE employees
            ADD COLUMN fingerprint_enrolled_at TIMESTAMPTZ,
            ADD COLUMN face_enrolled_at        TIMESTAMPTZ
    """)
    op.execute("""
        COMMENT ON COLUMN employees.fingerprint_enrolled_at IS
        'Thời điểm NV hoàn tất đăng ký vân tay tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template vân tay -- máy chấm công là nơi lưu trữ/đối chiếu duy nhất.'
    """)
    op.execute("""
        COMMENT ON COLUMN employees.face_enrolled_at IS
        'Thời điểm NV hoàn tất đăng ký khuôn mặt tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template khuôn mặt.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS face_enrolled_at")
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS fingerprint_enrolled_at")
