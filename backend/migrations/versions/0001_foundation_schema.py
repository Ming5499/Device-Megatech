"""foundation schema: companies, offices, shifts, departments, employees, refresh_tokens

Revision ID: 0001
Revises:
Create Date: 2026-07-18

"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto"')

    op.execute("""
        CREATE OR REPLACE FUNCTION fn_set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        CREATE TABLE companies (
            id                      UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name                    VARCHAR(255) NOT NULL,
            address                 TEXT,
            logo_url                TEXT,
            timezone                VARCHAR(50)  NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
            gps_radius_meters       INTEGER      NOT NULL DEFAULT 100
                                                 CHECK (gps_radius_meters > 0),
            default_work_days       INTEGER[]    NOT NULL DEFAULT '{1,2,3,4,5}',
            default_start_time      TIME         NOT NULL DEFAULT '08:30',
            default_end_time        TIME         NOT NULL DEFAULT '17:30',
            default_tolerance_min   INTEGER      NOT NULL DEFAULT 10
                                                 CHECK (default_tolerance_min >= 0),
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE offices (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name                VARCHAR(255) NOT NULL,
            address             TEXT,
            latitude            DECIMAL(10,8),
            longitude           DECIMAL(11,8),
            gps_radius_meters   INTEGER      CHECK (gps_radius_meters > 0),
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE shifts (
            id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name                VARCHAR(100) NOT NULL,
            start_time          TIME         NOT NULL,
            end_time            TIME         NOT NULL,
            tolerance_minutes   INTEGER      NOT NULL DEFAULT 10
                                             CHECK (tolerance_minutes >= 0),
            working_days        INTEGER[]    NOT NULL DEFAULT '{1,2,3,4,5}',
            is_overnight        BOOLEAN      NOT NULL DEFAULT false,
            is_default          BOOLEAN      NOT NULL DEFAULT false,
            is_active           BOOLEAN      NOT NULL DEFAULT true,
            created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT chk_shift_times CHECK (
                is_overnight = true
                OR end_time > start_time
            )
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_shifts_single_default
            ON shifts (is_default)
            WHERE is_default = true
    """)

    op.execute("""
        CREATE TABLE departments (
            id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name        VARCHAR(255) NOT NULL,
            manager_id  UUID,
            is_active   BOOLEAN      NOT NULL DEFAULT true,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
        )
    """)

    op.execute("""
        CREATE TABLE employees (
            id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            department_id   UUID         REFERENCES departments(id) ON DELETE SET NULL,
            office_id       UUID         REFERENCES offices(id)     ON DELETE SET NULL,
            shift_id        UUID         REFERENCES shifts(id)      ON DELETE SET NULL,
            full_name       VARCHAR(255) NOT NULL,
            email           VARCHAR(255) NOT NULL,
            password_hash   VARCHAR(255) NOT NULL,
            role            VARCHAR(20)  NOT NULL,
            job_title       VARCHAR(255),
            employee_code   VARCHAR(50),
            device_user_id  VARCHAR(50),
            phone           VARCHAR(20),
            allow_remote    BOOLEAN      NOT NULL DEFAULT false,
            photo_url       TEXT,
            is_active       BOOLEAN      NOT NULL DEFAULT true,
            last_login_at   TIMESTAMPTZ,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_employees_email          UNIQUE (email),
            CONSTRAINT uq_employees_device_user_id UNIQUE (device_user_id),
            CONSTRAINT uq_employees_code           UNIQUE (employee_code),
            CONSTRAINT chk_employees_role          CHECK (role IN ('DIRECTOR', 'HR', 'EMPLOYEE', 'GUARD')),
            CONSTRAINT chk_employees_email_format  CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$')
        )
    """)

    op.execute("""
        ALTER TABLE departments
            ADD CONSTRAINT fk_departments_manager
            FOREIGN KEY (manager_id)
            REFERENCES employees(id)
            ON DELETE SET NULL
    """)

    op.execute("""
        CREATE TABLE refresh_tokens (
            id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id  UUID         NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
            token_hash   VARCHAR(255) NOT NULL,
            expires_at   TIMESTAMPTZ  NOT NULL,
            is_revoked   BOOLEAN      NOT NULL DEFAULT false,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
            revoked_at   TIMESTAMPTZ,
            CONSTRAINT uq_refresh_tokens_hash UNIQUE (token_hash),
            CONSTRAINT chk_refresh_revoked CHECK (
                (is_revoked = false AND revoked_at IS NULL)
                OR (is_revoked = true AND revoked_at IS NOT NULL)
            )
        )
    """)
    op.execute("""
        CREATE INDEX idx_refresh_expires
            ON refresh_tokens (expires_at)
            WHERE is_revoked = false
    """)

    op.execute("""
        CREATE INDEX idx_emp_active_dept
            ON employees (is_active, department_id)
    """)
    op.execute("""
        CREATE INDEX idx_emp_shift
            ON employees (shift_id)
            WHERE is_active = true
    """)

    for table in ("companies", "offices", "shifts", "departments", "employees"):
        op.execute(f"""
            CREATE TRIGGER trg_{table}_updated_at
                BEFORE UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at()
        """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS refresh_tokens")
    op.execute("ALTER TABLE departments DROP CONSTRAINT IF EXISTS fk_departments_manager")
    op.execute("DROP TABLE IF EXISTS employees")
    op.execute("DROP TABLE IF EXISTS departments")
    op.execute("DROP TABLE IF EXISTS shifts")
    op.execute("DROP TABLE IF EXISTS offices")
    op.execute("DROP TABLE IF EXISTS companies")
    op.execute("DROP FUNCTION IF EXISTS fn_set_updated_at")
