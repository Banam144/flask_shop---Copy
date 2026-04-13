# ============================================================
# APP.PY - FLASK SHOP
# ============================================================
# Ứng dụng web bán hàng trực tuyến
# Chạy local bằng Flask + SQLite
# ============================================================

import os
from flask import Flask, render_template
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from models import db, User
from forms import *

# Cấu hình app
def create_app():
    app = Flask(__name__)

    # Cấu hình secret key (cần thiết cho CSRF và session)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'

    # Cấu hình database SQLite
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'instance', 'shop.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    # Cấu hình upload
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max
    app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'static', 'images')

    # Khởi tạo extensions
    db.init_app(app)

    # CSRF Protection
    csrf = CSRFProtect()
    csrf.init_app(app)

    # Login Manager
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Vui lòng đăng nhập để tiếp tục.'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Đăng ký blueprints
    from routes.auth import auth_bp
    from routes.main import main_bp
    from routes.products import products_bp
    from routes.admin import admin_bp
    from routes.orders import orders_bp
    from routes.api_docs import api_docs_bp
    from routes.wallet import wallet_bp
    from routes.account import account_bp
    from api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(api_docs_bp)
    app.register_blueprint(wallet_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(api_bp)

    # Trang lỗi tùy chỉnh
    @app.errorhandler(404)
    def not_found(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500

    return app


# Tạo database và seed data
def migrate_db(app):
    """Migrate database - thêm cột mới nếu chưa có"""
    with app.app_context():
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        table_names = inspector.get_table_names()

        if 'wallet_transactions' in table_names:
            columns = [c['name'] for c in inspector.get_columns('wallet_transactions')]
            if 'expired_at' not in columns:
                print('  → Đang thêm cột expired_at vào wallet_transactions...')
                try:
                    db.session.execute(db.text(
                        'ALTER TABLE wallet_transactions ADD COLUMN expired_at TIMESTAMP'
                    ))
                    db.session.commit()
                    print('  ✓ Thêm cột expired_at thành công')
                except Exception as e:
                    db.session.rollback()
                    print(f'  ⚠ Không thể thêm cột: {e}')

        if 'api_keys' not in table_names or 'login_history' not in table_names:
            try:
                db.create_all()
                print('  ✓ Đã kiểm tra và tạo bảng account mới')
            except Exception as e:
                db.session.rollback()
                print(f'  ⚠ Không thể tạo bảng account: {e}')


def init_db(app):
    """Khởi tạo database và tạo dữ liệu mẫu"""
    with app.app_context():
        # Tạo bảng
        db.create_all()

        # Migrate database nếu cần
        migrate_db(app)

        # Kiểm tra đã có dữ liệu chưa
        if User.query.first() is None:
            print('Đang tạo dữ liệu mẫu...')
            seed_data()
            print('Hoàn tất tạo dữ liệu mẫu!')


def seed_data():
    """Tạo dữ liệu mẫu"""
    from models import Product

    # Tạo tài khoản admin
    admin = User(
        username='admin',
        email='admin@shop.com',
        role='admin',
        is_active=True,
        balance=0
    )
    admin.set_password('admin123')
    db.session.add(admin)

    # Tạo vài user mẫu
    users_data = [
        {'username': 'user1', 'email': 'user1@example.com', 'password': 'user123'},
        {'username': 'user2', 'email': 'user2@example.com', 'password': 'user123'},
        {'username': 'nguyenvana', 'email': 'nva@example.com', 'password': 'user123'},
    ]

    for udata in users_data:
        user = User(
            username=udata['username'],
            email=udata['email'],
            role='user',
            is_active=True
        )
        user.set_password(udata['password'])
        db.session.add(user)

    # Tạo sản phẩm mẫu
    products_data = [
        {
            'name': 'Laptop Dell Inspiron 15',
            'description': 'Laptop văn phòng, CPU Intel Core i5, RAM 8GB, SSD 256GB. Phù hợp cho công việc và học tập.',
            'price': 15990000,
            'stock': 25,
            'category': 'Laptop',
            'image': 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400'
        },
        {
            'name': 'Điện thoại iPhone 15 Pro',
            'description': 'Điện thoại flagship của Apple với chip A17 Pro, camera 48MP, màn hình Super Retina XDR.',
            'price': 28990000,
            'stock': 15,
            'category': 'Điện thoại',
            'image': 'https://images.unsplash.com/photo-1695048133142-1a20484d2569?w=400'
        },
        {
            'name': 'Tai nghe AirPods Pro 2',
            'description': 'Tai nghe không dây chống ồn chủ động, pin 6 giờ, sạc MagSafe.',
            'price': 5990000,
            'stock': 40,
            'category': 'Phụ kiện',
            'image': 'https://images.unsplash.com/photo-1600294037681-c80b4cb5b434?w=400'
        },
        {
            'name': 'Smart Watch Samsung Galaxy Watch 6',
            'description': 'Đồng hồ thông minh với màn hình AMOLED, theo dõi sức khỏe, GPS tích hợp.',
            'price': 8990000,
            'stock': 20,
            'category': 'Đồng hồ',
            'image': 'https://images.unsplash.com/photo-1579586337278-3befd40fd17a?w=400'
        },
        {
            'name': 'Máy tính bảng iPad Air M2',
            'description': 'Tablet mạnh mẽ với chip M2, màn hình 10.9 inch, hỗ trợ Apple Pencil.',
            'price': 18490000,
            'stock': 12,
            'category': 'Tablet',
            'image': 'https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?w=400'
        },
        {
            'name': 'Bàn phím cơ Keychron K8',
            'description': 'Bàn phím cơ không dây, switch Gateron, layout TKL, pin 4000mAh.',
            'price': 2890000,
            'stock': 35,
            'category': 'Phụ kiện',
            'image': 'https://images.unsplash.com/photo-1618384887929-16ec33fab9ef?w=400'
        },
        {
            'name': 'Chuột Logitech MX Master 3S',
            'description': 'Chuột không dây cao cấp, sensor 8000 DPI, cuộn MagSpeed, kết nối đa thiết bị.',
            'price': 2490000,
            'stock': 30,
            'category': 'Phụ kiện',
            'image': 'https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?w=400'
        },
        {
            'name': 'Màn hình LG UltraWide 29"',
            'description': 'Màn hình ultrawide 29 inch, độ phân giải WFHD, tấm nền IPS, 100Hz.',
            'price': 6990000,
            'stock': 18,
            'category': 'Màn hình',
            'image': 'https://images.unsplash.com/photo-1527443224154-c4a3942d3acf?w=400'
        },
        {
            'name': 'Loa JBL Flip 6',
            'description': 'Loa bluetooth di động, công suất 30W, chống nước IPX7, pin 12 giờ.',
            'price': 3490000,
            'stock': 45,
            'category': 'Âm thanh',
            'image': 'https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?w=400'
        },
        {
            'name': 'Ổ cứng SSD Samsung 1TB',
            'description': 'Ổ cứng SSD gắn ngoài, tốc độ đọc 1050MB/s, giao diện USB-C.',
            'price': 2190000,
            'stock': 50,
            'category': 'Lưu trữ',
            'image': 'https://images.unsplash.com/photo-1597872200969-2b65d56bd16b?w=400'
        },
    ]

    for pdata in products_data:
        product = Product(**pdata)
        db.session.add(product)

    db.session.commit()
    print('  ✓ Tạo admin: admin / admin123')
    print('  ✓ Tạo 3 user mẫu')
    print('  ✓ Tạo 10 sản phẩm mẫu')


# Khởi chạy ứng dụng
if __name__ == '__main__':
    app = create_app()

    # Khởi tạo database và migrate nếu cần
    init_db(app)

    # Chạy server
    print('\n' + '='*50)
    print('  FLASK SHOP - Ứng dụng bán hàng trực tuyến')
    print('='*50)
    print('  Truy cập: http://127.0.0.1:5000')
    print('  Admin: http://127.0.0.1:5000/admin')
    print('  Tài khoản: admin / admin123')
    print('='*50 + '\n')

    app.run(debug=True, host='127.0.0.1', port=5000)
