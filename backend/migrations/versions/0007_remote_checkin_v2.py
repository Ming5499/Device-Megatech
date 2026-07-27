"""remote check-in v2: attendance_records GPS/review/photo columns + checkin_locations

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-27

"""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE attendance_records
            ADD COLUMN check_out_lat       DECIMAL(10,8),
            ADD COLUMN check_out_lng       DECIMAL(11,8),
            ADD COLUMN check_out_accuracy  DECIMAL(8,2),
            ADD COLUMN review_status       VARCHAR(20),
            ADD COLUMN check_in_photo_url  TEXT,
            ADD COLUMN check_out_photo_url TEXT
    """)
    op.execute("""
        ALTER TABLE attendance_records
            ADD CONSTRAINT chk_attendance_gps_out CHECK (
                (check_out_lat IS NULL) = (check_out_lng IS NULL)
            )
    """)
    op.execute("""
        ALTER TABLE attendance_records
            ADD CONSTRAINT chk_attendance_review_status CHECK (
                review_status IS NULL OR review_status IN ('pending', 'approved', 'rejected')
            )
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.review_status IS
        'Chỉ dùng khi type=remote. NULL cho onsite/manual. pending = ngoài bán kính mọi địa điểm hợp lệ ở lần vào HOẶC ra, chờ HR duyệt qua PATCH /api/attendance/{id}/review. approved = trong bán kính cả 2 lần (hoặc HR duyệt tay). rejected = HR từ chối tay (thêm 2026-07-27, xem docs/decisions.md).'
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.check_in_photo_url IS
        'Selfie bắt buộc lúc remote check-in. NULL cho onsite/manual.'
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.check_out_photo_url IS
        'Selfie bắt buộc lúc remote check-out. NULL cho onsite/manual.'
    """)

    op.execute("""
        CREATE TABLE checkin_locations (
            id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name             VARCHAR(255) NOT NULL,
            address          TEXT,
            latitude         DECIMAL(10,8) NOT NULL,
            longitude        DECIMAL(11,8) NOT NULL,
            approval_status  VARCHAR(20)  NOT NULL DEFAULT 'pending',
            created_by       UUID         REFERENCES employees(id) ON DELETE SET NULL,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

            CONSTRAINT chk_checkin_locations_approval_status CHECK (
                approval_status IN ('pending', 'approved', 'rejected')
            )
        )
    """)
    op.execute("""
        COMMENT ON TABLE checkin_locations IS
        'Địa điểm hợp lệ bổ sung (văn phòng khác hoặc khách hàng) cho remote check-in. Dùng chung company.gps_radius_meters, không có bán kính riêng.'
    """)
    op.execute("""
        COMMENT ON COLUMN checkin_locations.created_by IS
        'NULL nếu HR/Director tạo tay (auto approved). UUID nếu nhân viên tự đăng ký (mặc định pending).'
    """)
    op.execute("""
        COMMENT ON COLUMN checkin_locations.approval_status IS
        'pending: chờ duyệt, chưa tính vào bán kính hợp lệ | approved: HR đã duyệt, tính vào bán kính | rejected: HR từ chối.'
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS checkin_locations")
    op.execute("ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS chk_attendance_review_status")
    op.execute("ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS chk_attendance_gps_out")
    op.execute("""
        ALTER TABLE attendance_records
            DROP COLUMN IF EXISTS check_out_lat,
            DROP COLUMN IF EXISTS check_out_lng,
            DROP COLUMN IF EXISTS check_out_accuracy,
            DROP COLUMN IF EXISTS review_status,
            DROP COLUMN IF EXISTS check_in_photo_url,
            DROP COLUMN IF EXISTS check_out_photo_url
    """)
