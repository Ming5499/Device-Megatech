# Đối chiếu FUWA Design System + Responsive — toàn bộ frontend — Design

**Ngày:** 2026-07-25
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

`docs/FUWA Design System/` (mới thêm, chưa commit trước spec này) là bộ design system chính thức — token màu/type/spacing/radius/shadow (`tokens/*.css`), component reference (`components/*.jsx`), guideline hình ảnh (`guidelines/*.html`), và 4 mockup click-through (`ui_kits/attendance/{Dashboard,Devices,Employees,Kiosk}.jsx`). Kiểm tra nhanh cho thấy phần lớn việc áp dụng token/component đã được làm từ trước (đã commit): `frontend/tailwind.config.js` khớp đúng màu/radius/shadow/font system; `frontend/src/components/{forms,feedback,navigation,data-display,overlays}/` đã có đủ component tương ứng.

Việc còn thiếu, phát hiện qua kiểm tra sơ bộ:
- `Dashboard.jsx` vẫn còn dùng emoji (design system cấm dùng emoji, chỉ Lucide icon) — chỉ 3/nhiều file trong `frontend/src` dùng `lucide-react`.
- **Responsive: chưa tồn tại.** Design system gốc không có breakpoint nào (brief nói rõ "desktop operations console, not a mobile-dense list"). Code thực tế gần như không có class Tailwind responsive (`sm:`/`md:`/`lg:`) nào — `AppShell.jsx` luôn hiện sidebar cố định 264px, không có menu mobile.

**Quyết định đã chốt lúc brainstorm:**
- Audit + sửa trong cùng lượt cho từng trang (không tách báo cáo riêng rồi chờ duyệt từng lỗi).
- Không đổi hành vi nghiệp vụ/API/test logic — chỉ style/markup/responsive.
- Breakpoint mục tiêu: **≥768px (tablet) trở lên tối ưu đầy đủ** cho các trang admin; dưới 768px (điện thoại) phải **dùng được, không vỡ layout** nhưng không cần tinh chỉnh pixel-perfect.
- **Ngoại lệ:** `RemoteCheckin.jsx` phải tối ưu đầy đủ cho điện thoại (~375px) vì đây là trang nhân viên dùng qua mobile browser thật. `Kiosk.jsx` **không cần** responsive (chạy cố định 1 loại màn hình, brief đã xác nhận đây là "wall-mounted/security-context display").
- Sidebar: dùng lại `SidebarNav` hiện có, chỉ thêm cơ chế ẩn/hiện qua drawer — không viết component điều hướng mới.

**Ngoài phạm vi:**
- Không thiết kế lại visual mới ngoài những gì `docs/FUWA Design System/` đã định nghĩa.
- Không đụng tới `Kiosk.jsx` trừ khi có lỗi rõ ràng khác không liên quan responsive (VD emoji, nếu có).
- Không thêm breakpoint `xl`/`2xl` riêng biệt — chỉ dùng `sm`(640)/`md`(768)/`lg`(1024) sẵn có của Tailwind.

## 1. Chiến lược responsive (áp dụng chung mọi trang admin)

**Files:**
- Modify: `frontend/src/components/layout/AppShell.jsx`
- Modify: `frontend/src/components/navigation/SidebarNav.jsx` (nếu cần thêm prop điều khiển ẩn/hiện qua drawer)
- Test: `frontend/src/components/layout/AppShell.test.jsx`, `frontend/src/components/navigation/SidebarNav.test.jsx`

- Sidebar 264px cố định chỉ hiện mặc định ở `lg:` (≥1024px) trở lên. Dưới `lg`: sidebar ẩn, thay bằng 1 thanh top bar mobile mới (chưa tồn tại) chứa nút hamburger (mở `SidebarNav` dạng drawer trượt từ trái, có overlay tối phía sau, đóng khi click overlay hoặc chọn 1 mục nav) + wordmark "FUWA".
- Nội dung chính (`Outlet`): padding co theo breakpoint — `px-4 py-5` (mobile) → `md:px-6 md:py-6` → `lg:px-8 lg:py-7` (giữ nguyên giá trị desktop hiện tại).
- Thanh logout hiện tại (`flex justify-end px-8 py-4`) đổi padding tương ứng theo breakpoint; trên mobile gộp chung vào top bar thay vì 1 dải riêng.

## 2. Đối chiếu theo trang — thứ tự thực hiện

Thứ tự theo nav sidebar, đi từ trang có mockup tham chiếu trước (chính xác nhất) rồi tới các trang chỉ có token/guideline để đối chiếu:

1. **Login.jsx** — không có mockup riêng; đối chiếu token màu/type/spacing + kiểm tra responsive (form căn giữa, không vỡ ở mobile).
2. **Dashboard.jsx** — có mockup (`ui_kits/attendance/Dashboard.jsx`). Biết trước: xóa emoji, thay Lucide icon. Grid KPI: `grid-cols-1 sm:grid-cols-2 lg:grid-cols-4`.
3. **Calendar.jsx** — không có mockup; grid tháng phải scroll ngang hoặc co lại hợp lý dưới `lg`.
4. **AttendanceDaily.jsx** — không có mockup; bảng dùng `Table.jsx` (xem mục 4).
5. **Employees.jsx** (+ modal profile) — có mockup (`ui_kits/attendance/Employees.jsx`).
6. **Organization.jsx** (`organization/` — ca, phòng ban, cơ sở) — không có mockup; nhiều tab/panel, kiểm tra `PillTabs` responsive.
7. **Devices.jsx** — có mockup (`ui_kits/attendance/Devices.jsx`).
8. **Reports.jsx** — không có mockup; chart (Recharts) + bảng phải co theo `ResponsiveContainer` (recharts) đã có sẵn hay chưa — kiểm tra, không viết lại logic chart.
9. **Settings.jsx** — không có mockup.
10. **Kiosk.jsx** — có mockup (`ui_kits/attendance/Kiosk.jsx`), **chỉ đối chiếu design system, bỏ qua responsive** (đã quyết định ở trên).
11. **RemoteCheckin.jsx** — không có mockup; đối chiếu token + **responsive đầy đủ trên mobile thật** (nút bấm đủ lớn cảm ứng ~44px, bản đồ Leaflet không tràn, form 1 cột).
12. **Component dùng chung còn lại**: `Modal.jsx`, `AttendanceDetailModal.jsx` (có bản đồ Leaflet — kiểm tra riêng vì dễ tràn ở màn hẹp), `Toast.jsx` — rà 1 lượt cuối sau khi xong 11 trang trên, vì các trang đều dùng chung.

## 3. Checklist loại lỗi cần tìm (áp dụng mỗi trang)

**Đối chiếu design system:**
- Màu hex hardcode (`#...` hoặc `rgb(...)` trong JSX/className) thay vì token Tailwind (`text-ink-800`, `bg-surface`, `border-line`, v.v.).
- Emoji dùng làm icon chức năng (phải thay bằng Lucide, `size` 16–20px, `stroke` mặc định, `currentColor`).
- Phần tử tự viết (`<button>`, `<input>`, thẻ card tự dựng bằng div) đáng lẽ nên dùng component chung đã có (`Button`, `Input`, `Select`, `Card`, `Badge`, v.v.) — chỉ thay khi hành vi/props tương đương, không ép nếu component chung chưa hỗ trợ trường hợp đó (ghi lại trong plan thay vì tự ý mở rộng component ngoài phạm vi).
- Casing sai quy tắc: label/tiêu đề/nút phải sentence case; chỉ eyebrow label nhỏ (11-12px, kiểu "BỘ LỌC") và header cột bảng được phép caps + letter-spacing + màu `text-ink-300`/tertiary.
- Văn phong "bạn/của bạn" thay vì ngôi thứ 3 khách quan (hệ thống mô tả trạng thái nghiệp vụ, không nói chuyện trực tiếp với người dùng) — trừ chỗ đã có sẵn theo thiết kế cũ, chỉ sửa nếu rõ ràng sai lệch tinh thần "operations-center voice".
- Bán kính/shadow/spacing không khớp scale (`radius-sm/md/lg/xl/2xl/pill`, `space-1..20` tương ứng class Tailwind `rounded-*`/`p-*`/`gap-*`).
- Lạm dụng màu Secondary (vàng) làm nền lớn — chỉ dùng cho nhấn mạnh nhỏ/warning-adjacent theo brief.

**Responsive (trang admin, ≥768px tối ưu đầy đủ, <768px phải dùng được):**
- Sidebar/nav không vỡ, chuyển đúng drawer dưới `lg`.
- Grid card/KPI không tràn hoặc dồn cục dưới `md`.
- Bảng dữ liệu cuộn ngang trong khung bo góc (không vỡ ra ngoài) — `Table.jsx` phải có `overflow-x-auto` bọc ngoài, thêm nếu thiếu.
- Modal không tràn màn hình hẹp (max-height + scroll nội bộ nếu nội dung dài, đặc biệt modal có bản đồ).
- Filter bar (nhiều `Select`/`Input` cạnh nhau ở Reports/AttendanceDaily/Calendar) phải wrap hoặc xếp cột dưới `md` thay vì tràn ngang.
- Chart (Reports) không vỡ dưới `md` — recharts `ResponsiveContainer` phải bọc đúng, kiểm tra co giãn thật bằng browser, không chỉ đọc code.

**Responsive (RemoteCheckin, mobile thật ~375px):**
- Toàn bộ form 1 cột, nút check-in/check-out đủ lớn cảm ứng.
- Bản đồ/preview vị trí không tràn khung.
- Thông báo lỗi (từ chối quá xa, chưa gán cơ sở, v.v.) hiển thị rõ, không bị cắt.

## 4. Phương pháp thực hiện mỗi trang (quy trình lặp lại 11 lần + 1 lượt component chung)

1. Đảm bảo backend (docker compose) + frontend (`npm run dev`) đang chạy; seed dữ liệu bằng `backend/app/scripts/seed_sample_data.py` nếu DB rỗng (script đã tự kiểm tra, bỏ qua nếu đã có dữ liệu).
2. Đăng nhập qua Chrome (tài khoản DIRECTOR, mật khẩu `Test1234` từ seed script), vào trang cần rà.
3. Chụp ảnh ở 3 độ rộng viewport: ~1440px (desktop), ~768px (tablet), ~375px (mobile) — dùng `resize_window` trước mỗi lần chụp.
4. So sánh ảnh với mockup tương ứng (nếu có) hoặc token/guideline; đọc code trang đó song song để bắt lỗi không thấy rõ qua ảnh (màu hardcode, component tự viết).
5. Liệt kê lỗi tìm được (ngắn gọn) rồi sửa ngay trong cùng bước.
6. Chụp lại ảnh xác nhận đã sửa đúng ở cả 3 độ rộng.
7. Chạy test frontend liên quan trang đó (`npm test -- <TênTrang>` hoặc toàn bộ nếu sửa component dùng chung) — đảm bảo không phá test hiện có.
8. Commit riêng theo trang (dễ review/rollback từng phần), sang trang kế tiếp.

## 5. Testing

- Không viết test mới cho responsive layout (Vitest/jsdom không render layout thật ở nhiều viewport một cách đáng tin cậy) — xác minh responsive hoàn toàn bằng browser screenshot theo quy trình mục 4, không phải bằng test tự động.
- Toàn bộ test hiện có (`npm test`) phải pass sau mỗi trang — không có test nào được viết lại trừ khi component dùng chung đổi props/API bề mặt (VD `SidebarNav` thêm prop điều khiển drawer).
- Nếu sửa `Table.jsx`/`Modal.jsx`/`AttendanceDetailModal.jsx` (component dùng chung nhiều trang), chạy toàn bộ suite frontend sau khi sửa, không chỉ test của trang đang làm.
