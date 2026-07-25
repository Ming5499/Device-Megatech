"""employees.attention_note + attention_note_acknowledged_at (KIOSK-03)

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-25

"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE employees
            ADD COLUMN attention_note TEXT,
            ADD COLUMN attention_note_acknowledged_at TIMESTAMPTZ
    """)
    op.execute("""
        COMMENT ON COLUMN employees.attention_note IS
        'Ghi chú nhắc nhở hành chính hiển thị cho bảo vệ tại kiosk khi NV chấm công (KIOSK-03, thêm 2026-07-25, xem docs/decisions.md) — không phải cảnh báo kỷ luật/an ninh.'
    """)
    op.execute("""
        COMMENT ON COLUMN employees.attention_note_acknowledged_at IS
        'NULL = ghi chú đang chờ hiện ở kiosk (chưa từng hiện từ lần đặt/sửa gần nhất). Set = NOW() ngay khi ghi chú được trả về trong 1 response tới kiosk lần đầu tiên.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS attention_note_acknowledged_at")
    op.execute("ALTER TABLE employees DROP COLUMN IF EXISTS attention_note")
