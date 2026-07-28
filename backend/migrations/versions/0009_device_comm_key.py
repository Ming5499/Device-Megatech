"""devices.comm_key -- comm key/password cho giao thuc TCP/SDK (port 4370)

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-28

"""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE devices
            ADD COLUMN comm_key INTEGER NOT NULL DEFAULT 0
    """)
    op.execute("""
        COMMENT ON COLUMN devices.comm_key IS
        '"Ma so ket noi"/comm key cua giao thuc TCP/SDK (cong 4370, dung cho enroll tu xa + xoa NV khoi may qua pyzk). Cau hinh tren man hinh may (menu Ket noi PC). 0 = khong mat khau (mac dinh pyzk). Them 2026-07-28, xem docs/decisions.md.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE devices DROP COLUMN IF EXISTS comm_key")
