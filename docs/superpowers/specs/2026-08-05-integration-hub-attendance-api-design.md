# Integration Hub — API tích hợp chấm công cho Fuwa Integration Hub — Design

**Ngày:** 2026-08-05
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Fuwa (công ty sản xuất + phân phối B2B) đang xây 1 **Integration Hub** riêng (repo `F:\integration hub`, không phải repo này) để gom dữ liệu từ 4 nguồn nội bộ — ERP-HR tự build (chính là Fuwa AMS, repo này), FAST (kế toán), Odoo (sản xuất), App B2B tự build — về 1 Data Warehouse dùng cho Dashboard Metabase nội bộ.

Theo `Fuwa_KienTrucIntegrationHub_va_LoTrinh_v1.md` (repo Hub) GĐ1, Hub sẽ kết nối nguồn **ERP-HR trước tiên** (nguồn dễ kiểm soát nhất) qua 1 `hr_erp_adapter` chạy định kỳ bằng Prefect. Risk `R09` trong `Fuwa_Risk_Register.md` (repo Hub) ghi rõ: *"ERP-HR tự build chưa có tài liệu API/schema chính thức — 'tự chủ API' mới là giả định, chưa kiểm chứng"* — spec này là câu trả lời cho gap đó, từ phía Fuwa AMS.

**Quyết định đã chốt qua brainstorming (2026-08-05):**
- Kết nối qua **REST API mới** (không đọc thẳng Postgres) — tách biệt khỏi schema nội bộ, khớp nguyên tắc "mọi dữ liệu qua Adapter" mà Hub đã áp dụng cho Odoo/FAST.
- Mạng: Fuwa AMS server và Hub (VPS-B) kết nối qua **internet công khai** (không chung VPN) — cần auth mạnh hơn mức nội bộ.
- Auth: **OAuth2 client-credentials** (không dùng API key tĩnh, không tái dùng JWT user login).
- Đồng bộ: **change feed / outbox pattern** qua bảng `integration_events`, sinh bằng **DB trigger** trên 5 bảng nghiệp vụ — không dùng filter `updated_at_gte` đơn thuần, không kéo full theo ngày.
- Phạm vi entity: `attendance_records`, `employees`, `departments`, `offices`, `shifts` (đủ dữ liệu dựng dashboard, không chỉ số liệu thô).
- Retention: giữ event 90 ngày, có job dọn định kỳ.

**Ngoài scope của spec này:**
- Code phía Hub (`hr_erp_adapter`, ERD `oltp`/`mart` cho domain HR, Prefect flow) — thuộc repo `F:\integration hub`, đội Hub tự triển khai dựa trên contract API mô tả ở đây.
- IP allowlist/rate-limit ở tầng Nginx/firewall cho route `/api/integration/*` — cần bổ sung vào `docs/Deployment_SOP_Fuwa_AMS_v1.0.md` khi triển khai thật, không phải code trong spec này.
- Cơ chế quản lý nhiều client tích hợp (rotate secret, UI quản trị client) — hiện tại chỉ có 1 client (Hub), bảng `integration_clients` thiết kế đủ mở rộng nhưng không xây UI quản trị trong scope này.

---

## 1. Kiến trúc tổng quan

Thêm 1 module tích hợp mới, độc lập với API admin hiện có — không sửa route/logic nghiệp vụ cũ:

```
backend/app/
  models/
    integration_event.py      # IntegrationEvent
    integration_client.py     # IntegrationClient
  schemas/
    integration.py            # TokenRequest, TokenResponse, EventOut, EventListMeta
  services/
    integration_service.py    # issue_token, list_events, purge_old_events
  api/
    integration.py            # POST /api/integration/oauth/token, GET /api/integration/events
  jobs/
    purge_integration_events.py   # RQ Scheduler job, chạy hàng ngày
```

**2 luồng:**
- **Ghi (background, tự động, transparent với code hiện có):** Bất kỳ INSERT/UPDATE nào trên `attendance_records`, `employees`, `departments`, `offices`, `shifts` → DB trigger tự ghi 1 dòng vào `integration_events` (payload = snapshot JSONB của row) trong cùng transaction — không phụ thuộc code path nào gọi (ADMS webhook, remote check-in, kiosk, PATCH tay, job `finalize_daily_attendance`, CRUD employees/departments/offices/shifts đều tự động có event).
- **Đọc (Hub gọi định kỳ qua Prefect):** Hub xin access token qua OAuth2 client-credentials → gọi `GET /api/integration/events?after_id=<cursor>&limit=N` lấy event mới theo thứ tự tăng dần → Hub tự lưu cursor cuối cùng đã xử lý (`sync_state`, đã có sẵn trong kiến trúc Hub) → lần sau chỉ lấy tiếp từ đó.

---

## 2. Data model

**Migration mới** (tiếp theo sau migration mới nhất hiện có trong `backend/migrations/versions/`), thêm 2 bảng + trigger trên 5 bảng đã có:

### 2.1 `integration_events` (change feed, append-only)

```sql
CREATE TABLE integration_events (
    id           BIGSERIAL    PRIMARY KEY,
    entity_type  VARCHAR(30)  NOT NULL
                 CHECK (entity_type IN ('attendance_record','employee','department','office','shift')),
    entity_id    UUID         NOT NULL,
    action       VARCHAR(10)  NOT NULL CHECK (action IN ('insert','update')),
    payload      JSONB        NOT NULL,
    occurred_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
```

`id` là cursor — Hub dùng làm `after_id`. Không có `delete`: dự án không hard-delete bất kỳ bảng nghiệp vụ nào (nguyên tắc đã chốt từ M1), soft-delete/vô hiệu hoá luôn thể hiện qua `action='update'` với `payload.is_active=false`.

### 2.2 `integration_clients` (đăng ký OAuth2 client)

```sql
CREATE TABLE integration_clients (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id           VARCHAR(100) NOT NULL UNIQUE,
    client_secret_hash  VARCHAR(255) NOT NULL,
    name                VARCHAR(255) NOT NULL,
    scopes              TEXT[]       NOT NULL DEFAULT '{hr:read}',
    is_active           BOOLEAN      NOT NULL DEFAULT true,
    last_used_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
```

Thu hồi bằng `is_active=false`, không xoá row — cùng nguyên tắc soft-delete toàn dự án.

### 2.3 Trigger dùng chung

```sql
CREATE OR REPLACE FUNCTION fn_emit_integration_event()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO integration_events (entity_type, entity_id, action, payload)
    VALUES (
        TG_ARGV[0],
        NEW.id,
        lower(TG_OP)::VARCHAR(10),
        to_jsonb(NEW)
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

Gắn `AFTER INSERT OR UPDATE ON <table> FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('<entity_type>')` cho cả 5 bảng — cùng pattern với `fn_set_updated_at` đã áp dụng cho 6 bảng trong migration M1 (`docs/decisions.md`, migration `0001_foundation_schema.py`).

Hàm trigger **cố tình giữ tối giản** (chỉ `to_jsonb` + `INSERT`, không thêm logic nghiệp vụ) — vì trigger chạy trong cùng transaction với write gốc, lỗi trong trigger sẽ rollback cả write nghiệp vụ thật. Đây là đánh đổi có chủ đích (thà chặn cứng còn hơn âm thầm mất event), giảm thiểu rủi ro bằng cách giữ trigger đơn giản nhất có thể và test riêng cho cả 5 bảng.

### 2.4 Backfill

Cùng migration: seed 1 event `action='insert'` cho toàn bộ row hiện có của 5 bảng, để lần sync đầu tiên của Hub (`after_id=0`) lấy được cả dữ liệu lịch sử qua đúng 1 cơ chế — không cần endpoint bootstrap riêng.

```sql
INSERT INTO integration_events (entity_type, entity_id, action, payload)
SELECT 'employee', id, 'insert', to_jsonb(employees) FROM employees;
-- tương tự cho departments, offices, shifts, attendance_records
```

### 2.5 Retention

RQ Scheduler job mới `purge_old_integration_events`, chạy hàng ngày (cùng cơ chế `finalize_daily_attendance`), xoá `WHERE occurred_at < NOW() - INTERVAL '90 days'`.

---

## 3. API Endpoints

### 3.1 `POST /api/integration/oauth/token`

Request: `{ "client_id": "fuwa-integration-hub", "client_secret": "...", "grant_type": "client_credentials" }`

Response 200: `{ "success": true, "data": { "access_token": "...", "token_type": "bearer", "expires_in": 3600, "scope": "hr:read" } }`

Lỗi: `401 INVALID_CLIENT` — dùng chung thông báo cho cả 2 trường hợp `client_id` không tồn tại và `client_secret` sai (không lộ client nào tồn tại), verify timing-safe giống pattern `auth_service.login` (`decisions.md` 2026-07-19) — luôn chạy `verify_password` kể cả khi không tìm thấy client, tránh dò `client_id` qua thời gian phản hồi. `client.is_active=false` → cùng lỗi.

Access token là JWT riêng biệt (không dùng chung `create_access_token` của user login — audience/claim khác): payload `{sub: client_id, scope: "hr:read", exp}` (nhiều scope thì cách nhau bằng dấu cách, đúng chuẩn OAuth2, dù cột `integration_clients.scopes` lưu dạng mảng trong DB), ký `SECRET_KEY`, HS256, sống **1 giờ**. Không có refresh token/cookie — Hub tự xin token mới khi hết hạn (đây là job nền, không phải phiên trình duyệt).

### 3.2 `GET /api/integration/events`

| Tham số | Loại | Bắt buộc | Mô tả |
|---|---|---|---|
| after_id | integer | Không | Lấy event có `id > after_id`. Mặc định 0 (từ đầu, bao gồm backfill). |
| limit | integer | Không | Default 500, max 2000 |

Auth: `Authorization: Bearer <access_token>` — dependency riêng `get_current_integration_client` (tách hoàn toàn khỏi `get_current_employee`), kiểm tra `scope` chứa `hr:read`.

Response 200:
```json
{
  "success": true,
  "data": [
    {"id": 1042, "entity_type": "attendance_record", "entity_id": "uuid", "action": "update", "payload": {...}, "occurred_at": "2026-08-05T09:00:00+07:00"}
  ],
  "meta": { "count": 500, "next_after_id": 1542, "has_more": true }
}
```

Hub đọc `next_after_id`, lưu làm cursor cho lần gọi kế tiếp, dừng khi `has_more=false`.

Lỗi: `401 TOKEN_EXPIRED`/`INVALID_TOKEN` — thiếu header, token sai/hết hạn/không đúng audience (vd dùng nhầm JWT user login), hoặc thiếu scope `hr:read`.

### 3.3 Bảo mật tầng hạ tầng (ngoài scope code, ghi chú cho Deployment SOP)

Vì expose qua internet công khai: khuyến nghị IP allowlist ở Nginx/firewall riêng cho `/api/integration/*` (chỉ IP egress VPS-B), cộng rate-limit cơ bản ở Nginx — không dựa hoàn toàn vào JWT auth làm phòng tuyến duy nhất.

---

## 4. Data flow & Error handling

**Luồng ghi:** Mọi điểm ghi hiện tại (`push.py` xử lý ATTLOG, `remote-checkin`, kiosk manual, `PATCH /api/attendance/{id}`, job `finalize_daily_attendance`, CRUD employees/departments/offices/shifts) giữ nguyên 100% — không sửa service nào. Trigger chạy trong cùng transaction với write gốc → atomic, không có nguy cơ lệch giữa dữ liệu thật và change feed.

**Luồng đọc:** Hub tự lưu cursor, gọi lặp cho đến `has_more=false`, ghi `payload` thẳng vào `oltp.raw_v1_hr_*` (Raw layer append-only phía Hub). Nếu Hub crash giữa chừng, resume từ cursor đã lưu lần cuối (at-least-once) — AMS không cần biết Hub đã xử lý tới đâu.

| Tình huống | Xử lý |
|---|---|
| Hub offline dài ngày, event tồn đọng | Không cần AMS xử lý — job purge 90 ngày tự lo, miễn Hub quay lại trong 90 ngày |
| `after_id` vượt id lớn nhất hiện có | `data: []`, `has_more: false` — không phải lỗi |
| `after_id` âm hoặc không phải số | `422` (Pydantic validate chuẩn FastAPI) |
| Access token hết hạn giữa lúc phân trang | `401 TOKEN_EXPIRED` — Hub tự xin token mới, gọi lại từ `after_id` đã lưu, không mất dữ liệu |
| `client_secret` sai nhiều lần liên tiếp | Không tự khoá client ở phase này (YAGNI — chỉ 1 client, brute-force qua internet đã chặn ở IP allowlist §3.3) |
| Trigger lỗi khi ghi event | Rollback cả write nghiệp vụ gốc (đánh đổi có chủ đích, xem §2.3) |

---

## 5. Testing

Theo TDD convention của dự án (pytest + pytest-asyncio + httpx, fixtures `db_session`/`client` có sẵn) — viết test trước, code sau.

**`tests/test_integration_migration.py`** — trigger + schema
- Bảng `integration_events`, `integration_clients` tồn tại sau migration
- Insert 1 row vào từng bảng trong 5 bảng → assert có đúng 1 `integration_events` row mới, `action='insert'`, `payload` khớp row vừa insert (parametrize theo 5 bảng, tái dùng helper insert đã có trong `test_auth.py`/`test_process_device_event.py`)
- UPDATE 1 row đã có → assert `action='update'`, `payload` là snapshot **sau** update
- Backfill: sau khi chạy migration trên DB đã có data cũ → assert số event `action='insert'` khớp đúng số row hiện có mỗi bảng

**`tests/test_integration_auth.py`** — OAuth2 token endpoint
- `client_id`/`client_secret` đúng, `is_active=true` → 200, `access_token` decode được, đúng `scope`
- Sai `client_secret` → 401 `INVALID_CLIENT`
- `client_id` không tồn tại → 401 `INVALID_CLIENT` (thông báo giống hệt case sai secret)
- `is_active=false` → 401 `INVALID_CLIENT`

**`tests/test_integration_events.py`** — events endpoint
- Không có `Authorization` header → 401
- Access token của employee JWT thường (không phải integration token) → 401 (2 hệ auth tách biệt hoàn toàn)
- Token hợp lệ, `after_id=0` → trả đúng thứ tự tăng dần theo `id`
- `after_id` = id lớn nhất hiện có → `data: []`, `has_more: false`
- Số event > `limit` → `has_more: true`, `next_after_id` = id cuối trang hiện tại; gọi lại với `after_id=next_after_id` → tiếp đúng trang kế, không trùng không sót (test round-trip 2-3 trang)
- `after_id=-1` hoặc không phải số → 422
- End-to-end: gọi 1 service thật đã có (vd `create_employee`) qua `client` fixture → gọi `GET /api/integration/events` bằng integration token → assert event tương ứng xuất hiện đúng `entity_type=employee`, `action=insert`

**`tests/test_integration_purge_job.py`** — retention job
- Event `occurred_at` giả lập > 90 ngày trước → bị xoá sau khi chạy `purge_old_integration_events`
- Event trong vòng 90 ngày → giữ nguyên
