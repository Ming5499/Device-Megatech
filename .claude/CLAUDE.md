# [Tên Project]
Fuwa Attendance Management System (Fuwa AMS)
## Tổng quan
Fuwa Attendance Management System (Fuwa AMS) là phần mềm quản lý chấm công doanh nghiệp, được phát triển để tích hợp với thiết bị phần cứng chấm công (ZKTeco, camera AI, đầu đọc vân tay) của Megatech Technology Solutions. Phần mềm thay thế hoàn toàn quy trình ghi chép thủ công bằng sổ giấy, cung cấp dữ liệu chấm công real-time cho ban lãnh đạo và bộ phận nhân sự.
Phần mềm được thiết kế theo mô hình on-premise — mỗi doanh nghiệp khách hàng triển khai trên server riêng, dữ liệu độc lập hoàn toàn. Megatech bundle phần mềm kèm phần cứng khi bán cho khách hàng cuối.


## Tech stack
- Backend:  [ASP.NET Core / Node.js / FastAPI / ...]
- Frontend: [React / Vue / Next.js / ...]
- Database: [PostgreSQL / MySQL] — schema: docs/erd.sql
- Infra:    [Docker / AWS / GCP / ...]

## Tài liệu tham khảo ở folder docs


## Quy tắc bắt buộc
- ĐỌC docs/fuwa_ams_erd.sql TRƯỚC KHI viết bất kỳ database operation nào
- Không thêm/đổi column nếu chưa có trong ERD
- Không sửa tài liệu gốc — chỉ log vào docs/decisions.md

## Xử lý gap trong tài liệu
Brainstorming:
  - Liệt kê TẤT CẢ điểm chưa rõ trước khi viết spec
  - Đề xuất cách xử lý từng gap, hỏi confirm bạn

Khi code:
  - Gặp gap chưa có trong spec → DỪNG + báo ngay
  - Sau khi có quyết định → ghi vào docs/decisions.md:
    [YYYY-MM-DD] [module] Gap:  → Decision: 

## Commands
- Test:  [npm test / pytest / dotnet test]
- Dev:   [npm run dev / uvicorn / dotnet run]
- Lint:  [npm run lint]
- DB:    [prisma migrate / alembic upgrade / dotnet-ef update]