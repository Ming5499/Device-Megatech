**DEPLOYMENT SOP**

**FUWA ATTENDANCE MANAGEMENT SYSTEM**

Quy trình triển khai & bàn giao cho khách hàng

| **Tài liệu:**  | Standard Operating Procedure - Deployment                                       |
| -------------- | ------------------------------------------------------------------------------- |
| **Phiên bản:** | v1.0                                                                            |
| **Ngày tạo:**  | 07/2026                                                                         |
| **Tác giả:**   | Nguyễn Phan Anh Minh - PM & Dev Lead                                            |
| **Đối tượng:** | Developer (deploy) \| Megatech IT (hỗ trợ tại chỗ) \| Khách hàng IT (tiếp nhận) |
| **Thời gian:** | ~2-4 giờ (deploy + cấu hình + test) \| ~2 giờ training                          |

Tài liệu này là quy trình CHÍNH THỨC để triển khai Fuwa AMS cho từng khách hàng mới. Phải thực hiện ĐẦY ĐỦ theo thứ tự. Không tự ý bỏ qua bước nào.

Đà Nẵng, tháng 7 năm 2026

# **1\. YÊU CẦU TIÊN QUYẾT**

## **1.1. Yêu cầu phần cứng server**

| **Thành phần**   | **Yêu cầu tối thiểu**                                                |
| ---------------- | -------------------------------------------------------------------- |
| **CPU**          | 4 vCPU (Intel/AMD x86-64)                                            |
| **RAM**          | 8 GB DDR4                                                            |
| **Ổ cứng**       | 100 GB SSD (khuyến nghị NVMe)                                        |
| **Hệ điều hành** | Ubuntu 22.04 LTS (64-bit) - đã cài sẵn                               |
| **Mạng**         | IP tĩnh hoặc DHCP với IP reserve. Cùng LAN với thiết bị ZKTeco.      |
| **Internet**     | Cần kết nối để pull Docker images lần đầu. Sau đó chạy offline được. |

## **1.2. Yêu cầu phần mềm**

| **Phần mềm**       | **Phiên bản & Cài đặt**                       |
| ------------------ | --------------------------------------------- |
| **Docker Engine**  | ≥ 24.0 - chưa có → xem bước 2.1               |
| **Docker Compose** | ≥ 2.20 (plugin, không phải docker-compose v1) |
| **Git**            | ≥ 2.30 - thường đã có trên Ubuntu 22.04       |
| **openssl**        | Để tạo SECRET_KEY - thường đã có              |
| **Truy cập SSH**   | Developer cần SSH vào server từ laptop        |

## **1.3. Thông tin cần thu thập TRƯỚC khi deploy**

Phải có đủ thông tin này trước khi bắt đầu. Thiếu bất kỳ mục nào sẽ phải dừng giữa chừng.

| **✓** | **Thông tin cần có**                    | **Ví dụ / Ghi chú**                        |
| ----- | --------------------------------------- | ------------------------------------------ |
| □     | IP server hoặc domain của khách         | 192.168.1.10 hoặc attendance.congtyabc.com |
| □     | Tên công ty chính xác                   | Dùng trong UI và báo cáo                   |
| □     | Email admin đầu tiên (DIRECTOR)         | Tài khoản admin đầu tiên                   |
| □     | Logo công ty (file PNG/JPG)             | Hiển thị trên sidebar và báo cáo           |
| □     | Danh sách phòng ban                     | Sale, IT, HR, Kế toán...                   |
| □     | Địa chỉ và tọa độ GPS từng cơ sở        | Lấy tọa độ từ Google Maps                  |
| □     | Danh sách ca làm việc                   | Tên ca, giờ vào, giờ ra, phút trễ          |
| □     | File Excel danh sách nhân viên          | Họ tên, email, phòng ban, ca, mã thiết bị  |
| □     | Serial number các thiết bị ZKTeco       | Trên nhãn phía sau hoặc menu thiết bị      |
| □     | IP mỗi thiết bị ZKTeco (nếu có cố định) | Cấu hình trong menu Network thiết bị       |

# **2\. PHẦN A - CÀI ĐẶT SERVER**

Thực hiện từ laptop qua SSH. Thay thế các giá trị trong &lt;dấu ngoặc nhọn&gt; bằng thông tin thực tế.

| **1** | **Kết nối SSH vào server** |
| ----- | -------------------------- |

ssh ubuntu@&lt;SERVER_IP&gt;

\# Hoặc nếu dùng key:

ssh -i ~/.ssh/id_rsa ubuntu@&lt;SERVER_IP&gt;

\# Kiểm tra OS và disk:

lsb_release -a

df -h

| **2** | **Cài Docker Engine & Docker Compose** |
| ----- | -------------------------------------- |

\# Cài Docker Engine (Ubuntu 22.04)

sudo apt-get update

sudo apt-get install -y ca-certificates curl gnupg

sudo install -m 0755 -d /etc/apt/keyrings

curl -fsSL <https://download.docker.com/linux/ubuntu/gpg> | \\

sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb \[arch=\$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg\] \\

<https://download.docker.com/linux/ubuntu> \\

\$(. /etc/os-release && echo "\$VERSION_CODENAME") stable" | \\

sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update

sudo apt-get install -y docker-ce docker-ce-cli containerd.io \\

docker-buildx-plugin docker-compose-plugin

\# Thêm user vào group docker (tránh phải gõ sudo mọi lúc)

sudo usermod -aG docker \$USER

newgrp docker

\# Kiểm tra:

docker --version # Phải hiện Docker version 24.x

docker compose version # Phải hiện Docker Compose version v2.x

| **3** | **Clone hoặc copy codebase** |
| ----- | ---------------------------- |

\# Tạo thư mục deploy

sudo mkdir -p /opt/fuwa-ams

sudo chown \$USER:\$USER /opt/fuwa-ams

cd /opt/fuwa-ams

\# Option A: Clone từ Git repo (có internet + Git access):

git clone <https://github.com/<repo>/fuwa-ams.git> .

\# Option B: Copy từ laptop qua SCP (không có Git access):

\# (Chạy lệnh này trên LAPTOP, không phải server)

scp -r /path/to/fuwa-ams.tar.gz ubuntu@&lt;SERVER_IP&gt;:/opt/

\# Rồi trên server:

tar -xzf /opt/fuwa-ams.tar.gz -C /opt/fuwa-ams

\# Kiểm tra cấu trúc:

ls /opt/fuwa-ams

\# Phải thấy: backend/ frontend/ nginx/ docker-compose.yml .env.example

| **4** | **Tạo file .env (QUAN TRỌNG NHẤT)** |
| ----- | ----------------------------------- |

cd /opt/fuwa-ams

cp .env.example .env

nano .env # Hoặc vim .env

**Nội dung file .env cần điền:**

\# ─── Database ──────────────────────────────────────────────────────

POSTGRES_DB=fuwa_db

POSTGRES_USER=fuwa_app

POSTGRES_PASSWORD=&lt;RANDOM_STRONG_PASSWORD_HERE&gt;

DATABASE_URL=postgresql+asyncpg://fuwa_app:&lt;SAME_PASSWORD&gt;@postgres:5432/fuwa_db

\# ─── Redis ─────────────────────────────────────────────────────────

REDIS_URL=redis://redis:6379/0

\# ─── JWT Security ──────────────────────────────────────────────────

\# Tạo SECRET_KEY bằng lệnh: openssl rand -hex 32

SECRET_KEY=&lt;PASTE_OUTPUT_CUA_LENH_TREN&gt;

ACCESS_TOKEN_EXPIRE_MINUTES=15

REFRESH_TOKEN_EXPIRE_DAYS=7

\# ─── Application ───────────────────────────────────────────────────

APP_ENV=production

DEBUG=false

ALLOWED_ORIGINS=https://&lt;DOMAIN_HOAC_IP_SERVER&gt;

API_BASE_URL=https://&lt;DOMAIN_HOAC_IP_SERVER&gt;/api

\# ─── Company Setup ─────────────────────────────────────────────────

COMPANY_NAME=&lt;TEN_CONG_TY&gt;

DEFAULT_TIMEZONE=Asia/Ho_Chi_Minh

\# ─── Feature Flags ─────────────────────────────────────────────────

ENABLE_GPS=true

ENABLE_KIOSK=true

ENABLE_DEVICE_MGMT=true

GPS_DEFAULT_RADIUS_METERS=100

\# ─── Email (tuỳ chọn) ──────────────────────────────────────────────

SMTP_HOST=smtp.gmail.com

SMTP_PORT=587

SMTP_USER=

SMTP_PASSWORD=

EMAIL_FROM=<noreply@company.com>

\# ─── Backup ────────────────────────────────────────────────────────

BACKUP_RETENTION_DAYS=30

KHÔNG commit file .env lên Git. File .env chứa credentials quan trọng. Sau khi điền xong, lưu 1 bản backup an toàn ra USB hoặc password manager.

| **5** | **Tạo SECRET_KEY an toàn** |
| ----- | -------------------------- |

\# Chạy lệnh này để tạo SECRET_KEY ngẫu nhiên 64 ký tự:

openssl rand -hex 32

\# Copy output (dạng: a1b2c3d4e5f6...) vào .env → trường SECRET_KEY

\# Mỗi khách hàng phải có SECRET_KEY KHÁC NHAU

| **6** | **Cấu hình Nginx** |
| ----- | ------------------ |

\# File: nginx/nginx.conf - thay &lt;DOMAIN_HOAC_IP&gt; bằng thực tế

server {

listen 80;

server_name &lt;DOMAIN_HOAC_IP&gt;;

\# Redirect HTTP → HTTPS (nếu có domain)

\# return 301 https://\$server_name\$request_uri;

\# Static files (React build)

location / {

root /usr/share/nginx/html;

try_files \$uri \$uri/ /index.html;

expires 1h;

}

\# API backend

location /api/ {

proxy_pass <http://backend:8000/api/>;

proxy_set_header Host \$host;

proxy_set_header X-Real-IP \$remote_addr;

proxy_read_timeout 60s;

}

\# ADMS webhook - ZKTeco device

location /iclock/ {

proxy_pass <http://backend:8000/iclock/>;

proxy_set_header X-Real-IP \$remote_addr;

}

\# File upload limit

client_max_body_size 10M;

}

Nếu có domain và SSL: thêm block server thứ 2 với listen 443 ssl, trỏ certificate Let's Encrypt. Xem file nginx/nginx.ssl.conf.example trong repo.

| **7** | **Build và khởi động containers** |
| ----- | --------------------------------- |

cd /opt/fuwa-ams

\# Build images (lần đầu mất 5-10 phút tùy tốc độ internet)

docker compose build --no-cache

\# Khởi động tất cả services

docker compose up -d

\# Theo dõi logs để xem có lỗi không:

docker compose logs -f --tail=50

\# Nhấn Ctrl+C để thoát khỏi log stream

\# Kiểm tra trạng thái containers:

docker compose ps

\# Tất cả containers phải có Status = Up

\# Expected output:

\# NAME STATUS PORTS

\# fuwa-nginx Up 0.0.0.0:80->80/tcp

\# fuwa-backend Up (internal)

\# fuwa-worker Up (internal)

\# fuwa-postgres Up (internal)

\# fuwa-redis Up (internal)

| **8** | **Chạy database migrations** |
| ----- | ---------------------------- |

\# Chạy Alembic migrations để tạo tất cả bảng

docker compose exec backend alembic upgrade head

\# Kiểm tra migrations đã chạy xong:

docker compose exec backend alembic current

\# Phải hiện: &lt;revision&gt; (head)

\# Kiểm tra các bảng đã được tạo:

docker compose exec postgres psql -U fuwa_app -d fuwa_db -c '\\dt'

\# Phải thấy: companies, offices, departments, shifts, employees, ...

| **9** | **Kiểm tra health check** |
| ----- | ------------------------- |

\# Từ server, kiểm tra API đang chạy:

curl <http://localhost:80/api/health>

\# Expected response:

\# {"status":"healthy","database":"ok","redis":"ok","worker":"ok"}

\# Từ laptop của bạn (thay IP_SERVER):

curl http://&lt;IP_SERVER&gt;/api/health

Nếu health check trả về lỗi: kiểm tra logs bằng 'docker compose logs backend' để xem nguyên nhân.

# **3\. PHẦN B - CẤU HÌNH BAN ĐẦU QUA WEB**

Mở browser và truy cập http://&lt;IP_SERVER&gt; - nên làm từ cùng mạng LAN với server.

| **10** | **Tạo tài khoản DIRECTOR đầu tiên** |
| ------ | ----------------------------------- |

\# Chạy seed script để tạo admin account đầu tiên:

docker compose exec backend python -m app.scripts.seed_admin \\

\--name '&lt;HO_TEN_GIAM_DOC&gt;' \\

\--email '&lt;EMAIL_ADMIN&gt;' \\

\--password '&lt;MAT_KHAU_TAM&gt;'

\# Ví dụ:

docker compose exec backend python -m app.scripts.seed_admin \\

\--name 'Hoàng Nguyên' \\

\--email '<admin@congtyabc.com>' \\

\--password 'TempAdmin@2026'

\# Output: Admin account created: <admin@congtyabc.com>

Yêu cầu DIRECTOR đổi mật khẩu ngay sau lần đăng nhập đầu tiên. Mật khẩu tạm phải được ghi vào bàn giao.

| **11** | **Đăng nhập và cấu hình thông tin công ty** |
| ------ | ------------------------------------------- |

- Truy cập http://&lt;IP_SERVER&gt;, đăng nhập bằng email và mật khẩu tạm
- Vào menu Cài đặt → Thông tin công ty
- Điền: Tên công ty, Địa chỉ, Bán kính GPS mặc định
- Upload Logo công ty (PNG/JPG, khuyến nghị 200x200px)
- Cấu hình Lịch làm mặc định: giờ vào, giờ ra, phút trễ, ngày làm việc
- Nhấn Lưu thay đổi

| **12** | **Tạo Cơ sở (Offices)** |
| ------ | ----------------------- |

- Vào menu Ca, PB & Cơ sở → Tab Cơ sở → Thêm cơ sở
- Lấy tọa độ GPS từ Google Maps: click chuột phải vào vị trí → Copy tọa độ
- Format: 16.0678, 108.2208 → Latitude: 16.0678, Longitude: 108.2208
- GPS Radius: nhập bán kính tính bằng mét (50-200m tùy mặt bằng công ty)
- Tạo tất cả cơ sở theo danh sách đã chuẩn bị trước

| **13** | **Tạo Phòng ban** |
| ------ | ----------------- |

- Vào menu Ca, PB & Cơ sở → Tab Phòng ban → Thêm phòng ban
- Tạo tất cả phòng ban theo danh sách đã chuẩn bị
- Manager có thể để trống, cập nhật sau khi có nhân viên

| **14** | **Tạo Ca làm việc** |
| ------ | ------------------- |

- Vào menu Ca, PB & Cơ sở → Tab Ca làm → Tạo ca làm mới
- Điền: Tên ca, Giờ vào, Giờ ra, Cho phép trễ (phút), Ngày làm việc
- Đánh dấu Ca mặc định cho ca phổ biến nhất (thường là Ca hành chính)
- Tạo tất cả các ca theo danh sách đã chuẩn bị

| **Ca thường gặp** | **Ví dụ cấu hình**                                        |
| ----------------- | --------------------------------------------------------- |
| **Ca hành chính** | 08:30 → 17:30 \| Trễ: 10p \| T2-T6 \| Mặc định: ✓         |
| **Ca sáng**       | 08:30 → 12:00 \| Trễ: 10p \| T2-T7                        |
| **Ca chiều**      | 13:30 → 17:30 \| Trễ: 10p \| T2-T7                        |
| **Ca tối**        | 20:00 → 08:00(+1) \| Trễ: 15p \| T2-CN \| is_overnight: ✓ |

| **15** | **Thêm Nhân viên** |
| ------ | ------------------ |

- Vào menu Nhân viên → + Thêm nhân viên
- Điền đầy đủ: Họ tên, Email, Mật khẩu tạm, Chức danh, Phòng ban, Ca, Cơ sở, Vai trò
- QUAN TRỌNG: Điền Mã thiết bị (device_user_id) - phải khớp với User ID trên ZKTeco
- Bật/tắt Cho phép Remote tùy theo quy định của khách hàng
- Thêm từng nhân viên hoặc dùng import Excel nếu danh sách dài

Cách lấy device_user_id: Vào menu Quản lý người dùng trên thiết bị ZKTeco → xem User ID của từng nhân viên (thường là số, VD: 12345). Phải nhập đúng con số này vào field Mã thiết bị.

# **4\. PHẦN C - CẤU HÌNH THIẾT BỊ ZKTeco**

| **16** | **Thêm thiết bị trên web** |
| ------ | -------------------------- |

- Vào menu Thiết bị → + Thêm thiết bị mới
- Điền: Tên thiết bị, Serial Number (lấy từ nhãn hoặc menu thiết bị), Cơ sở, IP
- Sau khi thêm, hệ thống tạo Device Token - copy token này
- Ghi lại: Tên thiết bị, Serial, Token để cấu hình vào thiết bị vật lý

| **17** | **Cấu hình ADMS trên thiết bị ZKTeco vật lý** |
| ------ | --------------------------------------------- |

**Trên màn hình cảm ứng của ZKTeco SenseFace 4A:**

| **Bước** | **Menu trên thiết bị** | **Thao tác**                                        |
| -------- | ---------------------- | --------------------------------------------------- |
| **1**    | Main Menu              | Nhấn nút Menu (hoặc gõ password admin vào màn hình) |
| **2**    | Communication          | Chọn mục Communication hoặc Network Settings        |
| **3**    | ADMS (Cloud Service)   | Bật Enable = ON                                     |
| **4**    | Server Address         | Nhập IP server: 192.168.1.10 (hoặc domain)          |
| **5**    | Server Port            | Nhập 80 (hoặc 443 nếu HTTPS)                        |
| **6**    | Heartbeat Interval     | Nhập 10 (giây)                                      |
| **7**    | Real-time Upload       | Bật ON - push ngay khi có sự kiện                   |
| **8**    | Save / OK              | Lưu cấu hình. Thiết bị sẽ tự kết nối server.        |

Sau khi lưu: kiểm tra web → menu Thiết bị → cột Trạng thái phải chuyển sang Trực tuyến (Online) trong vòng 30 giây.

| **18** | **Đồng bộ dữ liệu server → thiết bị** |
| ------ | ------------------------------------- |

- Web → menu Thiết bị → click vào tên thiết bị → Đồng bộ nhân viên
- Chờ ~1 phút để tất cả lệnh được thiết bị xử lý
- Click Đồng bộ đồng hồ - đảm bảo timestamp chính xác
- Kiểm tra thiết bị: vào User Management trên thiết bị → danh sách NV phải xuất hiện

| **19** | **Cấu hình Kiosk screen (màn hình bảo vệ)** |
| ------ | ------------------------------------------- |

- Web → Cài đặt → Tạo Kiosk Token → chọn thiết bị và cơ sở → Tạo
- Copy URL kiosk: http://&lt;IP_SERVER&gt;/kiosk?t=&lt;TOKEN&gt;
- Mở URL này trên tablet/màn hình tại cổng bảo vệ
- Bật chế độ kiosk: chrome.exe --kiosk --noerrdialogs &lt;URL&gt;
- Cài đặt tự động mở khi bật máy (Task Scheduler hoặc autostart)

# **5\. PHẦN D - KIỂM TRA SAU DEPLOY (UAT)**

PHẢI chạy đầy đủ 15 test case này và ghi kết quả trước khi bàn giao cho khách hàng.

## **5.1. Test cơ bản**

| **✓** | **TC**    | **Test case**                         | **Thao tác**                             | **Kết quả mong đợi**                          |
| ----- | --------- | ------------------------------------- | ---------------------------------------- | --------------------------------------------- |
| □     | **TC-01** | Login DIRECTOR thành công             | Đăng nhập bằng email admin               | Vào được Dashboard                            |
| □     | **TC-02** | Login sai mật khẩu → báo lỗi          | Nhập sai password                        | Hiện thông báo lỗi, không vào được            |
| □     | **TC-03** | Dashboard hiển thị đúng               | Xem Dashboard                            | KPI cards, danh sách nhân viên đúng           |
| □     | **TC-04** | Thiết bị kết nối → Online             | Xem menu Thiết bị                        | Status = Trực tuyến, last_online < 1 phút     |
| □     | **TC-05** | Quét mặt → đúng giờ                   | Nhân viên quét mặt TRƯỚC deadline        | Dashboard hiển thị Đúng giờ trong 10 giây     |
| □     | **TC-06** | Quét vân tay → muộn                   | Nhân viên quét vân tay SAU deadline      | Dashboard hiển thị Muộn                       |
| □     | **TC-07** | Kiosk screen cập nhật realtime        | Mở /kiosk, ai đó quét mặt                | Tên NV xuất hiện trong ≤ 10 giây              |
| □     | **TC-08** | Chấm công Remote GPS - OK             | Trong bán kính cơ sở, mở web remote      | Chấm thành công, loại = Remote                |
| □     | **TC-09** | Chấm công Remote GPS - NGOÀI bán kính | Dùng VPN hoặc giả GPS ngoài vùng         | Từ chối, hiển thị khoảng cách bị vượt         |
| □     | **TC-10** | Báo cáo tháng chính xác               | Xem Báo cáo tháng hiện tại               | Số liệu khớp với chấm công thử                |
| □     | **TC-11** | Xuất Excel báo cáo                    | Click Xuất Excel                         | File .xlsx download được, mở được trong Excel |
| □     | **TC-12** | EMPLOYEE không xem được NV khác       | Đăng nhập tài khoản EMPLOYEE             | Chỉ thấy lịch chấm công của mình              |
| □     | **TC-13** | Kiosk không timeout sau 8 giờ         | Để kiosk screen mở, kiểm tra sau 30 phút | Vẫn hiển thị bình thường, không yêu cầu login |
| □     | **TC-14** | Offline resilience                    | Rút cáp mạng server 2 phút, cắm lại      | Device tự sync lại, không mất dữ liệu         |
| □     | **TC-15** | Backup chạy thành công                | Chạy backup thủ công (xem bước 6.1)      | File backup .sql.gz xuất hiện trong /backup/  |

# **6\. VẬN HÀNH & BẢO TRÌ**

## **6.1. Backup thủ công**

\# Chạy backup PostgreSQL ngay lập tức:

docker compose exec postgres pg_dump -U fuwa_app fuwa_db | \\

gzip > /opt/fuwa-ams/backup/manual*\$(date +%Y%m%d*%H%M%S).sql.gz

\# Kiểm tra file backup:

ls -lh /opt/fuwa-ams/backup/

\# Backup tự động đã được cấu hình vào 02:00 mỗi ngày qua RQ Scheduler

\# Kiểm tra backup tự động đang chạy:

docker compose logs scheduler | grep backup

## **6.2. Restore từ backup**

\# Dừng backend (tránh write trong khi restore):

docker compose stop backend worker

\# Restore database:

gunzip -c /opt/fuwa-ams/backup/&lt;TEN_FILE&gt;.sql.gz | \\

docker compose exec -T postgres psql -U fuwa_app fuwa_db

\# Khởi động lại:

docker compose start backend worker

\# Kiểm tra:

curl <http://localhost/api/health>

## **6.3. Update phiên bản mới**

cd /opt/fuwa-ams

\# 1. Pull code mới:

git pull origin main

\# 2. Backup database TRƯỚC KHI update:

docker compose exec postgres pg_dump -U fuwa_app fuwa_db | \\

gzip > /opt/fuwa-ams/backup/pre*update*\$(date +%Y%m%d).sql.gz

\# 3. Rebuild images:

docker compose build --no-cache backend frontend

\# 4. Chạy migrations mới (nếu có):

docker compose run --rm backend alembic upgrade head

\# 5. Restart services:

docker compose up -d

\# 6. Kiểm tra:

docker compose ps

curl <http://localhost/api/health>

## **6.4. Lệnh vận hành hàng ngày**

| **Lệnh**                                              | **Tác dụng**                                         |
| ----------------------------------------------------- | ---------------------------------------------------- |
| docker compose ps                                     | Xem trạng thái tất cả containers                     |
| docker compose logs -f backend                        | Xem log realtime của backend                         |
| docker compose restart backend                        | Restart backend (sau fix bug nhỏ, không cần rebuild) |
| docker compose down && docker compose up -d           | Restart toàn bộ hệ thống                             |
| docker compose exec postgres psql -U fuwa_app fuwa_db | Vào PostgreSQL để query trực tiếp                    |
| docker stats                                          | Monitor CPU/RAM từng container                       |
| df -h                                                 | Kiểm tra dung lượng ổ cứng                           |
| docker compose exec backend rq info                   | Xem trạng thái RQ job queue                          |

# **7\. ROLLBACK - KHI CÓ VẤN ĐỀ SAU UPDATE**

Thực hiện rollback nếu sau update hệ thống không hoạt động bình thường. Phải có backup trước khi update (bước 6.3).

\# 1. Dừng hệ thống:

docker compose down

\# 2. Quay về code version cũ:

git log --oneline -5 # Xem các commit gần đây

git checkout &lt;COMMIT_HASH_TRUOC_UPDATE&gt;

\# 3. Restore database từ backup pre-update:

docker compose up -d postgres

\# Xóa DB hiện tại và restore:

docker compose exec postgres psql -U fuwa_app -c 'DROP DATABASE fuwa_db;'

docker compose exec postgres psql -U fuwa_app -c 'CREATE DATABASE fuwa_db;'

gunzip -c /opt/fuwa-ams/backup/pre*update*&lt;DATE&gt;.sql.gz | \\

docker compose exec -T postgres psql -U fuwa_app fuwa_db

\# 4. Rebuild và restart với code cũ:

docker compose build

docker compose up -d

\# 5. Kiểm tra:

curl <http://localhost/api/health>

\# 6. Thông báo cho khách hàng và debug nguyên nhân

# **8\. HANDOVER - BÀN GIAO CHO KHÁCH HÀNG**

## **8.1. Danh sách tài liệu bàn giao**

| **✓** | **Tài liệu**                         | **Ghi chú**                                          |
| ----- | ------------------------------------ | ---------------------------------------------------- |
| □     | Thông tin đăng nhập Admin (DIRECTOR) | Email + mật khẩu tạm, yêu cầu đổi ngay               |
| □     | URL hệ thống                         | <http://IP> hoặc <https://domain>                    |
| □     | URL kiosk screen                     | <http://IP/kiosk?t=TOKEN> - dành cho bảo vệ          |
| □     | Thông tin SSH server                 | IP, user, key hoặc password - dành cho IT khách hàng |
| □     | User Manual (Hướng dẫn sử dụng)      | Tài liệu riêng cho HR và Guard                       |
| □     | Thông tin liên hệ support            | Email và số điện thoại của developer                 |
| □     | Quy trình xử lý khi thiết bị lỗi     | In ra giấy, dán tại phòng bảo vệ                     |
| □     | Lịch backup tự động                  | 02:00 hàng ngày, giữ 30 ngày                         |

## **8.2. Checklist training tối thiểu**

| **✓** | **Nội dung training**                      | **Đối tượng**  |
| ----- | ------------------------------------------ | -------------- |
| □     | Đăng nhập, đăng xuất, đổi mật khẩu         | Tất cả         |
| □     | Xem Dashboard và đọc KPI                   | Director, HR   |
| □     | Xem Lịch chấm công, filter theo phòng ban  | Director, HR   |
| □     | Xem và sửa bản ghi chấm công thủ công      | HR             |
| □     | Xuất báo cáo tháng ra Excel                | HR, Director   |
| □     | Thêm nhân viên mới và gán ca               | HR             |
| □     | Cách dùng màn hình Kiosk                   | Guard (Bảo vệ) |
| □     | Đăng ký khách vãng lai thủ công trên Kiosk | Guard          |
| □     | Xử lý khi thiết bị mất kết nối             | IT khách hàng  |
| □     | Cách liên hệ support khi có vấn đề         | Tất cả         |

## **8.3. Quy trình xử lý khẩn cấp (in dán tại phòng bảo vệ)**

| **KHI THIẾT BỊ MẤT KẾT NỐI**<br><br>1\. Bảo vệ ghi tên NV ra sổ giấy<br><br>2\. Gọi cho IT: \_**\_**\_**\_**\_\_\_<br><br>3\. IT kiểm tra server và kết nối mạng<br><br>4\. HR nhập chấm công thủ công sau | **KHI WEB KHÔNG MỞ ĐƯỢC**<br><br>1\. Thử F5 refresh trình duyệt<br><br>2\. Thử xóa cache: Ctrl+Shift+Del<br><br>3\. Gọi support: \_**\_**\_**\_**\_**<br><br>4\. IP server dự phòng: \_**\_**\_**\_ |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |

# **9\. BIÊN BẢN BÀN GIAO**

Sau khi hoàn thành tất cả các bước trên và 2 bên xác nhận hệ thống hoạt động đúng yêu cầu:

| **Thông tin bàn giao**             | **Nội dung**   |
| ---------------------------------- | -------------- |
| **Ngày bàn giao:**                 |                |
| **Địa điểm:**                      |                |
| **URL hệ thống:**                  |                |
| **Số lượng nhân viên đã tạo:**     |                |
| **Số thiết bị ZKTeco kết nối:**    |                |
| **Test cases đã pass:**            | /15 test cases |
| **Ghi chú / Vấn đề còn tồn đọng:** |                |

| **BÊN TRIỂN KHAI**<br><br>Họ tên: Nguyễn Phan Anh Minh<br><br>Chức vụ: PM & Dev Lead<br><br>Ngày ký: \_**/\_**/2026<br><br>Chữ ký: \_**\_**\_**\_**\_**\_**\_ | **BÊN TIẾP NHẬN (KHÁCH HÀNG)**<br><br>Họ tên: \_**\_**\_**\_**\_**\_**\__<br><br>Chức vụ: \_**\_**\_**\_**\_**\_**_<br><br>Ngày ký: \_**/\_**/2026<br><br>Chữ ký: \_**\_**\_**\_**\_**\_**\_ |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |