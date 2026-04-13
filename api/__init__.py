# ============================================================
# API ROUTES - JSON ENDPOINTS
# ============================================================
# Cung cấp API dạng JSON cho các chức năng chính
# Mỗi response đều có format: { success, message, data }
# ============================================================

from datetime import datetime, timedelta
import random
import string
from flask import Blueprint, request, jsonify, g
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, Product, Order, OrderItem, WalletTransaction, ApiKey
from sqlalchemy import func

api_bp = Blueprint('api', __name__, url_prefix='/api')

EXPIRY_MINUTES = 5


# ==================== HELPER FUNCTIONS ====================

def success_response(message='Thành công', data=None, status_code=200):
    """Response thành công"""
    response = {
        'success': True,
        'message': message,
        'data': data
    }
    return jsonify(response), status_code


def error_response(message='Đã xảy ra lỗi', status_code=400):
    """Response lỗi"""
    response = {
        'success': False,
        'message': message,
        'data': None
    }
    return jsonify(response), status_code


def admin_required_api(f):
    """Decorator kiểm tra quyền admin cho API"""
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_auth_user()
        if not user or not getattr(user, 'id', None):
            return error_response('Vui lòng đăng nhập', 401)
        if not user.is_admin():
            return error_response('Bạn không có quyền truy cập', 403)
        return f(*args, **kwargs)
    return decorated


def login_required_api(f):
    """Decorator kiểm tra đăng nhập cho API"""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return error_response('Vui lòng đăng nhập', 401)
        return f(*args, **kwargs)
    return decorated


def login_or_api_key_required(f):
    """Decorator cho phép auth bằng session hoặc API key"""
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.is_authenticated:
            g.api_user = current_user
            return f(*args, **kwargs)

        auth_header = (request.headers.get('Authorization') or '').strip()
        if not auth_header.startswith('Bearer '):
            return error_response('Vui lòng đăng nhập hoặc cung cấp API key', 401)

        raw_key = auth_header[len('Bearer '):].strip()
        if not raw_key:
            return error_response('API key không hợp lệ', 401)

        key_prefix = raw_key[:16]
        candidate_keys = ApiKey.query.filter_by(
            key_prefix=key_prefix,
            is_active=True
        ).all()

        matched_key = None
        for key in candidate_keys:
            if key.verify_key(raw_key):
                matched_key = key
                break

        if not matched_key or not matched_key.user.is_active:
            return error_response('API key không hợp lệ hoặc đã bị thu hồi', 401)

        matched_key.last_used_at = datetime.utcnow()
        db.session.commit()

        g.api_user = matched_key.user
        return f(*args, **kwargs)
    return decorated


def get_auth_user():
    """Lấy user đã xác thực (session hoặc API key)"""
    return getattr(g, 'api_user', current_user)


# ==================== AUTH API ====================

@api_bp.route('/auth/register', methods=['POST'])
def api_register():
    """API đăng ký tài khoản mới"""
    data = request.get_json()

    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')

    # Validate
    if not username or len(username) < 3:
        return error_response('Tên đăng nhập phải ít nhất 3 ký tự', 400)
    if not email or '@' not in email:
        return error_response('Email không hợp lệ', 400)
    if not password or len(password) < 6:
        return error_response('Mật khẩu phải ít nhất 6 ký tự', 400)

    # Kiểm tra trùng
    if User.query.filter_by(username=username).first():
        return error_response('Tên đăng nhập đã tồn tại', 409)
    if User.query.filter_by(email=email).first():
        return error_response('Email đã được sử dụng', 409)

    try:
        user = User(
            username=username,
            email=email,
            role='user',
            is_active=True
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        return success_response('Đăng ký thành công', {
            'id': user.id,
            'username': user.username,
            'email': user.email
        }, 201)
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi khi đăng ký', 500)


@api_bp.route('/auth/login', methods=['POST'])
def api_login():
    """API đăng nhập"""
    data = request.get_json()

    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return error_response('Vui lòng nhập đầy đủ thông tin', 400)

    user = User.query.filter(
        (User.username == username) | (User.email == username)
    ).first()

    if not user or not user.check_password(password):
        return error_response('Tên đăng nhập hoặc mật khẩu không đúng', 401)

    if not user.is_active:
        return error_response('Tài khoản đã bị khóa', 403)

    return success_response('Đăng nhập thành công', {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role
    })


@api_bp.route('/auth/logout', methods=['POST'])
@login_required_api
def api_logout():
    """API đăng xuất"""
    from flask_login import logout_user
    logout_user()
    return success_response('Đăng xuất thành công')


@api_bp.route('/auth/me', methods=['GET'])
@login_or_api_key_required
def api_me():
    """API lấy thông tin user hiện tại"""
    user = get_auth_user()
    return success_response(data={
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'is_active': user.is_active
    })


# ==================== USER API ====================

@api_bp.route('/users', methods=['GET'])
@login_or_api_key_required
@admin_required_api
def api_get_users():
    """API lấy danh sách user (admin)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(data={
        'items': [{'id': u.id, 'username': u.username, 'email': u.email,
                   'role': u.role, 'is_active': u.is_active,
                   'created_at': u.created_at.isoformat()} for u in users.items],
        'total': users.total,
        'page': users.page,
        'pages': users.pages
    })


@api_bp.route('/users/<int:user_id>', methods=['GET'])
@login_or_api_key_required
@admin_required_api
def api_get_user(user_id):
    """API lấy chi tiết user (admin)"""
    user = User.query.get(user_id)
    if not user:
        return error_response('User không tồn tại', 404)

    return success_response(data={
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'is_active': user.is_active,
        'created_at': user.created_at.isoformat()
    })


@api_bp.route('/users', methods=['POST'])
@login_or_api_key_required
@admin_required_api
def api_create_user():
    """API tạo user mới (admin)"""
    data = request.get_json()

    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    role = data.get('role', 'user')

    if not username or not email or not password:
        return error_response('Vui lòng nhập đầy đủ thông tin', 400)

    if User.query.filter_by(username=username).first():
        return error_response('Tên đăng nhập đã tồn tại', 409)
    if User.query.filter_by(email=email).first():
        return error_response('Email đã được sử dụng', 409)

    try:
        user = User(username=username, email=email, role=role, is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        return success_response('Tạo user thành công', {
            'id': user.id, 'username': user.username, 'email': user.email, 'role': user.role
        }, 201)
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


@api_bp.route('/users/<int:user_id>', methods=['PUT'])
@login_or_api_key_required
@admin_required_api
def api_update_user(user_id):
    """API cập nhật user (admin)"""
    user = User.query.get(user_id)
    if not user:
        return error_response('User không tồn tại', 404)

    data = request.get_json()
    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    if 'username' in data:
        existing = User.query.filter(User.username == data['username'], User.id != user_id).first()
        if existing:
            return error_response('Tên đăng nhập đã tồn tại', 409)
        user.username = data['username']

    if 'email' in data:
        existing = User.query.filter(User.email == data['email'], User.id != user_id).first()
        if existing:
            return error_response('Email đã được sử dụng', 409)
        user.email = data['email']

    if 'password' in data and data['password']:
        user.set_password(data['password'])

    if 'role' in data:
        user.role = data['role']

    if 'is_active' in data:
        user.is_active = data['is_active']

    try:
        db.session.commit()
        return success_response('Cập nhật thành công', {
            'id': user.id, 'username': user.username, 'email': user.email, 'role': user.role
        })
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


@api_bp.route('/users/<int:user_id>', methods=['DELETE'])
@login_or_api_key_required
@admin_required_api
def api_delete_user(user_id):
    """API xóa user (admin)"""
    user = User.query.get(user_id)
    if not user:
        return error_response('User không tồn tại', 404)

    if user.id == get_auth_user().id:
        return error_response('Không thể xóa tài khoản của chính mình', 403)

    try:
        db.session.delete(user)
        db.session.commit()
        return success_response('Xóa user thành công')
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


@api_bp.route('/users/<int:user_id>/toggle-status', methods=['POST'])
@login_or_api_key_required
@admin_required_api
def api_toggle_user_status(user_id):
    """API khóa/mở khóa user (admin)"""
    user = User.query.get(user_id)
    if not user:
        return error_response('User không tồn tại', 404)

    if user.id == get_auth_user().id:
        return error_response('Không thể khóa tài khoản của chính mình', 403)

    user.is_active = not user.is_active
    try:
        db.session.commit()
        return success_response(f"Tài khoản đã {'mở khóa' if user.is_active else 'khóa'}", {
            'is_active': user.is_active
        })
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


# ==================== PRODUCT API ====================

@api_bp.route('/products', methods=['GET'])
def api_get_products():
    """API lấy danh sách sản phẩm"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    category = request.args.get('category')
    search = request.args.get('search')

    query = Product.query
    if category:
        query = query.filter(Product.category == category)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))

    products = query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(data={
        'items': [{
            'id': p.id, 'name': p.name, 'description': p.description,
            'price': p.price, 'stock': p.stock, 'image': p.image,
            'category': p.category, 'created_at': p.created_at.isoformat()
        } for p in products.items],
        'total': products.total,
        'page': products.page,
        'pages': products.pages
    })


@api_bp.route('/products/<int:product_id>', methods=['GET'])
def api_get_product(product_id):
    """API lấy chi tiết sản phẩm"""
    product = Product.query.get(product_id)
    if not product:
        return error_response('Sản phẩm không tồn tại', 404)

    return success_response(data={
        'id': product.id,
        'name': product.name,
        'description': product.description,
        'price': product.price,
        'stock': product.stock,
        'image': product.image,
        'category': product.category,
        'is_in_stock': product.is_in_stock(),
        'created_at': product.created_at.isoformat()
    })


@api_bp.route('/products', methods=['POST'])
@login_or_api_key_required
@admin_required_api
def api_create_product():
    """API tạo sản phẩm mới (admin)"""
    data = request.get_json()

    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    name = data.get('name', '').strip()
    price = data.get('price')
    stock = data.get('stock', 0)

    if not name or not price:
        return error_response('Vui lòng nhập tên và giá sản phẩm', 400)

    try:
        product = Product(
            name=name,
            description=data.get('description', ''),
            price=float(price),
            stock=int(stock),
            category=data.get('category'),
            image=data.get('image')
        )
        db.session.add(product)
        db.session.commit()

        return success_response('Tạo sản phẩm thành công', {
            'id': product.id, 'name': product.name, 'price': product.price
        }, 201)
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


@api_bp.route('/products/<int:product_id>', methods=['PUT'])
@login_or_api_key_required
@admin_required_api
def api_update_product(product_id):
    """API cập nhật sản phẩm (admin)"""
    product = Product.query.get(product_id)
    if not product:
        return error_response('Sản phẩm không tồn tại', 404)

    data = request.get_json()
    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    if 'name' in data:
        product.name = data['name']
    if 'description' in data:
        product.description = data['description']
    if 'price' in data:
        product.price = float(data['price'])
    if 'stock' in data:
        product.stock = int(data['stock'])
    if 'category' in data:
        product.category = data['category']
    if 'image' in data:
        product.image = data['image']

    try:
        db.session.commit()
        return success_response('Cập nhật thành công', {
            'id': product.id, 'name': product.name, 'price': product.price
        })
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


@api_bp.route('/products/<int:product_id>', methods=['DELETE'])
@login_or_api_key_required
@admin_required_api
def api_delete_product(product_id):
    """API xóa sản phẩm (admin)"""
    product = Product.query.get(product_id)
    if not product:
        return error_response('Sản phẩm không tồn tại', 404)

    try:
        db.session.delete(product)
        db.session.commit()
        return success_response('Xóa sản phẩm thành công')
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi', 500)


# ==================== ORDER API ====================

@api_bp.route('/orders', methods=['POST'])
@login_or_api_key_required
def api_create_order():
    """API tạo đơn hàng (mua hàng)"""
    data = request.get_json()

    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)

    if not product_id:
        return error_response('Thiếu product_id', 400)

    product = Product.query.get(product_id)
    if not product:
        return error_response('Sản phẩm không tồn tại', 404)

    if quantity < 1:
        return error_response('Số lượng phải lớn hơn 0', 400)

    if quantity > product.stock:
        return error_response(f'Sản phẩm chỉ còn {product.stock} cái', 400)

    total = product.price * quantity
    user = get_auth_user()

    if user.balance < total:
        return error_response('Số dư không đủ cần nạp thêm', 400)

    try:
        order = Order(user_id=user.id, total_amount=total, status='pending')
        db.session.add(order)
        db.session.flush()

        order_item = OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            quantity=quantity,
            price_at_purchase=product.price
        )
        db.session.add(order_item)
        product.stock -= quantity
        user.balance -= total

        db.session.commit()

        return success_response('Đặt hàng thành công', {
            'order_id': order.id,
            'order_code': order.order_code,
            'total_amount': order.total_amount
        }, 201)
    except Exception as e:
        db.session.rollback()
        return error_response('Đã xảy ra lỗi khi tạo đơn hàng', 500)


@api_bp.route('/orders/my-orders', methods=['GET'])
@login_or_api_key_required
def api_my_orders():
    """API lấy lịch sử đơn hàng của user hiện tại"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    orders = Order.query.filter_by(user_id=get_auth_user().id).order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    return success_response(data={
        'items': [{
            'id': o.id,
            'order_code': o.order_code,
            'total_amount': o.total_amount,
            'status': o.status,
            'created_at': o.created_at.isoformat(),
            'items': [{
                'product_name': i.product_name,
                'quantity': i.quantity,
                'price_at_purchase': i.price_at_purchase,
                'subtotal': i.subtotal
            } for i in o.items]
        } for o in orders.items],
        'total': orders.total,
        'page': orders.page,
        'pages': orders.pages
    })


@api_bp.route('/orders/<int:order_id>', methods=['GET'])
@login_or_api_key_required
def api_order_detail(order_id):
    """API lấy chi tiết đơn hàng"""
    order = Order.query.filter_by(id=order_id, user_id=get_auth_user().id).first()
    if not order:
        # Thử lấy cho admin
        if get_auth_user().is_admin():
            order = Order.query.get(order_id)
        if not order:
            return error_response('Đơn hàng không tồn tại', 404)

    return success_response(data={
        'id': order.id,
        'order_code': order.order_code,
        'user_id': order.user_id,
        'total_amount': order.total_amount,
        'status': order.status,
        'created_at': order.created_at.isoformat(),
        'items': [{
            'product_name': i.product_name,
            'quantity': i.quantity,
            'price_at_purchase': i.price_at_purchase,
            'subtotal': i.subtotal
        } for i in order.items]
    })


@api_bp.route('/orders/all', methods=['GET'])
@login_or_api_key_required
@admin_required_api
def api_all_orders():
    """API lấy tất cả đơn hàng (admin)"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    orders = Order.query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(data={
        'items': [{
            'id': o.id,
            'order_code': o.order_code,
            'user_id': o.user_id,
            'username': o.user.username,
            'total_amount': o.total_amount,
            'status': o.status,
            'created_at': o.created_at.isoformat()
        } for o in orders.items],
        'total': orders.total,
        'page': orders.page,
        'pages': orders.pages
    })


# ==================== STATS API ====================

@api_bp.route('/stats', methods=['GET'])
@login_or_api_key_required
@admin_required_api
def api_stats():
    """API lấy thống kê (admin)"""
    total_users = User.query.count()
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.sum(Order.total_amount)).scalar() or 0

    # Top sản phẩm
    top_products = db.session.query(
        OrderItem.product_name,
        func.sum(OrderItem.quantity).label('total_sold'),
        func.sum(OrderItem.quantity * OrderItem.price_at_purchase).label('total_revenue')
    ).group_by(OrderItem.product_name).order_by(
        func.sum(OrderItem.quantity).desc()
    ).limit(5).all()

    # Top user
    top_users = db.session.query(
        User.username,
        func.sum(Order.total_amount).label('total_spent'),
        func.count(Order.id).label('order_count')
    ).join(Order).group_by(User.id).order_by(
        func.sum(Order.total_amount).desc()
    ).limit(5).all()

    return success_response(data={
        'total_users': total_users,
        'total_products': total_products,
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'top_products': [{'name': p[0], 'total_sold': p[1], 'total_revenue': p[2]} for p in top_products],
        'top_users': [{'username': u[0], 'total_spent': u[1], 'order_count': u[2]} for u in top_users]
    })


# ==================== WALLET API ====================

@api_bp.route('/wallet/create-qr', methods=['POST'])
@login_or_api_key_required
def api_wallet_create_qr():
    """
    API tạo mã QR VietQR để nạp tiền
    Dựa trên qr.py: dùng bank_id=970422, account_no=0002092885414
    Thời gian hết hạn: 5 phút
    """
    data = request.get_json()
    if not data:
        return error_response('Dữ liệu không hợp lệ', 400)

    try:
        amount = float(data.get('amount', 0))
    except (ValueError, TypeError):
        return error_response('Số tiền không hợp lệ', 400)

    if amount < 10000:
        return error_response('Số tiền tối thiểu 10,000 VND', 400)
    if amount > 9999999999999:
        return error_response('Số tiền quá lớn (tối đa 13 chữ số)', 400)

    # Tạo description ngẫu nhiên 10 ký tự có NDA đầu tiên
    description = 'NDA' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

    # Cấu hình VietQR (đúng như qr.py)
    MB_BANK_ID = "970422"           # Mã BIN ngân hàng MB Bank
    MB_ACCOUNT_NO = "0002092885414"  # Số tài khoản (có số 0 đầu)
    MB_ACCOUNT_NAME = "Nguyen Duy Anh"

    # Tạo URL QR theo format VietQR
    template = "compact2"
    qr_url = f"https://img.vietqr.io/image/{MB_BANK_ID}-{MB_ACCOUNT_NO}-{template}.png"
    qr_url += f"?amount={int(amount)}&addInfo={description}&accountName={MB_ACCOUNT_NAME}"

    # Tính thời gian hết hạn (5 phút)
    expired_at = datetime.utcnow() + timedelta(minutes=EXPIRY_MINUTES)

    # Lưu giao dịch
    transaction = WalletTransaction(
        user_id=get_auth_user().id,
        amount=amount,
        description=description,
        qr_url=qr_url,
        status='pending',
        expired_at=expired_at
    )
    db.session.add(transaction)
    db.session.commit()

    return success_response('Tạo QR thành công', {
        'transaction_id': transaction.id,
        'transaction_code': transaction.transaction_code,
        'amount': amount,
        'description': description,
        'qr_url': qr_url,
        'bank_id': MB_BANK_ID,
        'account_no': MB_ACCOUNT_NO,
        'account_name': MB_ACCOUNT_NAME,
        'template': template,
        'expired_at': expired_at.isoformat(),
        'expiry_seconds': EXPIRY_MINUTES * 60
    }, 201)


@api_bp.route('/wallet/confirm-deposit/<int:transaction_id>', methods=['POST'])
@login_or_api_key_required
def api_wallet_confirm_deposit(transaction_id):
    """API xác nhận nạp tiền"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=get_auth_user().id
    ).first()

    if not transaction:
        return error_response('Giao dịch không tồn tại', 404)

    # Kiểm tra hết hạn
    if transaction.is_expired:
        transaction.status = 'expired'
        db.session.commit()
        return error_response('Giao dịch đã hết hạn', 400)

    if transaction.status != 'pending':
        return error_response('Giao dịch đã được xử lý', 400)

    transaction.status = 'completed'
    get_auth_user().balance += transaction.amount
    db.session.commit()

    return success_response('Nạp tiền thành công', {
        'transaction_code': transaction.transaction_code,
        'amount': transaction.amount,
        'new_balance': get_auth_user().balance
    })


@api_bp.route('/wallet/transactions', methods=['GET'])
@login_or_api_key_required
def api_wallet_transactions():
    """API lấy lịch sử giao dịch ví"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)

    from models import WalletTransaction
    transactions = WalletTransaction.query.filter_by(
        user_id=get_auth_user().id
    ).order_by(WalletTransaction.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return success_response(data={
        'items': [{
            'id': t.id,
            'transaction_code': t.transaction_code,
            'amount': t.amount,
            'description': t.description,
            'status': t.status,
            'created_at': t.created_at.isoformat()
        } for t in transactions.items],
        'total': transactions.total,
        'page': transactions.page,
        'pages': transactions.pages
    })


@api_bp.route('/wallet/balance', methods=['GET'])
@login_or_api_key_required
def api_wallet_balance():
    """API lấy số dư ví"""
    from models import WalletTransaction
    total_deposited = db.session.query(func.sum(WalletTransaction.amount)).filter(
        WalletTransaction.user_id == get_auth_user().id,
        WalletTransaction.status == 'completed'
    ).scalar() or 0

    return success_response(data={
        'balance': get_auth_user().balance,
        'total_deposited': total_deposited
    })
