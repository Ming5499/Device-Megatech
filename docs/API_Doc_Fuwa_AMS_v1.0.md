**API DOCUMENTATION**

**FUWA ATTENDANCE MANAGEMENT SYSTEM**

| **Sản phẩm:**  | Fuwa Attendance Management System                      |
| -------------- | ------------------------------------------------------ |
| **Phiên bản:** | v1.0                                                   |
| **Base URL:**  | https://{your-domain}/api                              |
| **Format:**    | JSON (application/json) - trừ ADMS webhook             |
| **Auth:**      | JWT Bearer token (Authorization: Bearer &lt;token&gt;) |
| **Ngày tạo:**  | 07/2026                                                |
| **Tác giả:**   | Nguyễn Phan Anh Minh - PM & Dev Lead                   |

Đà Nẵng, tháng 7 năm 2026

# **1\. TỔNG QUAN**

## **1.1. Base URL & Versioning**

Production: <https://attendance.company.com/api>

Development: <http://localhost:8000/api>

\# Không có versioning trong URL (v1/v2) ở Phase 1.

\# Breaking changes sẽ được thông báo trước 2 tuần.

## **1.2. Authentication**

Tất cả endpoint yêu cầu JWT Bearer token trong header (trừ /auth/login và ADMS webhook):

Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...

\# Access token: hết hạn sau 15 phút

\# Refresh token: hết hạn sau 7 ngày, lưu trong HttpOnly cookie

\# Kiosk token: không hết hạn, lưu trong cookie 'fuwa_kiosk_token'

| **Loại token**        | **Lifetime**  | **Dùng cho**                                  |
| --------------------- | ------------- | --------------------------------------------- |
| **JWT Access Token**  | 15 phút       | Tất cả API endpoint thông thường              |
| **JWT Refresh Token** | 7 ngày        | POST /auth/refresh - đổi access token mới     |
| **Kiosk Token**       | Không hết hạn | GET /kiosk/\* endpoint, lưu trong cookie      |
| **Device Token**      | Không hết hạn | ADMS webhook endpoint (header X-Device-Token) |

## **1.3. Response Format chuẩn**

// Success

{

"success": true,

"data": { ... },

"meta": { "total": 100, "page": 1, "per_page": 20 } // nếu có pagination

}

// Error

{

"success": false,

"error": {

"code": "VALIDATION_ERROR",

"message": "Email không hợp lệ",

"details": { "email": \["Invalid email format"\] }

}

}

## **1.4. HTTP Status Codes**

| **Code** | **Tên**       | **Ý nghĩa**                           |
| -------- | ------------- | ------------------------------------- |
| **200**  | OK            | Request thành công                    |
| **201**  | Created       | Resource mới được tạo thành công      |
| **400**  | Bad Request   | Request body hoặc params không hợp lệ |
| **401**  | Unauthorized  | Thiếu token hoặc token hết hạn        |
| **403**  | Forbidden     | Token hợp lệ nhưng không đủ quyền     |
| **404**  | Not Found     | Resource không tồn tại                |
| **409**  | Conflict      | Duplicate - vi phạm UNIQUE constraint |
| **422**  | Unprocessable | Pydantic validation error             |
| **500**  | Server Error  | Lỗi nội bộ server - kiểm tra logs     |

## **1.5. Phân quyền theo Role**

| **Resource**                | **DIRECTOR** | **HR** | **EMPLOYEE** | **GUARD** | **Ghi chú**                  |
| --------------------------- | ------------ | ------ | ------------ | --------- | ---------------------------- |
| Dashboard                   | ✅           | ✅     | ❌           | ❌        |                              |
| Chấm công - xem tất cả      | ✅           | ✅     | ❌           | ❌        |                              |
| Chấm công - xem của chính mình | ✅        | ✅     | ✅           | ✅        | EMPLOYEE/GUARD tự động filter emp_id=chính mình, không xem được người khác (thêm 2026-07-18) |
| Chấm công remote            | ✅           | ✅     | ✅           | ❌        | NV phải có allow_remote=true |
| Thêm/sửa chấm công thủ công | ✅           | ✅     | ❌           | ❌        |                              |
| Quản lý nhân viên           | ✅           | ✅     | ❌           | ❌        |                              |
| Xóa nhân viên               | ✅           | ❌     | ❌           | ❌        | Soft delete                  |
| Quản lý thiết bị            | ✅           | ✅     | ❌           | ❌        |                              |
| Cài đặt hệ thống            | ✅           | ❌     | ❌           | ❌        |                              |
| Kiosk screen                | ❌           | ❌     | ❌           | ✅        | Dùng kiosk_token             |
| Báo cáo & xuất Excel        | ✅           | ✅     | ❌           | ❌        |                              |

# **2\. AUTHENTICATION**

## **2.1. Đăng nhập**

| **POST** | **/api/auth/login** |
| -------- | ------------------- |

| Đăng nhập bằng email và mật khẩu. Trả về JWT access token và set refresh token cookie. | **Auth: Không yêu cầu** |
| -------------------------------------------------------------------------------------- | ----------------------- |

**Request body (JSON):**

{

"email": "<hr@company.com>",

"password": "your_password"

}

**Response 200 OK:**

{

"success": true,

"data": {

"access_token": "eyJhbGc...",

"token_type": "bearer",

"expires_in": 900,

"user": {

"id": "uuid",

"full_name": "Trần Thị Hương",

"email": "<hr@company.com>",

"role": "HR"

}

}

}

// Set-Cookie: fuwa_refresh=&lt;token&gt;; HttpOnly; SameSite=Strict; Max-Age=604800

| **Code** | **Khi nào**             | **Response body**                                                                                   |
| -------- | ----------------------- | --------------------------------------------------------------------------------------------------- |
| **401**  | Email hoặc mật khẩu sai | {"success":false,"error":{"code":"INVALID_CREDENTIALS","message":"Email hoặc mật khẩu không đúng"}} |

## **2.2. Làm mới Access Token**

| **POST** | **/api/auth/refresh** |
| -------- | --------------------- |

| Dùng refresh token (cookie) để lấy access token mới. Gọi khi nhận được 401 Unauthorized. | **Auth: Refresh token cookie (tự động)** |
| ---------------------------------------------------------------------------------------- | ---------------------------------------- |

**Response 200 OK:**

{

"success": true,

"data": {

"access_token": "eyJhbGc...(mới)",

"expires_in": 900

}

}

| **Code** | **Khi nào**                          | **Response body**                                  |
| -------- | ------------------------------------ | -------------------------------------------------- |
| **401**  | Refresh token hết hạn hoặc đã revoke | {"success":false,"error":{"code":"TOKEN_EXPIRED"}} |

## **2.3. Đăng xuất**

| **POST** | **/api/auth/logout** |
| -------- | -------------------- |

| Revoke access token hiện tại và xóa refresh token cookie. | **Auth: JWT Access Token** |
| --------------------------------------------------------- | -------------------------- |

**Response 200 OK:**

{"success":true,"data":{"message":"Đăng xuất thành công"}}

## **2.4. Tạo Kiosk Token**

| **POST** | **/api/auth/kiosk-token** |
| -------- | ------------------------- |

| Tạo token đặc biệt cho màn hình bảo vệ. Chỉ DIRECTOR được tạo. | **Auth: JWT - DIRECTOR only** |
| -------------------------------------------------------------- | ----------------------------- |

**Request body (JSON):**

{

"device_id": "uuid-thiết-bị",

"office_id": "uuid-cơ-sở"

}

**Response 200 OK:**

{

"success": true,

"data": {

"kiosk_token": "a1b2c3d4...",

"setup_url": "<https://domain/kiosk?t=a1b2c3d4>..."

}

}

| **Code** | **Khi nào**              | **Response body**                              |
| -------- | ------------------------ | ---------------------------------------------- |
| **403**  | Role không phải DIRECTOR | {"success":false,"error":{"code":"FORBIDDEN"}} |

## **2.5. Đổi mật khẩu cá nhân** (thêm 2026-07-18, xem decisions.md)

| **PATCH** | **/api/me/password** |
| --------- | --------------------- |

| Nhân viên tự đổi mật khẩu của chính mình. Áp dụng cho mọi role. | **Auth: JWT - mọi role** |
| ------------------------------------------------------------------ | ------------------------ |

**Request body (JSON):**

{

"current_password": "MatKhauCu@123",

"new_password": "MatKhauMoi@456"

}

**Response 200 OK:**

{"success":true,"data":{"message":"Đổi mật khẩu thành công"}}

| **Code** | **Khi nào**                    | **Response body**                             |
| -------- | ------------------------------- | ----------------------------------------------- |
| **401**  | current_password sai            | {"error":{"code":"INVALID_CREDENTIALS"}}        |

## **2.6. Reset mật khẩu nhân viên** (thêm 2026-07-18, xem decisions.md)

| **POST** | **/api/employees/{id}/reset-password** |
| -------- | ---------------------------------------- |

| HR/Director reset mật khẩu tạm cho nhân viên. Trả về mật khẩu tạm trực tiếp trong response - KHÔNG phụ thuộc SMTP đã cấu hình hay chưa. Nếu SMTP có cấu hình, hệ thống gửi thêm email cho nhân viên như bước cộng thêm. | **Auth: JWT - DIRECTOR, HR** |
| --- | --- |

**Response 200 OK:**

{

"success": true,

"data": {

"temp_password": "Xk9\#mQ2p",

"emailed": false

}

}

# **3\. DASHBOARD**

## **3.1. Tổng quan hôm nay**

| **GET** | **/api/dashboard/summary** |
| ------- | -------------------------- |

| KPI cards và danh sách chấm công hôm nay. Cache 30 giây. | **Auth: JWT - DIRECTOR, HR** |
| -------------------------------------------------------- | ---------------------------- |

**Response 200 OK:**

{

"success": true,

"data": {

"date": "2026-07-17",

"stats": {

"total_employees": 14,

"on_time": 6,

"late": 8,

"remote": 4,

"absent": 2

},

"recent_checkins": \[

{

"employee_id": "uuid",

"full_name": "Hoàng Nguyên",

"department": "IT",

"check_in_time": "2026-07-17T08:22:05+07:00",

"status": "on_time",

"type": "onsite"

}

\],

"shifts_today": \[

{ "name": "Ca hành chính", "start": "08:30", "end": "17:30", "count": 8 }

\],

"by_department": \[

{ "department": "IT", "count": 4 }

\]

}

}

# **4\. CHẤM CÔNG**

## **4.1. Log chấm công theo ngày**

| **GET** | **/api/attendance/daily** |
| ------- | ------------------------- |

| Danh sách chấm công tất cả nhân viên trong 1 ngày. Hỗ trợ filter và pagination. | **Auth: JWT - DIRECTOR, HR đầy đủ; EMPLOYEE/GUARD chỉ xem của chính mình (thêm 2026-07-18)** |
| ------------------------------------------------------------------------------- | ---------------------------- |

Với role EMPLOYEE/GUARD: hệ thống tự động filter kết quả theo emp_id = chính người gọi API, bỏ qua mọi giá trị emp_id khác được truyền vào. DIRECTOR/HR xem được toàn bộ.

| **Tham số** | **Loại**      | **Bắt buộc** | **Mô tả**                                    |
| ----------- | ------------- | ------------ | -------------------------------------------- |
| date        | string (date) | Không        | Ngày cần xem (YYYY-MM-DD). Mặc định: hôm nay |
| dept_id     | uuid          | Không        | Filter theo phòng ban (chỉ áp dụng cho DIRECTOR/HR) |
| shift_id    | uuid          | Không        | Filter theo ca làm                           |
| status      | string        | Không        | on_time \| late \| absent \| incomplete      |
| page        | integer       | Không        | Trang (default: 1)                           |
| per_page    | integer       | Không        | Số bản ghi mỗi trang (default: 50, max: 200) |

**Response 200 OK:**

{

"success": true,

"data": \[

{

"id": "uuid",

"employee": { "id": "uuid", "full_name": "Trần Thị Hương", "department": "Nhân sự" },

"shift": { "name": "Ca hành chính", "start_time": "08:30" },

"date": "2026-07-17",

"check_in_time": "2026-07-17T08:32:00+07:00",

"check_out_time": "2026-07-17T18:31:00+07:00",

"status": "late",

"type": "onsite"

}

\],

"meta": { "total": 14, "page": 1, "per_page": 50 }

}

## **4.2. Lịch chấm công tháng**

| **GET** | **/api/attendance/calendar** |
| ------- | ---------------------------- |

| Grid tháng dạng {employee_id: {date: status}}. Dùng để render màn hình Lịch chấm công. | **Auth: JWT - DIRECTOR, HR đầy đủ; EMPLOYEE/GUARD chỉ xem của chính mình (thêm 2026-07-18)** |
| -------------------------------------------------------------------------------------- | ---------------------------- |

Với role EMPLOYEE/GUARD: emp_id bị ép về chính người gọi API, các filter dept_id/shift_id không áp dụng.

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**                 |
| ----------- | -------- | ------------ | ------------------------- |
| month       | integer  | **Có**       | Tháng (1-12)              |
| year        | integer  | **Có**       | Năm (VD: 2026)            |
| dept_id     | uuid     | Không        | Filter theo phòng ban     |
| shift_id    | uuid     | Không        | Filter theo ca làm        |
| emp_id      | uuid     | Không        | Filter 1 nhân viên cụ thể |

**Response 200 OK:**

{

"success": true,

"data": {

"month": 7, "year": 2026,

"working_days": \[1,2,3,4,7,8,9,...\],

"employees": \[

{

"id": "uuid",

"full_name": "Hoàng Nguyên",

"department": "IT",

"shift": "Ca hành chính",

"calendar": {

"2026-07-01": { "id": "uuid", "status": "on_time" },

"2026-07-02": { "id": "uuid", "status": "late" },

"2026-07-03": { "id": "uuid", "status": "absent" },

"2026-07-04": { "id": "uuid", "status": "manual" }

}

}

\]

}

}

\# LƯU Ý (thêm 2026-07-18): mỗi ngày trả kèm "id" (attendance_record id) để FE gọi

\# GET /api/attendance/{id} khi user click vào ô lịch xem chi tiết (CAL-05).

## **4.2b. Chi tiết 1 bản ghi chấm công** (thêm 2026-07-18, xem decisions.md)

| **GET** | **/api/attendance/{id}** |
| ------- | -------------------------- |

| Chi tiết đầy đủ 1 bản ghi - dùng cho popup CAL-05 khi click vào ô lịch. | **Auth: JWT - DIRECTOR, HR đầy đủ; EMPLOYEE/GUARD chỉ xem record của chính mình** |
| ------------------------------------------------------------------------- | ---------------------------- |

**Response 200 OK:**

{

"success": true,

"data": {

"id": "uuid",

"employee": { "id": "uuid", "full_name": "Hoàng Nguyên" },

"shift": { "name": "Ca hành chính", "start_time": "08:30", "end_time": "17:30" },

"date": "2026-07-17",

"check_in_time": "2026-07-17T08:22:05+07:00",

"check_out_time": "2026-07-17T17:31:00+07:00",

"status": "on_time",

"type": "onsite",

"device": { "id": "uuid", "name": "ZKT-CongChinh" },

"note": null

}

}

| **Code** | **Khi nào**                                    | **Response body**              |
| -------- | ------------------------------------------------ | --------------------------------- |
| **403**  | EMPLOYEE/GUARD xem record của người khác          | {"error":{"code":"FORBIDDEN"}} |
| **404**  | Không tìm thấy                                    | {"error":{"code":"NOT_FOUND"}} |

## **4.3. Chấm công Remote (GPS)**

| **POST** | **/api/attendance/remote-checkin** |
| -------- | ---------------------------------- |

| Nhân viên tự chấm công từ xa qua GPS browser. Server validate tọa độ server-side. Dùng chung cho cả check-in và check-out (thêm 2026-07-18, xem decisions.md). | **Auth: JWT - EMPLOYEE, HR, DIRECTOR (phải có allow_remote=true)** |
| --------------------------------------------------------------------------------- | ------------------------------------------------------------------ |

Logic check-in/check-out giống hệt xử lý ATTLOG từ thiết bị: lần gọi đầu tiên trong ngày (cùng ca) tạo check_in_time; lần gọi tiếp theo trong cùng ngày/ca cập nhật check_out_time thay vì báo lỗi ALREADY_CHECKED_IN. Cả 2 lần gọi đều validate GPS.

**Request body (JSON):**

{

"latitude": 16.0678,

"longitude": 108.2208,

"accuracy": 12.5

}

**Response 200 OK:**

{

"success": true,

"data": {

"id": "uuid",

"status": "on_time",

"action": "check_in",

"check_in_time": "2026-07-17T08:28:00+07:00",

"check_out_time": null,

"distance_meters": 45.2,

"office": "Trụ sở chính"

}

}

\# "action" trả về "check_in" hoặc "check_out" tùy đây là lần gọi thứ mấy trong ngày (thêm 2026-07-18)

| **Code** | **Khi nào**                   | **Response body**                                                                                                                            |
| -------- | ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| **403**  | allow_remote=false            | {"error":{"code":"REMOTE_NOT_ALLOWED","message":"Tài khoản này không được phép chấm công remote"}}                                           |
| **403**  | Tọa độ ngoài bán kính         | {"error":{"code":"LOCATION_TOO_FAR","message":"Vị trí cách cơ sở 523m, giới hạn 100m","details":{"distance_meters":523,"limit_meters":100}}} |
| **409**  | Đã check-out trong ca hôm nay (gọi lần 3 trở lên) | {"error":{"code":"ALREADY_CHECKED_OUT"}}                                                                             |

## **4.4. Sửa bản ghi chấm công**

| **PATCH** | **/api/attendance/{id}** |
| --------- | ------------------------ |

| HR hoặc Director chỉnh sửa giờ vào/ra thủ công. Ghi audit log tự động. | **Auth: JWT - DIRECTOR, HR** |
| ---------------------------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả**                        |
| ----------- | ----------- | ------------ | -------------------------------- |
| id          | uuid (path) | **Có**       | ID của attendance_record cần sửa |

**Request body (JSON):**

{

"check_in_time": "2026-07-17T08:25:00+07:00",

"check_out_time": "2026-07-17T17:30:00+07:00",

"note": "Sửa giờ do máy chấm công lỗi buổi sáng"

}

**Response 200 OK:**

{

"success": true,

"data": { "id": "uuid", "status": "on_time", "note": "..." }

}

| **Code** | **Khi nào**                      | **Response body**                       |
| -------- | -------------------------------- | --------------------------------------- |
| **404**  | attendance_record không tồn tại  | {"error":{"code":"NOT_FOUND"}}          |
| **400**  | check_in_time sau check_out_time | {"error":{"code":"INVALID_TIME_RANGE"}} |

## **4.5. Thêm chấm công thủ công**

| **POST** | **/api/attendance/manual** |
| -------- | -------------------------- |

| HR thêm bản ghi chấm công thủ công khi nhân viên không chấm được qua thiết bị. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------------------------------------------ | ---------------------------- |

**Request body (JSON):**

{

"employee_id": "uuid",

"shift_id": "uuid",

"date": "2026-07-17",

"check_in_time": "2026-07-17T08:30:00+07:00",

"check_out_time": "2026-07-17T17:30:00+07:00",

"note": "Máy chấm công hỏng buổi sáng, xác nhận qua camera"

}

**Response 200 OK:**

{

"success": true,

"data": { "id": "uuid", "status": "on_time", "type": "manual" }

}

| **Code** | **Khi nào**                                       | **Response body**                     |
| -------- | ------------------------------------------------- | ------------------------------------- |
| **409**  | Đã có bản ghi trong (employee_id, shift_id, date) | {"error":{"code":"DUPLICATE_RECORD"}} |

# **5\. NHÂN VIÊN**

## **5.1. Danh sách nhân viên**

| **GET** | **/api/employees** |
| ------- | ------------------ |

| Danh sách nhân viên có filter và pagination. | **Auth: JWT - DIRECTOR, HR** |
| -------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**                              |
| ----------- | -------- | ------------ | -------------------------------------- |
| q           | string   | Không        | Tìm theo tên, email, mã nhân viên      |
| dept_id     | uuid     | Không        | Filter theo phòng ban                  |
| shift_id    | uuid     | Không        | Filter theo ca làm                     |
| role        | string   | Không        | DIRECTOR \| HR \| EMPLOYEE \| GUARD    |
| is_active   | boolean  | Không        | Mặc định true. false để xem NV đã nghỉ |
| page        | integer  | Không        | Default: 1                             |
| per_page    | integer  | Không        | Default: 50                            |

**Response 200 OK:**

{

"success": true,

"data": \[

{

"id": "uuid",

"full_name": "Trần Thị Hương",

"email": "<huong@company.com>",

"role": "HR",

"job_title": "Trưởng phòng Nhân sự",

"department": { "id": "uuid", "name": "Nhân sự" },

"office": { "id": "uuid", "name": "Trụ sở chính" },

"shift": { "id": "uuid", "name": "Ca hành chính" },

"device_user_id": "12345",

"allow_remote": false,

"is_active": true

}

\],

"meta": { "total": 14, "page": 1, "per_page": 50 }

}

## **5.2. Thêm nhân viên**

| **POST** | **/api/employees** |
| -------- | ------------------ |

| Tạo tài khoản nhân viên mới. Email sẽ nhận mật khẩu tạm (nếu SMTP được cấu hình). | **Auth: JWT - DIRECTOR, HR** |
| --------------------------------------------------------------------------------- | ---------------------------- |

**Request body (JSON):**

{

"full_name": "Lê Minh Cường",

"email": "<cuong@company.com>",

"password": "TempPass@123",

"role": "EMPLOYEE",

"job_title": "Trưởng nhóm Sales",

"department_id": "uuid",

"office_id": "uuid",

"shift_id": "uuid",

"device_user_id": "00099",

"allow_remote": false

}

**Response 200 OK:**

{"success":true,"data":{"id":"uuid","full_name":"Lê Minh Cường","email":"<cuong@company.com>"}}

| **Code** | **Khi nào**               | **Response body**                          |
| -------- | ------------------------- | ------------------------------------------ |
| **409**  | Email đã tồn tại          | {"error":{"code":"EMAIL_EXISTS"}}          |
| **409**  | device_user_id đã tồn tại | {"error":{"code":"DEVICE_USER_ID_EXISTS"}} |

## **5.3. Chi tiết nhân viên**

| **GET** | **/api/employees/{id}** |
| ------- | ----------------------- |

| Chi tiết 1 nhân viên kèm thống kê tháng hiện tại. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả**   |
| ----------- | ----------- | ------------ | ----------- |
| id          | uuid (path) | **Có**       | Employee ID |

**Response 200 OK:**

{

"success": true,

"data": {

"id": "uuid", "full_name": "...",

"monthly_stats": {

"on_time": 18, "late": 2, "absent": 0, "incomplete": 1, "total": 20

}

}

}

| **Code** | **Khi nào**    | **Response body**              |
| -------- | -------------- | ------------------------------ |
| **404**  | Không tìm thấy | {"error":{"code":"NOT_FOUND"}} |

## **5.4. Cập nhật nhân viên**

| **PATCH** | **/api/employees/{id}** |
| --------- | ----------------------- |

| Cập nhật thông tin nhân viên. Chỉ gửi các field cần thay đổi. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả**   |
| ----------- | ----------- | ------------ | ----------- |
| id          | uuid (path) | **Có**       | Employee ID |

**Request body (JSON):**

{

"shift_id": "uuid-ca-moi",

"allow_remote": true,

"device_user_id": "00100"

}

**Response 200 OK:**

{"success":true,"data":{"id":"uuid","full_name":"..."}}

| **Code** | **Khi nào**                 | **Response body**              |
| -------- | --------------------------- | ------------------------------ |
| **403**  | HR cố xóa hoặc sửa DIRECTOR | {"error":{"code":"FORBIDDEN"}} |

## **5.5. Xóa nhân viên (Soft delete)**

| **DELETE** | **/api/employees/{id}** |
| ---------- | ----------------------- |

| Vô hiệu hóa tài khoản nhân viên (is_active=false). Giữ toàn bộ lịch sử chấm công. Chỉ DIRECTOR. | **Auth: JWT - DIRECTOR only** |
| ----------------------------------------------------------------------------------------------- | ----------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả**   |
| ----------- | ----------- | ------------ | ----------- |
| id          | uuid (path) | **Có**       | Employee ID |

**Response 200 OK:**

{"success":true,"data":{"message":"Nhân viên đã được vô hiệu hóa"}}

| **Code** | **Khi nào**         | **Response body**                       |
| -------- | ------------------- | --------------------------------------- |
| **403**  | Không phải DIRECTOR | {"error":{"code":"FORBIDDEN"}}          |
| **400**  | Cố xóa chính mình   | {"error":{"code":"CANNOT_DELETE_SELF"}} |

## **5.6. Upload ảnh đại diện** (thêm 2026-07-18, xem decisions.md)

| **POST** | **/api/employees/{id}/photo** |
| -------- | ------------------------------- |

| Upload ảnh đại diện nhân viên, dùng cho kiosk screen. Backend resize ~400x400px trước khi lưu. | **Auth: JWT - DIRECTOR, HR** |
| --------------------------------------------------------------------------------------------------- | ---------------------------- |

**Request:** `multipart/form-data`, field `photo`. Giới hạn 2MB, chỉ nhận jpg/png.

**Response 200 OK:**

{"success":true,"data":{"photo_url":"/uploads/photos/uuid.jpg"}}

| **Code** | **Khi nào**            | **Response body**                                    |
| -------- | ------------------------ | ------------------------------------------------------- |
| **400**  | File > 2MB hoặc sai định dạng | {"error":{"code":"INVALID_FILE","message":"Chỉ nhận jpg/png, tối đa 2MB"}} |

# **6\. THIẾT BỊ (DEVICES)**

## **6.1. Danh sách thiết bị**

| **GET** | **/api/devices** |
| ------- | ---------------- |

| Danh sách thiết bị ZKTeco với trạng thái online/offline theo thời gian thực. | **Auth: JWT - DIRECTOR, HR** |
| ---------------------------------------------------------------------------- | ---------------------------- |

**Response 200 OK:**

{

"success": true,

"data": \[

{

"id": "uuid",

"name": "ZKT-CongChinh",

"serial_number": "ABC12345",

"ip_address": "192.168.1.100",

"office": "Trụ sở chính",

"last_online_at": "2026-07-17T08:35:00+07:00",

"status": "online",

"firmware_version": "6.60"

}

\]

}

// status: "online" nếu last_online_at < 2 phút, else "offline"

## **6.2. Thêm thiết bị mới**

| **POST** | **/api/devices** |
| -------- | ---------------- |

| Đăng ký thiết bị ZKTeco mới. Server tự sinh device_token để cấu hình ADMS. | **Auth: JWT - DIRECTOR** |
| -------------------------------------------------------------------------- | ------------------------ |

**Request body (JSON):**

{

"name": "ZKT-CongChinh",

"serial_number": "ABC12345",

"office_id": "uuid",

"ip_address": "192.168.1.100",

"port": 4370

}

**Response 200 OK:**

{

"success": true,

"data": {

"id": "uuid",

"device_token": "a1b2c3d4e5f6...",

"setup_instructions": "Cấu hình ADMS: Server=domain, Port=80, Token=a1b2c3..."

}

}

| **Code** | **Khi nào**              | **Response body**                  |
| -------- | ------------------------ | ---------------------------------- |
| **409**  | Serial number đã tồn tại | {"error":{"code":"SERIAL_EXISTS"}} |

## **6.3. Ping thiết bị**

| **POST** | **/api/devices/{id}/ping** |
| -------- | -------------------------- |

| Kiểm tra kết nối tới thiết bị. Trả về latency. | **Auth: JWT - DIRECTOR, HR** |
| ---------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả** |
| ----------- | ----------- | ------------ | --------- |
| id          | uuid (path) | **Có**       | Device ID |

**Response 200 OK:**

{

"success": true,

"data": { "reachable": true, "latency_ms": 12 }

}

| **Code** | **Khi nào**             | **Response body**                                                        |
| -------- | ----------------------- | ------------------------------------------------------------------------ |
| **503**  | Không reach được device | {"success":true,"data":{"reachable":false,"error":"Connection timeout"}} |

## **6.4. Đồng bộ nhân viên xuống thiết bị**

| **POST** | **/api/devices/{id}/sync-users** |
| -------- | -------------------------------- |

| Push danh sách nhân viên đang active xuống thiết bị qua command queue. | **Auth: JWT - DIRECTOR, HR** |
| ---------------------------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả** |
| ----------- | ----------- | ------------ | --------- |
| id          | uuid (path) | **Có**       | Device ID |

**Response 200 OK:**

{"success":true,"data":{"queued_commands":14,"message":"14 lệnh đồng bộ đã được xếp vào queue"}}

## **6.5. Đồng bộ đồng hồ thiết bị**

| **POST** | **/api/devices/{id}/sync-time** |
| -------- | ------------------------------- |

| Gửi command đồng bộ đồng hồ thiết bị theo server time. Device nhận qua heartbeat tiếp theo. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**    | **Bắt buộc** | **Mô tả** |
| ----------- | ----------- | ------------ | --------- |
| id          | uuid (path) | **Có**       | Device ID |

**Response 200 OK:**

{"success":true,"data":{"command_id":42,"server_time":"2026-07-17T08:30:00+07:00"}}

## **6.6. Event log của thiết bị**

| **GET** | **/api/devices/{id}/events** |
| ------- | ---------------------------- |

| Raw event log từ thiết bị để debug. Hiển thị cả processed và unprocessed. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------------------------------------- | ---------------------------- |

| **Tham số** | **Loại**      | **Bắt buộc** | **Mô tả**                    |
| ----------- | ------------- | ------------ | ---------------------------- |
| id          | uuid (path)   | **Có**       | Device ID                    |
| from        | string (date) | Không        | Từ ngày (YYYY-MM-DD)         |
| to          | string (date) | Không        | Đến ngày                     |
| processed   | boolean       | Không        | Filter theo processed status |
| page        | integer       | Không        | Default: 1                   |

**Response 200 OK:**

{

"success": true,

"data": \[

{

"id": "uuid",

"device_user_id": "12345",

"employee_name": "Trần Thị Hương",

"event_type": "checkin",

"event_time": "2026-07-17T08:32:00+07:00",

"verify_mode": "face",

"processed": true

}

\]

}

# **7\. BÁO CÁO**

## **7.1. Tổng hợp tháng**

| **GET** | **/api/reports/monthly** |
| ------- | ------------------------ |

| Tổng hợp chấm công theo kỳ. Cache 300 giây. Dữ liệu để render màn hình Báo cáo. Hỗ trợ kỳ tùy chỉnh (RPT-04, thêm 2026-07-18). | **Auth: JWT - DIRECTOR, HR** |
| ---------------------------------------------------------------------------------- | ---------------------------- |

Truyền `month`+`year` HOẶC `start_date`+`end_date` (không truyền cả 2 cặp cùng lúc). `month`/`year` là shortcut tương đương start_date=đầu tháng, end_date=cuối tháng.

| **Tham số**  | **Loại**      | **Bắt buộc**            | **Mô tả**                                |
| ------------ | ------------- | ------------------------ | ------------------------------------------ |
| month        | integer       | Có (nếu không dùng start/end) | Tháng (1-12)                          |
| year         | integer       | Có (nếu không dùng start/end) | Năm                                   |
| start_date   | string (date) | Có (nếu không dùng month/year) | Ngày bắt đầu kỳ (YYYY-MM-DD)         |
| end_date     | string (date) | Có (nếu không dùng month/year) | Ngày kết thúc kỳ (YYYY-MM-DD)        |
| dept_id      | uuid          | Không                    | Filter theo phòng ban                    |
| emp_id       | uuid          | Không                    | Filter 1 nhân viên                       |

**Response 200 OK:**

{

"success": true,

"data": {

"period": "07/2026 (01/07 - 31/07)",

"records": \[

{

"employee": { "id": "uuid", "full_name": "Hoàng Nguyên" },

"department": "IT",

"shift": "Ca hành chính",

"on_time": 22, "late": 0, "absent": 0, "incomplete": 0,

"total_working_days": 22

}

\]

}

}

## **7.2. Xuất Excel**

| **GET** | **/api/reports/monthly/export** |
| ------- | ------------------------------- |

| Xuất báo cáo ra file .xlsx. Trả về file download trực tiếp. Cùng logic kỳ với 7.1 - dùng start_date=end_date=1 ngày cụ thể để xuất Excel theo ngày (LOG-06, thêm 2026-07-18), không cần endpoint riêng. | **Auth: JWT - DIRECTOR, HR** |
| ----------------------------------------------------------------- | ---------------------------- |

| **Tham số**  | **Loại**      | **Bắt buộc**                    | **Mô tả**                     |
| ------------ | ------------- | --------------------------------- | -------------------------------- |
| month        | integer       | Có (nếu không dùng start/end)     | Tháng (1-12)                     |
| year         | integer       | Có (nếu không dùng start/end)     | Năm                               |
| start_date   | string (date) | Có (nếu không dùng month/year)    | Ngày bắt đầu kỳ (YYYY-MM-DD)      |
| end_date     | string (date) | Có (nếu không dùng month/year)    | Ngày kết thúc kỳ (= start_date để xuất 1 ngày) |
| dept_id      | uuid          | Không                              | Filter theo phòng ban            |

**Response 200 OK:**

\# Response headers:

Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet

Content-Disposition: attachment; filename="cham_cong_07_2026.xlsx"

\# Body: binary xlsx file

# **8\. CÀI ĐẶT**

## **8.1. Xem cài đặt hệ thống**

| **GET** | **/api/settings** |
| ------- | ----------------- |

| Lấy thông tin cài đặt hiện tại của công ty. | **Auth: JWT - DIRECTOR, HR** |
| ------------------------------------------- | ---------------------------- |

**Response 200 OK:**

{

"success": true,

"data": {

"company_name": "Công ty CP Fuwa",

"address": "Đà Nẵng",

"timezone": "Asia/Ho_Chi_Minh",

"gps_radius_meters": 100,

"default_start_time": "08:30",

"default_end_time": "17:30",

"default_tolerance_minutes": 10,

"default_work_days": \[1,2,3,4,5\]

}

}

## **8.2. Cập nhật cài đặt**

| **PATCH** | **/api/settings** |
| --------- | ----------------- |

| Cập nhật cài đặt công ty. Chỉ DIRECTOR. Chỉ gửi field cần thay đổi. | **Auth: JWT - DIRECTOR only** |
| ------------------------------------------------------------------- | ----------------------------- |

**Request body (JSON):**

{

"company_name": "Công ty CP Fuwa 2026",

"gps_radius_meters": 150

}

**Response 200 OK:**

{"success":true,"data":{"message":"Cài đặt đã được cập nhật"}}

| **Code** | **Khi nào**         | **Response body**              |
| -------- | ------------------- | ------------------------------ |
| **403**  | Không phải DIRECTOR | {"error":{"code":"FORBIDDEN"}} |

## **8.3. Upload logo công ty** (thêm 2026-07-18, xem decisions.md)

| **POST** | **/api/settings/logo** |
| -------- | ------------------------- |

| Upload logo hiển thị trên sidebar và kiosk. Backend resize ~400x400px trước khi lưu. | **Auth: JWT - DIRECTOR only** |
| -------------------------------------------------------------------------------------- | ----------------------------- |

**Request:** `multipart/form-data`, field `logo`. Giới hạn 2MB, chỉ nhận jpg/png.

**Response 200 OK:**

{"success":true,"data":{"logo_url":"/uploads/logo.png"}}

| **Code** | **Khi nào**                    | **Response body**                                                              |
| -------- | -------------------------------- | ---------------------------------------------------------------------------------- |
| **403**  | Không phải DIRECTOR              | {"error":{"code":"FORBIDDEN"}}                                                     |
| **400**  | File > 2MB hoặc sai định dạng    | {"error":{"code":"INVALID_FILE","message":"Chỉ nhận jpg/png, tối đa 2MB"}}          |

# **9\. KIOSK (MÀN HÌNH BẢO VỆ)**

Kiosk endpoints dùng kiosk_token trong cookie 'fuwa_kiosk_token', KHÔNG dùng JWT thông thường. Scope giới hạn chỉ đọc - bảo vệ không thể truy cập dữ liệu khác.

## **9.1. Event check-in gần nhất**

| **GET** | **/api/kiosk/recent-events** |
| ------- | ---------------------------- |

| 20 sự kiện check-in gần nhất. Frontend poll endpoint này mỗi 5 giây. | **Auth: Kiosk Token (cookie)** |
| -------------------------------------------------------------------- | ------------------------------ |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**                              |
| ----------- | -------- | ------------ | -------------------------------------- |
| limit       | integer  | Không        | Số event trả về (default: 20, max: 50) |

**Response 200 OK:**

{

"success": true,

"data": \[

{

"employee_name": "Trần Thị Hương",

"photo_url": "/uploads/photos/huong.jpg",

"department": "Nhân sự",

"check_in_time": "2026-07-17T08:32:00+07:00",

"status": "late",

"status_label": "Muộn",

"verify_mode": "face"

}

\],

"server_time": "2026-07-17T09:00:05+07:00"

}

| **Code** | **Khi nào**              | **Response body**                        |
| -------- | ------------------------ | ---------------------------------------- |
| **401**  | Kiosk token không hợp lệ | {"error":{"code":"INVALID_KIOSK_TOKEN"}} |

## **9.2. Đăng ký khách vãng lai**

**Sửa 2026-07-18 (xem decisions.md gap #2): tách khỏi luồng chấm công nhân viên - endpoint này CHỈ dùng cho khách không phải nhân viên, ghi vào bảng `visitor_logs`, KHÔNG tạo attendance_record.**

| **POST** | **/api/kiosk/visitor-log** |
| -------- | --------------------------- |

| Bảo vệ đăng ký khách vãng lai (không phải nhân viên công ty). | **Auth: Kiosk Token (cookie)** |
| ---------------------------------------------------------------------- | ------------------------------ |

**Request body (JSON):**

{

"visitor_name": "Nguyễn Văn Khách",

"id_number": "079204000085",

"vehicle_plate": "43A-12345",

"purpose": "Giao hàng"

}

**Response 200 OK:**

{"success":true,"data":{"id":"uuid","logged_at":"2026-07-17T09:00:00+07:00"}}

## **9.3. Chấm công thủ công cho NV quên thẻ** (thêm 2026-07-18, xem decisions.md gap #2)

| **POST** | **/api/kiosk/manual-attendance** |
| -------- | ----------------------------------- |

| Bảo vệ chọn 1 nhân viên có sẵn trong hệ thống (quên thẻ/vân tay lỗi) và tạo attendance_record type=manual thay họ. Xác thực bằng kiosk_token, không phải JWT. | **Auth: Kiosk Token (cookie)** |
| ---------------------------------------------------------------------- | ------------------------------ |

**Request body (JSON):**

{

"employee_id": "uuid",

"action": "check_in"

}

\# action: "check_in" hoặc "check_out"

**Response 200 OK:**

{"success":true,"data":{"id":"uuid","status":"on_time","type":"manual"}}

| **Code** | **Khi nào**                | **Response body**                    |
| -------- | ----------------------------- | ---------------------------------------- |
| **404**  | employee_id không tồn tại/không active | {"error":{"code":"NOT_FOUND"}}  |

# **10\. ADMS WEBHOOK (ZKTeco → Server)**

Các endpoint này tuân theo giao thức ADMS của ZKTeco. Response KHÔNG phải JSON mà là plain text. Device token xác thực qua query param hoặc tự động theo serial number đã đăng ký.

## **10.1. Device Handshake**

| **GET** | **/iclock/cdata** |
| ------- | ----------------- |

| ZKTeco device gọi khi khởi động để handshake và lấy cấu hình sync. Trả về plain text. | **Auth: Serial number (query param SN)** |
| ------------------------------------------------------------------------------------- | ---------------------------------------- |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**              |
| ----------- | -------- | ------------ | ---------------------- |
| SN          | string   | **Có**       | Serial number thiết bị |
| options     | string   | Không        | Luôn là 'all'          |
| pushver     | string   | Không        | Push SDK version (2.2) |

**Response 200 OK:**

\# Content-Type: text/plain (KHÔNG phải JSON)

GET OPTION FROM: ABC12345

ATTLOGStamp=1721145600

OPERLOGStamp=9999

ErrorDelay=30

Delay=10

TransInterval=1

TransFlag=TransData AttLog

TimeZone=7

Realtime=1

Encrypt=None

## **10.2. Nhận Attendance Data**

| **POST** | **/iclock/cdata** |
| -------- | ----------------- |

| Device push attendance log (ATTLOG) lên server. Format plain text tab-separated. | **Auth: Serial number (query param SN)** |
| -------------------------------------------------------------------------------- | ---------------------------------------- |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**             |
| ----------- | -------- | ------------ | --------------------- |
| SN          | string   | **Có**       | Serial number         |
| table       | string   | **Có**       | Luôn là 'ATTLOG'      |
| Stamp       | integer  | Không        | Timestamp mốc đồng bộ |

**Request body (JSON):**

\# Content-Type: text/plain

ATTLOG

12345 2026-07-17 08:22:05 0 15 0 0

12346 2026-07-17 08:23:11 0 1 0 0

\# Format: USER_ID TAB DATETIME TAB STATUS TAB VERIFY TAB RESERVED TAB WORKCODE

\# STATUS: 0=checkin, 1=checkout

\# VERIFY: 1=fingerprint, 15=face

**Response 200 OK:**

\# Content-Type: text/plain

OK: 2

\# Số bản ghi đã nhận thành công

## **10.3. Heartbeat & Command**

| **GET** | **/iclock/getrequest** |
| ------- | ---------------------- |

| Device gọi mỗi 10 giây để báo hiệu còn hoạt động và nhận command từ server. | **Auth: Serial number (query param SN)** |
| --------------------------------------------------------------------------- | ---------------------------------------- |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**     |
| ----------- | -------- | ------------ | ------------- |
| SN          | string   | **Có**       | Serial number |

**Response 200 OK:**

\# Không có command đang chờ:

OK

\# Có command đang chờ:

C:42:DATE TIME:2026-07-17 09:00:00

\# Format: C:&lt;CommandID&gt;:&lt;CommandText&gt;

## **10.4. Kết quả thực thi Command**

| **POST** | **/iclock/devicecmd** |
| -------- | --------------------- |

| Device báo kết quả thực thi command mà server đã gửi qua heartbeat. | **Auth: Serial number (query param SN)** |
| ------------------------------------------------------------------- | ---------------------------------------- |

| **Tham số** | **Loại** | **Bắt buộc** | **Mô tả**     |
| ----------- | -------- | ------------ | ------------- |
| SN          | string   | **Có**       | Serial number |

**Request body (JSON):**

\# Content-Type: application/x-www-form-urlencoded

ID=42&Return=0&CMD=DATE TIME:2026-07-17 09:00:00

\# ID: CommandID từ server

\# Return: 0=thành công, khác 0=lỗi

**Response 200 OK:**

OK

# **11\. PHỤ LỤC**

## **11.1. Error Codes**

| **Error Code**        | **Ý nghĩa**                                      |
| --------------------- | ------------------------------------------------ |
| INVALID_CREDENTIALS   | Email hoặc mật khẩu sai                          |
| TOKEN_EXPIRED         | JWT token đã hết hạn - cần refresh               |
| TOKEN_REVOKED         | Token đã bị revoke (logout)                      |
| FORBIDDEN             | Token hợp lệ nhưng role không đủ quyền           |
| NOT_FOUND             | Resource không tồn tại hoặc đã bị xóa            |
| VALIDATION_ERROR      | Request body không đúng format Pydantic          |
| EMAIL_EXISTS          | Email đã được dùng bởi nhân viên khác            |
| DEVICE_USER_ID_EXISTS | device_user_id đã được gán cho nhân viên khác    |
| DUPLICATE_RECORD      | Bản ghi attendance đã tồn tại (UNIQUE violation) |
| ALREADY_CHECKED_OUT   | Đã check-in và check-out trong ca hôm nay, gọi thêm lần nữa (sửa 2026-07-18, thay ALREADY_CHECKED_IN) |
| REMOTE_NOT_ALLOWED    | Tài khoản không được phép chấm công remote       |
| LOCATION_TOO_FAR      | Tọa độ GPS vượt bán kính cho phép                |
| INVALID_TIME_RANGE    | check_in_time sau check_out_time                 |
| CANNOT_DELETE_SELF    | Không thể xóa tài khoản đang đăng nhập           |
| INVALID_KIOSK_TOKEN   | Kiosk token không hợp lệ hoặc đã revoke          |
| INVALID_FILE          | File upload sai định dạng hoặc vượt 2MB (thêm 2026-07-18) |

## **11.2. Hướng dẫn Frontend xử lý Token**

// Axios interceptor - tự động refresh token khi nhận 401

axiosInstance.interceptors.response.use(

(response) => response,

async (error) => {

if (error.response?.status === 401 && !error.config.\_retry) {

error.config.\_retry = true;

try {

const { data } = await axios.post('/api/auth/refresh');

const newToken = data.data.access_token;

localStorage.setItem('access_token', newToken);

error.config.headers.Authorization = \`Bearer \${newToken}\`;

return axiosInstance(error.config);

} catch {

// Refresh failed → redirect to login

window.location.href = '/login';

}

}

return Promise.reject(error);

}

);

## **11.3. Kiosk Polling Implementation**

// Kiosk screen - poll every 5 seconds

function KioskScreen() {

const \[events, setEvents\] = useState(\[\]);

useEffect(() => {

const fetchEvents = async () => {

const res = await fetch('/api/kiosk/recent-events', {

credentials: 'include' // gửi cookie kiosk_token

});

const data = await res.json();

if (data.success) setEvents(data.data);

};

fetchEvents();

const interval = setInterval(fetchEvents, 5000);

return () => clearInterval(interval);

}, \[\]);

}