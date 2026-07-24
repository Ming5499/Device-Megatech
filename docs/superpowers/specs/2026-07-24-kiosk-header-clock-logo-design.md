# Kiosk header — đồng hồ thực + logo/tên công ty (KIOSK-05, KIOSK-07) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M4 đã merge đủ 4 sub-project (GPS remote check-in, Reports Excel export, Kiosk, File upload + Settings). Rà lại PRD §4 so với code thật phát hiện một số gap P1/P2 chưa làm. Đây là sub-project đầu tiên trong loạt gap đó: **KIOSK-05** (đồng hồ thực, P0 — bị bỏ sót khi làm M4 Kiosk gốc) và **KIOSK-07** (tên công ty + logo trên kiosk, P1 — bị hoãn tường minh lúc thiết kế M4 Kiosk vì phụ thuộc file-upload, nay đã unblock). Gộp chung vì cùng nằm ở vùng header của `Kiosk.jsx`.

**Ngoài scope của spec này:**
- Sửa bug `GET /api/settings` crash 500 khi chưa có `companies` row (`settings_service.get_settings` dùng `scalar_one()`) — phát hiện khi test thủ công M4 file-upload, nhưng thuộc trang Settings/admin, không phải kiosk. Để riêng, chưa quyết định fix khi nào.
- Auto-poll lại logo mỗi 5s giống `recent-events` — logo hiếm khi đổi, fetch 1 lần lúc mount là đủ cho bản đầu; nếu cần "live update" thật thì làm sau.
- Các gap P1/P2 khác (EMP-08, DASH-06, SET-04, RPT-06, GPS-05, EMP-09) — sub-project riêng, brainstorm sau.

## 1. Backend — endpoint mới, kiosk-scoped

**Files:**
- Modify: `backend/app/services/kiosk_service.py` — thêm `get_company_info(db: AsyncSession) -> dict`. Query tối giản `select(Company.name, Company.logo_url).limit(1)`, dùng `.first()` (không phải `scalar_one()`) — nếu chưa có company row, trả `{"name": None, "logo_url": None}` thay vì raise. Đây là điểm khác biệt tường minh so với `settings_service.get_settings` (đang crash khi thiếu row) — chỉ áp dụng cho hàm mới này, không sửa `get_settings`.
- Modify: `backend/app/api/kiosk.py` — thêm `GET /api/kiosk/company-info` (`Depends(get_kiosk_context)`, cùng pattern mọi route kiosk khác). **Không** dùng lại `GET /api/settings` vì route đó yêu cầu `require_role("DIRECTOR", "HR")` (JWT staff) — kiosk chỉ có cookie `fuwa_kiosk_token`, không có JWT, gọi `/api/settings` sẽ luôn 401.
- Response: `success_response({"name": ..., "logo_url": ...})` — cả hai field có thể `null`.

## 2. Frontend — `Kiosk.jsx`

**Files:**
- Modify: `frontend/src/api/kiosk.js` — thêm `getCompanyInfo()`.
- Modify: `frontend/src/pages/Kiosk.jsx`:
  - State mới `companyInfo` (`{name, logo_url} | null`). Fetch 1 lần trong `useEffect` khi `ready` chuyển `true` (cùng chỗ hiện đang gọi `loadEvents()` lần đầu, nhưng **không** đưa vào interval 5s). Lỗi/chưa load xong → giữ `companyInfo = null`, header fallback hiển thị text tĩnh `"FUWA AMS"`, không hiện logo. Không set `sessionError` cho lỗi này — không được chặn màn hình chính chỉ vì thiếu logo.
  - State mới `now` (Date), cập nhật mỗi giây qua `setInterval(1000)` trong `useEffect` riêng, `clearInterval` lúc unmount — cùng pattern với interval `loadEvents` hiện có.
  - Header (hiện là dòng `<div className="text-2xl ...">FUWA AMS — Kiosk</div>` ở line 112) đổi thành flex row 2 bên:
    - Trái: `companyInfo?.logo_url` → `<img>` nhỏ (rounded, ~40px) + `companyInfo?.name || 'FUWA AMS'`. Không có logo → chỉ hiện tên (không có ô trống/vỡ layout).
    - Phải: đồng hồ, format `HH:MM:SS — Thứ, DD/MM/YYYY` bằng tiếng Việt (`toLocaleTimeString('vi-VN')` / `toLocaleDateString('vi-VN', {weekday:'long', ...})`), cỡ chữ nhỏ hơn tên công ty.

## 3. Testing

**Backend** — thêm vào `backend/tests/test_kiosk.py`:
- `company-info` trả đúng `name`/`logo_url` khi có company row.
- `company-info` trả `{"name": None, "logo_url": None}` khi không có company row (dùng transaction test rỗng, không insert company) — không raise, không 500.
- Route yêu cầu cookie kiosk hợp lệ — thiếu cookie → 401 `INVALID_KIOSK_TOKEN` (theo pattern các route kiosk khác).

**Frontend** — thêm vào `frontend/src/pages/Kiosk.test.jsx`:
- Hiện đúng tên + logo khi `getCompanyInfo` resolve thành công.
- Fallback "FUWA AMS", không có `<img>`, khi `getCompanyInfo` reject — và màn hình chính vẫn render bình thường (không rơi vào `sessionError`).
- Đồng hồ chạy đúng: dùng `vi.useFakeTimers()` (shim `globalThis.jest` đã có sẵn từ M4-kiosk Task 6), `vi.advanceTimersByTime(1000)`, assert giờ hiển thị tăng.
