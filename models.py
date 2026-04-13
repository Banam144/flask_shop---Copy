# ============================================================
# MÔ HÌNH CƠ SỞ DỮ LIỆU
# ============================================================
# File này chứa định nghĩa tất cả các bảng trong database
# Bao gồm: User, Product, Order, OrderItem
# ============================================================

from datetime import datetime
import secrets
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Bảng người dùng - lưu thông tin tài khoản"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')  # 'user' hoặc 'admin'
    is_active = db.Column(db.Boolean, default=True)  # True = hoạt động, False = bị khóa
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Liên kết với đơn hàng
    balance = db.Column(db.Float, default=0)  # Số dư ví (VND)
    orders = db.relationship('Order', backref='user', lazy=True, cascade='all, delete-orphan')
    wallet_transactions = db.relationship('WalletTransaction', backref='user', lazy=True, cascade='all, delete-orphan')
    api_keys = db.relationship('ApiKey', backref='user', lazy=True, cascade='all, delete-orphan')
    login_histories = db.relationship('LoginHistory', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        """Mã hóa mật khẩu bằng hash (không lưu plain text)"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Kiểm tra mật khẩu"""
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        """Kiểm tra có phải admin không"""
        return self.role == 'admin'

    def __repr__(self):
        return f'<User {self.username}>'


class Product(db.Model):
    """Bảng sản phẩm - lưu thông tin hàng hóa"""
    __tablename__ = 'products'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)  # Đơn vị: VND
    stock = db.Column(db.Integer, nullable=False, default=0)  # Số lượng tồn kho
    image = db.Column(db.String(255), nullable=True)  # Đường dẫn ảnh
    category = db.Column(db.String(100), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Liên kết với chi tiết đơn hàng
    order_items = db.relationship('OrderItem', backref='product', lazy=True)

    def is_in_stock(self):
        """Kiểm tra còn hàng không"""
        return self.stock > 0

    def __repr__(self):
        return f'<Product {self.name}>'


class Order(db.Model):
    """Bảng đơn hàng - lưu thông tin mỗi lần mua hàng"""
    __tablename__ = 'orders'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)  # Tổng tiền
    status = db.Column(db.String(50), nullable=False, default='pending')  # pending, confirmed, shipped, delivered, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Liên kết với chi tiết đơn hàng
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')

    @property
    def order_code(self):
        """Mã đơn hàng dạng đẹp: ORD-00001"""
        return f'ORD-{self.id:05d}'

    def __repr__(self):
        return f'<Order {self.order_code}>'


class OrderItem(db.Model):
    """Bảng chi tiết đơn hàng - lưu từng sản phẩm trong một đơn hàng"""
    __tablename__ = 'order_items'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    product_name = db.Column(db.String(200), nullable=False)  # Lưu tên tại thời điểm mua
    quantity = db.Column(db.Integer, nullable=False)
    price_at_purchase = db.Column(db.Float, nullable=False)  # Lưu giá tại thời điểm mua
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def subtotal(self):
        """Thành tiền của sản phẩm này"""
        return self.quantity * self.price_at_purchase

    def __repr__(self):
        return f'<OrderItem {self.product_name} x {self.quantity}>'


class WalletTransaction(db.Model):
    """Bảng giao dịch ví - lưu lịch sử nạp tiền"""
    __tablename__ = 'wallet_transactions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)  # Số tiền nạp (VND)
    description = db.Column(db.String(50), nullable=False)  # Nội dung chuyển khoản (random 10 ký tự)
    qr_url = db.Column(db.String(500), nullable=True)  # URL ảnh QR VietQR
    qr_data = db.Column(db.String(1000), nullable=True)  # Dữ liệu QR (base64 hoặc URL)
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending, completed, cancelled, expired
    transaction_ref = db.Column(db.String(100), nullable=True)  # Mã tham chiếu giao dịch
    expired_at = db.Column(db.DateTime, nullable=True)  # Thời gian hết hạn (5 phút)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def transaction_code(self):
        """Mã giao dịch dạng đẹp: DEP-00001"""
        return f'DEP-{self.id:05d}'

    @property
    def is_expired(self):
        """Kiểm tra đã hết hạn chưa"""
        if self.status != 'pending':
            return False
        if self.expired_at and datetime.utcnow() > self.expired_at:
            return True
        return False

    @property
    def time_remaining(self):
        """Thời gian còn lại (giây)"""
        if not self.expired_at:
            return 0
        remaining = (self.expired_at - datetime.utcnow()).total_seconds()
        return max(0, int(remaining))

    def __repr__(self):
        return f'<WalletTransaction {self.transaction_code}>'


class ApiKey(db.Model):
    """Bảng API key của người dùng"""
    __tablename__ = 'api_keys'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    key_hash = db.Column(db.String(255), nullable=False)
    key_prefix = db.Column(db.String(16), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    last_used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    @staticmethod
    def generate_key():
        return f"sk_live_{secrets.token_urlsafe(32)}"

    @staticmethod
    def hash_key(key):
        return generate_password_hash(key)

    def verify_key(self, key):
        return check_password_hash(self.key_hash, key)

    def __repr__(self):
        return f'<ApiKey {self.name}>'


class LoginHistory(db.Model):
    """Bảng lưu lịch sử đăng nhập"""
    __tablename__ = 'login_history'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    user_agent = db.Column(db.Text, nullable=True)
    login_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return f'<LoginHistory user_id={self.user_id}>'
