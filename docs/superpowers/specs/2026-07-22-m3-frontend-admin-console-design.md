# M3-Frontend — Admin Console Design

**Ngày:** 2026-07-22
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M1 (auth/RBAC/CRUD nền tảng), M2 (quản lý thiết bị + tích hợp ZKTeco), và M3-backend (dashboard/lịch/log chấm công + audit log) đã hoàn thành, merge vào `master`. Chưa có frontend nào trong repo — root chỉ có `backend/`, `docker-compose.yml`, `docs/`.

Mục tiêu: xây React admin console (DIRECTOR/HR) cho toàn bộ API đã có (M1+M2+M3), dựa trên design system và prototype JSX đã có sẵn trong `docs/FUWA Design System/` và `docs/design_handoff_cham_cong/`.

**Ngoài scope của spec này:**
- Trải nghiệm EMPLOYEE self-service (đăng nhập + xem chấm công của chính mình) — API đã hỗ trợ (tự động scope theo `emp_id`), nhưng chưa có màn hình thiết kế riêng. Để dành spec sau.
- Đóng gói Docker + wiring Nginx reverse-proxy — build/test bằng Vite dev server trước, việc dockerize là task riêng sau khi app hoàn chỉnh.
- Màn hình Kiosk (GUARD), Reports/Excel export, các sub-tab Device Health/Sync Center/Firmware/License — chưa có API tương ứng (M4), không build UI chết.

## 1. Tech stack & cấu trúc project

React 18 + Vite + **Tailwind CSS**. Zustand chỉ dùng cho session/auth state (không dùng cho server state). React Router v6. Axios. Không thêm TanStack Query (dùng Axios + custom hooks đơn giản). Không dùng Recharts trong spec này — không có chart thực sự nào trong scope (Dashboard chỉ gồm KPI card/table/progress bar); Recharts để dành khi M4 làm Reports có chart thật.

Tailwind config mở rộng theo token của FUWA Design System (`docs/FUWA Design System/tokens/{colors,typography,spacing,effects}.css`) — màu `--color-primary` (#2E7D32), `--color-warning` (#F9A825), radius 10px (input/button) / 12-14px (card) / pill (badge/tab), shadow rất nhẹ, font Plus Jakarta Sans (heading) + Inter (body/data) + JetBrains Mono (device ID/IP/log timestamp).

```
frontend/
  src/
    api/           # axios instance (interceptor auth) + 1 module/resource: auth.ts, attendance.ts, dashboard.ts, employees.ts, shifts.ts, departments.ts, offices.ts, devices.ts
    components/    # port từ FUWA Design System sang JSX + Tailwind: Button, Input, Select, Checkbox, DayChip, Badge, ProgressBar, Toast, SidebarNav, PillTabs, Card, KpiCard, Table, DeviceStatusDot, Modal
    hooks/         # useEmployees, useAttendanceDaily, useAttendanceCalendar, useDashboardSummary, useShifts, useDepartments, useOffices, useDevices, ...
    pages/         # 1 file/màn hình: Login, Dashboard, Calendar, AttendanceDaily, Employees, Organization (Shifts/Departments/Offices), Devices
    store/         # authStore.ts (Zustand: user, accessToken, login/logout actions)
    router.tsx
    App.tsx
```

## 2. Auth & session

Access token (JWT, 15 phút) lưu **in-memory trong Zustand** (không localStorage — khớp quyết định bảo mật gốc trong SAD: refresh token nằm HttpOnly cookie, không đọc được từ JS, để chống XSS token theft).

Axios interceptor:
- Request: gắn `Authorization: Bearer <accessToken>`.
- Response 401: tự gọi `POST /api/auth/refresh` (cookie tự gửi kèm trình duyệt) → lấy access token mới → lưu vào store → retry request gốc đúng 1 lần. Nếu refresh cũng fail (refresh token hết hạn/bị blacklist) → clear store, redirect `/login`.

`ProtectedRoute` wrapper: chặn truy cập nếu chưa đăng nhập → redirect `/login`. Ẩn/disable theo `role` ở UI cho hành động DIRECTOR-only đã biết từ backend (vd xoá nhân viên `DELETE /api/employees/{id}`) — đây là UX convenience, **không** phải security boundary (backend đã tự enforce qua `require_role`).

## 3. Port Design System sang Tailwind

14 component hiện có (`docs/FUWA Design System/components/`) viết bằng `React.createElement` + inline style object tham chiếu CSS custom property. Viết lại thành JSX chuẩn + Tailwind utility class, giữ nguyên visual spec y hệt (không đổi radius/spacing/màu/font — chỉ đổi cách implement).

4 màn đã có click-through JSX tham khảo (`docs/FUWA Design System/ui_kits/attendance/{Dashboard,Employees,Devices}.jsx` — bỏ `Kiosk.jsx`, ngoài scope): dùng làm khung layout/logic tham chiếu, viết lại UI bằng component đã port ở trên, thay `data.js` mock bằng gọi API thật qua hooks.

5 màn chưa có JSX (Lịch chấm công, Chấm công theo ngày, Ca làm, Phòng ban, Cơ sở): build mới, tham chiếu layout/interaction từ `docs/design_handoff_cham_cong/Admin_Web.dc.html` (phần "Danh sách màn hình" trong README cùng thư mục), dùng cùng bộ component (`Table`, `Modal`, `PillTabs`, `Badge`, `ProgressBar`).

## 4. Routing & màn hình

```
/login                          — public, form email/password
/dashboard                      — GET /api/dashboard/summary (cache 30s phía server)
/calendar                       — GET /api/attendance/calendar; click ô → Modal (GET+PATCH /api/attendance/{id})
/attendance                     — GET /api/attendance/daily + filter; nút "+ Tạo thủ công" → POST /api/attendance/manual
/employees                      — GET/POST/PATCH/DELETE /api/employees/*, POST /{id}/reset-password
/organization                   — PillTabs Ca làm/Phòng ban/Cơ sở: GET/POST/PATCH /api/shifts, /api/departments, /api/offices
/devices                        — Device List (GET/POST /api/devices, POST /{id}/ping, /sync-time, /sync-users) + Device Logs (GET /{id}/events)
```

**Quyết định:** handoff gốc có 6 sub-tab cho Devices (List/Health/Logs/Sync Center/Firmware/License); chỉ List + Logs (+ping/sync-time/sync-users gắn vào List) có API tương ứng ở M2. Health/Sync Center/Firmware/License **không build** — không có endpoint, tránh UI chết. Gap này để dành M4/M5 nếu cần.

## 5. Data flow

Mỗi hook pattern chung: `useState` cho `{data, loading, error}` + `useEffect` fetch lại khi dependency đổi (filter, trang, ngày...) + trả về `refetch`. Mutation (PATCH/POST/DELETE) gọi trực tiếp từ page qua module trong `api/`, thành công thì gọi `refetch()` của hook liên quan trên cùng màn hình. Không có cache dùng chung giữa các màn hình khác nhau — chuyển trang (React Router unmount/remount) tự nhiên fetch lại dữ liệu mới, tránh rủi ro stale-cache mà không cần thư viện cache riêng.

## 6. Xử lý lỗi

Axios response interceptor phân loại:
- Lỗi mạng / 5xx không có envelope chuẩn → Toast "Có lỗi xảy ra, vui lòng thử lại".
- 4xx có envelope `{success: false, error: {code, message}}` → dùng thẳng `error.message` tiếng Việt sẵn có từ backend (vd "Giờ vào phải trước giờ ra", "Đã có bản ghi chấm công cho ca này trong ngày"), hiển thị inline trong form (nếu là lỗi validate của 1 field) hoặc Toast (lỗi chung).
- 401 → xử lý ở tầng interceptor auth (mục 2), không lộ ra UI trừ khi refresh cũng fail.
- 403 → Toast "Bạn không có quyền thực hiện thao tác này" (phòng hờ; UI đã ẩn hành động theo role từ trước nên hiếm khi chạm tới).

## 7. Testing

Vitest + React Testing Library (mặc định chuẩn cho dự án Vite, chưa từng quyết định trong docs — bổ sung mới, không xung đột gì đã có). Phạm vi:
- Hooks: mock axios, kiểm tra transition `loading → success/error`.
- Vài test màn hình trọng yếu: validate form login, modal sửa record khớp rule `INVALID_TIME_RANGE`/`DUPLICATE_RECORD` phía backend, ẩn/disable nút theo role.

Không làm e2e (Playwright) trong spec này — cần backend+DB thật chạy song song, để dành cho M5 (UAT test execution, theo `docs/PLAN.md`'s milestone breakdown).
