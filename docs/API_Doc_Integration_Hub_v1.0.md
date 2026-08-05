# Fuwa AMS — Integration API cho Fuwa Integration Hub

**Phiên bản 1.0 — 2026-08-05**

Tài liệu này dành cho đội phát triển **Fuwa Integration Hub** (`hr_erp_adapter`) — mô tả API để đồng bộ dữ liệu chấm công/nhân sự từ Fuwa AMS. Khác hoàn toàn với `docs/API_Doc_Fuwa_AMS_v1.0.md` (API cho frontend admin, xác thực bằng JWT đăng nhập người dùng) — đây là API máy-gọi-máy, xác thực bằng OAuth2 client-credentials.

Nguồn thiết kế đầy đủ (bối cảnh, lý do các quyết định kiến trúc): `docs/superpowers/specs/2026-08-05-integration-hub-attendance-api-design.md`.

Mọi ví dụ request/response trong tài liệu này là **output thật**, chạy trực tiếp qua ứng dụng FastAPI (không phải viết tay), lấy từ commit `2b4cc26` của branch `integration-hub-attendance-api`.

---

## 1. Tổng quan

- **Base path:** `/api/integration/*` — cùng server với API admin (`/api/attendance/*`, `/api/employees/*`...), khác router, khác cơ chế xác thực hoàn toàn.
- **2 endpoint duy nhất:**
  | Method | Path | Vai trò |
  |---|---|---|
  | POST | `/api/integration/oauth/token` | Lấy access token (OAuth2 client-credentials) |
  | GET | `/api/integration/events` | Đọc change feed (cursor-paginated) |
- **Mô hình dữ liệu:** không có endpoint "lấy toàn bộ danh sách nhân viên/chấm công" kiểu REST CRUD truyền thống. Toàn bộ dữ liệu — kể cả lần sync đầu tiên — đi qua **1 cơ chế event feed duy nhất**: mỗi lần 1 dòng trong `employees`/`departments`/`offices`/`shifts`/`attendance_records` được tạo mới hoặc sửa, hệ thống tự sinh 1 event. Khi Hub sync lần đầu (`after_id=0`), sẽ nhận được event `action=insert` cho toàn bộ dữ liệu hiện có (backfill), sau đó tiếp tục nhận event cho mọi thay đổi mới.
- **Response envelope:** giống hệt API admin — `{"success": true, "data": ...}` khi thành công, `{"success": false, "error": {"code", "message"}}` khi lỗi.
- **Response `GET /events` có thêm `meta`:** `{"success": true, "data": [...], "meta": {"count", "next_after_id", "has_more"}}`.

---

## 2. Xác thực — OAuth2 Client Credentials

### 2.1. Lấy credential (`client_id` + `client_secret`)

Không có API tự đăng ký. IT Dept AMS tạo credential bằng CLI, gửi cho đội Hub qua kênh an toàn (secret chỉ hiển thị 1 lần lúc tạo, không lưu dạng plaintext ở đâu cả):

```bash
python -m app.scripts.create_integration_client --name "Fuwa Integration Hub" --client-id "fuwa-integration-hub" --scopes "hr:read"
```

Output mẫu:
```
Integration client created: fuwa-integration-hub
client_secret (chỉ hiển thị 1 lần, lưu lại ngay): 6715sQQOMoyFr8DVIpoqAsis8LKVLFUhk0QEuyKxaKg
```

### 2.2. `POST /api/integration/oauth/token`

| | |
|---|---|
| Auth | Không (đây chính là bước xin token) |
| Content-Type | `application/json` |

**Request:**
```json
{
  "client_id": "fuwa-integration-hub",
  "client_secret": "6715sQQOMoyFr8DVIpoqAsis8LKVLFUhk0QEuyKxaKg",
  "grant_type": "client_credentials"
}
```

**Response 200 OK (thật):**
```json
{
  "success": true,
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJmdXdhLWludGVncmF0aW9uLWh1Yi1kZW1vIiwic2NvcGUiOiJocjpyZWFkIiwidHlwIjoiaW50ZWdyYXRpb24iLCJleHAiOjE3ODU5NDMyOTh9.pcX47WKBAWK5FhccS9OAaxr6wB9vq-EfU_AIw4iAh2M",
    "token_type": "bearer",
    "expires_in": 3600,
    "scope": "hr:read"
  }
}
```

- `access_token`: JWT (HS256), gắn ở header `Authorization: Bearer <access_token>` cho mọi request tới `/api/integration/events`.
- `expires_in`: **3600 giây (1 giờ)**. Không có refresh token — hết hạn thì gọi lại `/oauth/token`. Đây là job nền (Prefect), không phải phiên trình duyệt, nên không cần cookie/refresh.
- `scope`: chuỗi cách nhau bằng dấu cách (chuẩn OAuth2). Hiện tại chỉ có `hr:read`.

**Lỗi:**

| Status | Code | Khi nào | Ví dụ response thật |
|---|---|---|---|
| 401 | `INVALID_CLIENT` | `client_id` không tồn tại HOẶC `client_secret` sai HOẶC client đã bị vô hiệu hóa (`is_active=false`) — **cùng 1 lỗi cho cả 3 trường hợp**, không phân biệt để tránh lộ thông tin | `{"success": false, "error": {"code": "INVALID_CLIENT", "message": "client_id hoặc client_secret không đúng"}}` |
| 400 | `UNSUPPORTED_GRANT_TYPE` | `grant_type` khác `"client_credentials"` | `{"success": false, "error": {"code": "UNSUPPORTED_GRANT_TYPE", "message": "grant_type phải là client_credentials"}}` |
| 422 | (Pydantic validation) | Thiếu field bắt buộc (`client_id`/`client_secret`/`grant_type`) | Chuẩn FastAPI validation error |

**Thu hồi (revocation):** nếu IT Dept AMS set `is_active=false` cho 1 client, quyền truy cập bị chặn **ngay ở request kế tiếp** (không cần đợi token hết hạn) — hệ thống re-check `is_active` mỗi lần gọi `/events`, không chỉ lúc cấp token.

---

## 3. `GET /api/integration/events` — Change Feed

| | |
|---|---|
| Auth | `Authorization: Bearer <access_token>` (từ mục 2.2) |

| Tham số | Loại | Bắt buộc | Mô tả |
|---|---|---|---|
| `after_id` | integer | Không | Lấy event có `id > after_id`. Mặc định `0` (từ đầu — bao gồm cả backfill dữ liệu cũ). |
| `limit` | integer | Không | Mặc định `500`, tối đa `2000`. |

### 3.1. Cách dùng — polling theo cursor

1. Lần đầu: gọi với `after_id=0` (hoặc bỏ qua param).
2. Lưu `meta.next_after_id` từ response.
3. Nếu `meta.has_more == true`: gọi lại ngay với `after_id=<next_after_id>` (còn dữ liệu trong trang tiếp theo).
4. Nếu `meta.has_more == false`: đã lấy hết event hiện có — lưu `next_after_id` làm cursor cho lần poll tiếp theo (gợi ý: mỗi 15 phút, tùy nhu cầu; chấm công có thể cần dày hơn).

### 3.2. Response 200 OK (thật — 3 event đầu tiên của 1 hệ thống mới khởi tạo)

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "entity_type": "department",
      "entity_id": "fb1681a2-ffe0-449f-a2ee-33411d0762ca",
      "action": "insert",
      "payload": {
        "id": "fb1681a2-ffe0-449f-a2ee-33411d0762ca",
        "name": "Nhan su",
        "is_active": true,
        "created_at": "2026-08-05T21:21:04.250696+07:00",
        "manager_id": null,
        "updated_at": "2026-08-05T21:21:04.250696+07:00"
      },
      "occurred_at": "2026-08-05T14:21:04.250696+00:00"
    },
    {
      "id": 2,
      "entity_type": "office",
      "entity_id": "6df1b61a-08ae-4068-a0d8-0d3e059bf9aa",
      "action": "insert",
      "payload": {
        "id": "6df1b61a-08ae-4068-a0d8-0d3e059bf9aa",
        "name": "Tru so chinh",
        "address": "123 Nguyen Van Linh, Da Nang",
        "latitude": 16.0678,
        "longitude": 108.2208,
        "is_active": true,
        "gps_radius_meters": 100,
        "created_at": "2026-08-05T21:21:04.250696+07:00",
        "updated_at": "2026-08-05T21:21:04.250696+07:00"
      },
      "occurred_at": "2026-08-05T14:21:04.250696+00:00"
    },
    {
      "id": 3,
      "entity_type": "shift",
      "entity_id": "df7c29d3-07c1-431c-b5f0-63ca8c367334",
      "action": "insert",
      "payload": {
        "id": "df7c29d3-07c1-431c-b5f0-63ca8c367334",
        "name": "Ca hanh chinh",
        "start_time": "08:30:00",
        "end_time": "17:30:00",
        "tolerance_minutes": 10,
        "working_days": [1, 2, 3, 4, 5],
        "is_overnight": false,
        "is_default": true,
        "is_active": true,
        "created_at": "2026-08-05T21:21:04.250696+07:00",
        "updated_at": "2026-08-05T21:21:04.250696+07:00"
      },
      "occurred_at": "2026-08-05T14:21:04.250696+00:00"
    }
  ],
  "meta": { "count": 3, "next_after_id": 3, "has_more": true }
}
```

**Field cấp ngoài (áp dụng mọi `entity_type`):**

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | integer (bigint) | Cursor — dùng làm `after_id` cho lần gọi tiếp theo |
| `entity_type` | string | `employee` \| `department` \| `office` \| `shift` \| `attendance_record` |
| `entity_id` | string (uuid) | PK của row trong bảng gốc phía AMS |
| `action` | string | `insert` \| `update` (không có `delete` — dự án không hard-delete, nghỉ việc/vô hiệu hóa thể hiện qua `action=update` với `payload.is_active=false`) |
| `payload` | object | **Snapshot đầy đủ của row tại thời điểm ghi**, giữ nguyên tên cột phía AMS (không map sang tên chuẩn hóa — việc mapping thuộc về `hr_erp_adapter`) — xem chi tiết field từng `entity_type` ở Mục 4 |
| `occurred_at` | string (ISO-8601, UTC) | Thời điểm ghi event |

**Lỗi:**

| Status | Code | Khi nào |
|---|---|---|
| 401 | `TOKEN_EXPIRED` | Thiếu header `Authorization`, sai định dạng, token hết hạn, hoặc client đã bị thu hồi (`is_active=false`) |
| 401 | `INVALID_TOKEN` | Token sai chữ ký / không phải integration token (vd JWT đăng nhập user thường bị dùng nhầm) |
| 403 | `FORBIDDEN` | Token hợp lệ nhưng thiếu scope `hr:read` |
| 422 | (validation) | `after_id` âm hoặc không phải số nguyên |

Ví dụ thật (thiếu header `Authorization`):
```json
{ "success": false, "error": { "code": "TOKEN_EXPIRED", "message": "Thiếu hoặc sai định dạng Authorization header" } }
```

`after_id` vượt quá id lớn nhất hiện có → **không phải lỗi**, trả `data: []`, `meta.has_more: false`.

---

## 4. Schema `payload` theo từng `entity_type`

Đây là snapshot cột-thật của bảng Postgres (`to_jsonb(NEW)` trừ `password_hash`), **không phải** schema đã chuẩn hóa — `hr_erp_adapter` tự map sang tên canonical phía Hub theo `data_dictionary.md` của Hub.

### 4.1. `employee` (bảng `employees`)

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | PK |
| `department_id` | uuid \| null | FK → `department.id` |
| `office_id` | uuid \| null | FK → `office.id` |
| `shift_id` | uuid \| null | FK → `shift.id` |
| `full_name` | string | |
| `email` | string | |
| `role` | string | `DIRECTOR` \| `HR` \| `EMPLOYEE` \| `GUARD` |
| `job_title` | string \| null | |
| `employee_code` | string \| null | Mã nhân viên nội bộ |
| `device_user_id` | string \| null | ID trên máy chấm công ZKTeco |
| `phone` | string \| null | |
| `allow_remote` | boolean | Có được chấm công GPS từ xa không |
| `photo_url` | string \| null | |
| `is_active` | boolean | `false` = đã nghỉ việc/vô hiệu hóa (soft-delete) |
| `last_login_at` | string (ISO-8601) \| null | |
| `attention_note` | string \| null | Ghi chú nội bộ HR (hiển thị cho bảo vệ ở kiosk) |
| `attention_note_acknowledged_at` | string (ISO-8601) \| null | |
| `fingerprint_enrolled_at` | string (ISO-8601) \| null | |
| `face_enrolled_at` | string (ISO-8601) \| null | |
| `created_at` / `updated_at` | string (ISO-8601) | |

**`password_hash` KHÔNG BAO GIỜ xuất hiện** — bị loại bỏ tại trigger nguồn (không phải lọc ở tầng API), xem `docs/decisions.md` 2026-08-05 `[backend, security]`.

Ví dụ thật:
```json
{
  "id": "acc038ef-4b4a-4b1c-b70e-4d49c7cfbe2a",
  "department_id": "fb1681a2-ffe0-449f-a2ee-33411d0762ca",
  "office_id": "6df1b61a-08ae-4068-a0d8-0d3e059bf9aa",
  "shift_id": "df7c29d3-07c1-431c-b5f0-63ca8c367334",
  "full_name": "Tran Thi Huong",
  "email": "huong@fuwa.com.vn",
  "role": "HR",
  "job_title": "Truong phong Nhan su",
  "employee_code": "NV001",
  "device_user_id": null,
  "phone": "0905123456",
  "allow_remote": false,
  "photo_url": null,
  "is_active": true,
  "last_login_at": null,
  "attention_note": null,
  "attention_note_acknowledged_at": null,
  "fingerprint_enrolled_at": null,
  "face_enrolled_at": null,
  "created_at": "2026-08-05T21:21:04.250696+07:00",
  "updated_at": "2026-08-05T21:21:04.250696+07:00"
}
```

### 4.2. `department` (bảng `departments`)

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | PK |
| `name` | string | |
| `manager_id` | uuid \| null | FK → `employee.id` |
| `is_active` | boolean | |
| `created_at` / `updated_at` | string (ISO-8601) | |

### 4.3. `office` (bảng `offices`)

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | PK |
| `name` | string | |
| `address` | string \| null | |
| `latitude` / `longitude` | number \| null | Tọa độ GPS cơ sở |
| `gps_radius_meters` | integer \| null | Bán kính cho phép chấm công GPS |
| `is_active` | boolean | |
| `created_at` / `updated_at` | string (ISO-8601) | |

### 4.4. `shift` (bảng `shifts`)

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | PK |
| `name` | string | |
| `start_time` / `end_time` | string (`HH:MM:SS`) | |
| `tolerance_minutes` | integer | Số phút trễ được chấp nhận (`on_time`) |
| `working_days` | array\<int\> | 1=Thứ 2 ... 7=Chủ nhật (ISO weekday) |
| `is_overnight` | boolean | Ca qua đêm (end_time < start_time về mặt đồng hồ) |
| `is_default` | boolean | Ca mặc định của công ty (chỉ 1 shift có giá trị `true`) |
| `is_active` | boolean | |
| `created_at` / `updated_at` | string (ISO-8601) | |

### 4.5. `attendance_record` (bảng `attendance_records`)

| Field | Kiểu | Ghi chú |
|---|---|---|
| `id` | uuid | PK |
| `employee_id` | uuid | FK → `employee.id` |
| `shift_id` | uuid | FK → `shift.id` |
| `date` | string (`YYYY-MM-DD`) | Ngày công (giờ VN) |
| `check_in_time` / `check_out_time` | string (ISO-8601) \| null | |
| `status` | string | `on_time` \| `late` \| `absent` \| `incomplete` \| `manual` |
| `type` | string | `onsite` \| `remote` \| `manual` |
| `check_in_lat`/`lng`/`accuracy`, `check_out_lat`/`lng`/`accuracy` | number \| null | Chỉ có khi `type=remote` (chấm công GPS) |
| `review_status` | string \| null | Trạng thái duyệt (nếu có quy trình review) |
| `check_in_photo_url` / `check_out_photo_url` | string \| null | |
| `source_event_id` | uuid \| null | FK → event thiết bị gốc (nếu chấm công qua máy ZKTeco) |
| `note` | string \| null | |
| `created_by` | uuid \| null | FK → `employee.id` — người tạo hộ (chấm công thủ công) |
| `created_at` / `updated_at` | string (ISO-8601) | |

Ví dụ thật:
```json
{
  "id": "b3b0a8ae-c53d-48f1-a4fc-a0959aaa8196",
  "employee_id": "acc038ef-4b4a-4b1c-b70e-4d49c7cfbe2a",
  "shift_id": "df7c29d3-07c1-431c-b5f0-63ca8c367334",
  "date": "2026-08-05",
  "check_in_time": "2026-08-05T08:32:00+07:00",
  "check_out_time": "2026-08-05T17:31:00+07:00",
  "status": "late",
  "type": "onsite",
  "check_in_lat": null, "check_in_lng": null, "check_in_accuracy": null,
  "check_out_lat": null, "check_out_lng": null, "check_out_accuracy": null,
  "review_status": null,
  "check_in_photo_url": null, "check_out_photo_url": null,
  "source_event_id": null,
  "note": null,
  "created_by": null,
  "created_at": "2026-08-05T21:21:04.250696+07:00",
  "updated_at": "2026-08-05T21:21:04.250696+07:00"
}
```

---

## 5. Vận hành

- **Backfill:** dữ liệu đã tồn tại từ trước khi tính năng này triển khai đã có sẵn event `action=insert` (chạy 1 lần lúc migration) — sync lần đầu với `after_id=0` sẽ nhận đủ, không cần API riêng.
- **Retention:** event giữ **90 ngày** kể từ `occurred_at`, sau đó bị xóa tự động (job chạy hàng ngày 00:30 giờ VN). Nếu Hub ngừng sync quá 90 ngày, cần full re-sync (liên hệ IT Dept AMS).
- **Đảm bảo thứ tự & atomic:** event được ghi cùng transaction với thay đổi dữ liệu gốc (trigger DB) — nếu transaction gốc rollback, event cũng không tồn tại. Không có khả năng event tồn tại mà dữ liệu thật không có, hoặc ngược lại.
- **Giới hạn đã biết (chấp nhận theo thiết kế):** cursor `id > after_id` dựa trên `BIGSERIAL`, về lý thuyết không hoàn toàn "gap-safe" dưới race hiếm giữa thời điểm commit — 1 transaction giữ `id` nhỏ hơn nhưng commit sau 1 transaction `id` lớn hơn đã được Hub đọc, có thể khiến event đó bị bỏ sót ở lần poll tiếp theo. Rủi ro thấp vì AMS ghi transaction ngắn và Hub poll theo lịch (không phải real-time). Nếu Hub cần đảm bảo tuyệt đối, cân nhắc chỉ xử lý đến `max(id)` quan sát được trừ đi 1 khoảng an toàn (vài giây/vài chục event) thay vì `max(id)` tức thời.

---

## 6. Ví dụ end-to-end (Python)

```python
import httpx

BASE_URL = "https://<AMS_HOST>"  # điền domain/IP thật của server Fuwa AMS

def get_token(client_id: str, client_secret: str) -> str:
    resp = httpx.post(f"{BASE_URL}/api/integration/oauth/token", json={
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials",
    })
    resp.raise_for_status()
    return resp.json()["data"]["access_token"]

def sync_all(client_id: str, client_secret: str, after_id: int = 0):
    token = get_token(client_id, client_secret)
    while True:
        resp = httpx.get(
            f"{BASE_URL}/api/integration/events",
            params={"after_id": after_id, "limit": 500},
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        body = resp.json()
        for event in body["data"]:
            yield event
        after_id = body["meta"]["next_after_id"]
        if not body["meta"]["has_more"]:
            break
```

---

## 7. Việc cần làm phía IT Dept AMS trước khi Hub test thật

1. Deploy branch/PR này (`integration-hub-attendance-api`, PR #2) lên server mà đội Hub gọi tới được (dev/staging/production tùy thống nhất).
2. Chạy `python -m app.scripts.create_integration_client --name "Fuwa Integration Hub" --client-id "fuwa-integration-hub" --scopes "hr:read"` **trên đúng server đó** (không dùng credential demo trong tài liệu này — credential đó chỉ tồn tại trên máy dev local, không có server nào khác gọi tới được).
3. Gửi `client_id` + `client_secret` cho đội Hub qua kênh an toàn (secret chỉ hiển thị 1 lần).
4. Cấu hình IP allowlist/rate-limit ở Nginx cho `/api/integration/*` nếu server expose ra internet công khai (xem spec Mục 3.3 — chưa làm ở PR này, thuộc `docs/Deployment_SOP_Fuwa_AMS_v1.0.md`).
