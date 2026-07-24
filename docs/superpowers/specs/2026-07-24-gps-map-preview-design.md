# Map preview cho tọa độ chấm công remote (GPS-05) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Sub-project cuối trong loạt gap P1/P2. PRD §4.11 GPS-05: "Hiển thị pin tọa độ trên bản đồ mini khi xem chi tiết." GPS-01..04 (check-in remote, xác thực tọa độ, gắn cờ remote, giới hạn remote) đã có từ M4 (`docs/superpowers/plans/2026-07-23-m4-gps-remote-checkin.md`). GPS-05 là mảnh còn thiếu duy nhất.

**Phát hiện quan trọng lúc khảo sát:** `Calendar.jsx` đã có sẵn modal "Chi tiết chấm công" hoạt động đầy đủ (gọi `getAttendanceDetail`/`patchAttendanceRecord`, cho sửa giờ vào/ra/ghi chú) — đây chính là nơi "xem chi tiết" trong PRD nói tới. `AttendanceDaily.jsx` (trang Chấm công) thì chưa có cách nào để xem chi tiết một dòng.

**Quyết định đã chốt lúc brainstorm:**
- Tách modal chi tiết hiện có trong `Calendar.jsx` thành component dùng chung, thêm map vào đó — không xây modal mới từ đầu.
- Đồng thời wire thêm click-through từ `AttendanceDaily.jsx` vào cùng modal dùng chung (mở rộng ngoài phạm vi chữ nghĩa PRD một chút, nhưng nhất quán UX giữa 2 trang chấm công).
- Map: `leaflet` + `react-leaflet` (không cần API key, ~40KB, phong cách khai báo giống recharts đã dùng ở RPT-06).
- Map hiển thị: pin vị trí check-in + vòng tròn bán kính geofence tại tọa độ cơ sở (dùng đúng `resolve_gps_radius` — giá trị GPS-02 đã thực sự dùng để validate, không phải `office.gps_radius_meters` thô).
- Map chỉ hiện khi bản ghi có tọa độ (`type == 'remote'` và có `check_in_lat`/`check_in_lng`); bản ghi onsite/manual không có mục này.
- Nếu nhân viên chưa gán cơ sở (`office_id is None`) hoặc cơ sở chưa có tọa độ: vẫn hiện pin, chỉ bỏ vòng tròn geofence (graceful degrade).

**Ngoài scope của spec này:**
- Vòng tròn độ chính xác GPS (`check_in_accuracy`) — đã cân nhắc, quyết định bỏ để giữ map đơn giản (chỉ pin + geofence).
- Sửa map cho trang cấu hình cơ sở (`OfficesPanel.jsx`, nơi nhập lat/lng bằng ô số thô) — không thuộc GPS-05, để sau nếu cần.

## 1. Backend — mở rộng `GET /api/attendance/{record_id}`

**Files:**
- Modify: `backend/app/services/attendance_service.py` (`get_attendance_detail`)
- Test: `backend/tests/test_attendance.py`

Không đổi route/schema request. Response thêm field `location`, chỉ có mặt (khác `null`) khi `record.check_in_lat is not None`:

```python
"location": {
    "check_in_lat": float(record.check_in_lat),
    "check_in_lng": float(record.check_in_lng),
    "office": {
        "name": office.name,
        "latitude": float(office.latitude),
        "longitude": float(office.longitude),
        "radius_meters": resolve_gps_radius(office, company),
    } if office is not None and office.latitude is not None else None,
} if record.check_in_lat is not None else None
```

`office` lấy qua `employee.office_id` (đã fetch `employee` sẵn trong hàm). Nếu `employee.office_id is None`, bỏ qua fetch, `location["office"] = None`. `company` chỉ cần fetch khi cần fallback bán kính (tái dùng `resolve_gps_radius` đã có ở dòng 362-363, không viết lại logic).

## 2. Frontend — component dùng chung + map

**Files:**
- Modify: `frontend/package.json` — thêm `leaflet`, `react-leaflet`.
- Create: `frontend/src/components/AttendanceDetailModal.jsx` — tách từ JSX modal hiện có trong `Calendar.jsx` (dòng 147-179 hiện tại), giữ nguyên props/hành vi (employee/shift, sửa giờ vào/ra/ghi chú, nút Lưu/Đóng), thêm khối map khi `detail.location` tồn tại.
- Modify: `frontend/src/pages/Calendar.jsx` — thay JSX modal inline bằng `<AttendanceDetailModal />`, giữ nguyên state/handlers hiện có (`selectedId`, `detail`, `openCell`, `closeModal`, `saveEdit`).
- Modify: `frontend/src/pages/AttendanceDaily.jsx` — thêm state tương tự Calendar (`selectedId`/`detail`/edit fields), click vào dòng có `r.id` (bỏ qua dòng vắng tổng hợp có `id: null`) gọi `getAttendanceDetail`, mở `<AttendanceDetailModal />`.
- Test: `frontend/src/components/AttendanceDetailModal.test.jsx` (mới), `frontend/src/pages/Calendar.test.jsx` (cập nhật theo cấu trúc mới nếu cần), `frontend/src/pages/AttendanceDaily.test.jsx` (thêm case click-through).

**Map trong `AttendanceDetailModal`:**
- `<MapContainer>` cố định kích thước (ví dụ 320×220px), `center` = tọa độ check-in, zoom cố định đủ nhìn rõ (~16).
- `<TileLayer>` OpenStreetMap tiles chuẩn.
- `<Marker>` tại `check_in_lat`/`check_in_lng`.
- Nếu `location.office` khác `null`: thêm `<Circle center={[office.latitude, office.longitude]} radius={office.radius_meters}>` + `<Marker>` phụ tại vị trí cơ sở (icon khác để phân biệt với pin nhân viên).
- **Gotcha cần xử lý:** Leaflet's default marker icon paths không tự resolve đúng qua bundler (Vite) — phải set lại icon URLs thủ công qua `import` ảnh marker từ `leaflet/dist/images/` (pattern chuẩn khi dùng react-leaflet + Vite).
- **Trước khi viết code map thật:** dùng skill `dataviz` để chọn màu phân biệt pin nhân viên / pin cơ sở / vòng tròn geofence nhất quán với design system hiện có (không tự chọn màu tùy tiện) — cùng cách RPT-06 đã làm với màu chart.

## 3. Testing

**Backend:**
- Bản ghi `type='remote'` có tọa độ + nhân viên có `office_id` hợp lệ → `location` đúng pin + đúng `office` + `radius_meters` khớp `resolve_gps_radius`.
- Bản ghi `type='onsite'`/`'manual'` → `location` là `null`.
- Bản ghi remote nhưng nhân viên không có `office_id` → `location.office` là `null`, `check_in_lat`/`lng` vẫn có.
- `office.gps_radius_meters` là `null` → `radius_meters` trả về đúng giá trị fallback của company (khớp `test_resolve_gps_radius_falls_back_to_company_when_office_radius_is_null` đã có).

**Frontend:**
- `AttendanceDetailModal` nhận `detail.location` khác `null` → render map container; `detail.location` là `null` → không render khối map.
- `Calendar.jsx` sau khi tách component: mở modal, sửa giờ, lưu vẫn hoạt động đúng như trước (test hiện có phải pass lại nguyên trạng, không viết lại assertion).
- `AttendanceDaily.jsx`: click dòng có `id` → gọi `getAttendanceDetail` đúng id, mở modal; click dòng vắng tổng hợp (`id: null`) → không gọi API, không mở modal.
