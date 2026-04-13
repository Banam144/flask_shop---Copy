# NguyenMMO - Ứng dụng bán hàng trực tuyến

Một ứng dụng web bán hàng trực tuyến sử dụng Flask, SQLite và Bootstrap 5.

## 📁 Cấu trúc thư mục

```
flask_shop/
├── app.py                 # File chính khởi chạy ứng dụng
├── models.py              # Định nghĩa các bảng database
├── forms.py              # Form validation
├── requirements.txt       # Danh sách thư viện
├── instance/             # Thư mục chứa database SQLite
├── routes/               # Các route web
│   ├── __init__.py
│   ├── auth.py           # Đăng ký, đăng nhập, đăng xuất
│   ├── main.py          # Trang chủ, giới thiệu
│   ├── products.py      # Danh sách, chi tiết, mua hàng
│   ├── admin.py         # Dashboard, quản lý user/sản phẩm/đơn hàng
│   ├── orders.py        # Lịch sử mua hàng của user
│   └── api_docs.py      # Tài liệu API
├── api/                  # Các API endpoint (JSON)
│   └── __init__.py
├── templates/            # Template HTML (Jinja2)
│   ├── base.html
│   ├── home.html
│   ├── about.html
│   ├── api_docs.html
│   ├── auth/             # Template đăng nhập/đăng ký
│   ├── products/         # Template sản phẩm
│   ├── admin/            # Template trang admin
│   ├── orders/           # Template đơn hàng
│   └── errors/           # Template trang lỗi
└── static/               # CSS, JS, hình ảnh
    ├── css/
    └── images/
```

## ✨ Tính năng

### Người dùng
- ✅ Đăng ký tài khoản (username, email, password hash)
- ✅ Đăng nhập/đăng xuất
- ✅ Xem danh sách sản phẩm, tìm kiếm, lọc theo danh mục
- ✅ Xem chi tiết sản phẩm
- ✅ Mua hàng (yêu cầu đăng nhập)
- ✅ Xem lịch sử đơn hàng

### Quản trị (Admin)
- ✅ Dashboard với thống kê
- ✅ Quản lý user (thêm, sửa, xóa, khóa/mở khóa)
- ✅ Quản lý sản phẩm (CRUD đầy đủ)
- ✅ Quản lý đơn hàng (xem, cập nhật trạng thái)
- ✅ Top sản phẩm bán chạy, top khách hàng

### API
- ✅ API Xác thực (đăng ký, đăng nhập, đăng xuất)
- ✅ API User (CRUD - chỉ admin)
- ✅ API Sản phẩm (CRUD - chỉ admin)
- ✅ API Đơn hàng (tạo, xem)
- ✅ API Thống kê (chỉ admin)
- ✅ Tài liệu API trực tuyến

## 🚀 Cách chạy

### 1. Tạo môi trường ảo

**Windows (PowerShell):**
```powershell
cd flask_shop
python -m venv venv
.\venv\Scripts\Activate
```

**Windows (CMD):**
```
cd flask_shop
python -m venv venv
venv\Scripts\activate.bat
```

### 2. Cài đặt thư viện

```bash
pip install -r requirements.txt
```

### 3. Chạy ứng dụng

```bash
python app.py
```

Ứng dụng sẽ:
- Tự động tạo database SQLite
- Tự động seed dữ liệu mẫu
- Khởi chạy server tại `http://127.0.0.1:5000`

### 4. Truy cập ứng dụng

- **Website:** http://127.0.0.1:5000
- **Admin:** http://127.0.0.1:5000/admin
- **Tài liệu API:** http://127.0.0.1:5000/api-docs

## 👤 Tài khoản demo

| Vai trò | Username | Password |
|---------|----------|----------|
| Admin  | admin    | admin123 |
| User   | user1    | user123  |
| User   | user2    | user123  |
| User   | nguyenvana | user123 |

## 📦 Dữ liệu mẫu

Khi chạy lần đầu, ứng dụng sẽ tạo:
- 1 tài khoản admin
- 3 tài khoản user
- 10 sản phẩm mẫu thuộc các danh mục: Laptop, Điện thoại, Phụ kiện, Đồng hồ, Tablet, Màn hình, Âm thanh, Lưu trữ

## 🔧 Công nghệ sử dụng

- **Backend:** Python 3.x, Flask 3.0
- **Database:** SQLite, SQLAlchemy ORM
- **Authentication:** Flask-Login, Werkzeug security
- **Forms:** Flask-WTF, WTForms
- **Frontend:** Bootstrap 5, Bootstrap Icons
- **Charts:** Chart.js (nếu cần mở rộng)

## 📝 Mô tả các phần code

### `app.py`
- Khởi tạo Flask app với cấu hình database, secret key
- Đăng ký tất cả blueprints
- Hàm `seed_data()` tạo dữ liệu mẫu khi chạy lần đầu

### `models.py`
- `User`: Bảng người dùng (username, email, password_hash, role, is_active)
- `Product`: Bảng sản phẩm (name, description, price, stock, category, image)
- `Order`: Bảng đơn hàng (user_id, total_amount, status)
- `OrderItem`: Chi tiết đơn hàng (order_id, product_id, quantity, price_at_purchase)

### `forms.py`
- Sử dụng WTForms để validate dữ liệu
- Kiểm tra trùng lặp username/email khi đăng ký
- Validate số lượng mua, giá tiền

### Routes
- **auth.py**: Đăng ký, đăng nhập, đăng xuất với Flask-Login
- **products.py**: Danh sách, chi tiết, mua hàng với kiểm tra tồn kho
- **admin.py**: CRUD user/sản phẩm/đơn hàng, dashboard thống kê
- **orders.py**: Lịch sử đơn hàng của user
- **api_docs.py**: Trang tài liệu API

### API
- Trả về JSON với format: `{ success, message, data }`
- Mã lỗi HTTP: 200, 201, 400, 401, 403, 404, 409, 500
- Phân quyền: decorator `admin_required` và `login_required`

## 🔒 Bảo mật

- Mật khẩu được hash bằng Werkzeug (không lưu plain text)
- CSRF Protection bằng Flask-WTF
- Phân quyền rõ ràng: decorator `@admin_required` chặn truy cập trái phép
- Kiểm tra tồn kho trước khi đặt hàng
- Không cho mua khi chưa đăng nhập

## 📄 License

MIT License - Sử dụng tự do cho mục đích học tập.
