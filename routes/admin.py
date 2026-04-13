# ============================================================
# ROUTE: QUẢN TRỊ (ADMIN)
# ============================================================
# Chứa các route: dashboard, quản lý user, quản lý sản phẩm
# ============================================================

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, Product, Order, OrderItem
from forms import UserForm, ProductForm
from sqlalchemy import func

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def admin_required(f):
    """Decorator kiểm tra quyền admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Vui lòng đăng nhập.', 'warning')
            return redirect(url_for('auth.login'))
        if not current_user.is_admin():
            flash('Bạn không có quyền truy cập trang này.', 'danger')
            return redirect(url_for('main.home'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== DASHBOARD ====================

@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    """Trang dashboard - thống kê tổng quan"""
    # Thống kê cơ bản
    total_users = User.query.count()
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.sum(Order.total_amount)).scalar() or 0

    # Top sản phẩm bán chạy
    top_products = db.session.query(
        OrderItem.product_name,
        func.sum(OrderItem.quantity).label('total_sold'),
        func.sum(OrderItem.quantity * OrderItem.price_at_purchase).label('total_revenue')
    ).group_by(OrderItem.product_name).order_by(
        func.sum(OrderItem.quantity).desc()
    ).limit(5).all()

    # Top user mua nhiều nhất
    top_users = db.session.query(
        User.username,
        func.sum(Order.total_amount).label('total_spent'),
        func.count(Order.id).label('order_count')
    ).join(Order).group_by(User.id).order_by(
        func.sum(Order.total_amount).desc()
    ).limit(5).all()

    # Đơn hàng gần đây
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()

    return render_template('admin/dashboard.html',
                           total_users=total_users,
                           total_products=total_products,
                           total_orders=total_orders,
                           total_revenue=total_revenue,
                           top_products=top_products,
                           top_users=top_users,
                           recent_orders=recent_orders)


# ==================== USER MANAGEMENT ====================

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """Danh sách tất cả user"""
    page = request.args.get('page', 1, type=int)
    per_page = 10

    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('admin/users.html', users=users)


@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_user():
    """Thêm user mới"""
    form = UserForm()

    if form.validate_on_submit():
        # Kiểm tra trùng username/email
        if User.query.filter_by(username=form.username.data).first():
            flash('Tên đăng nhập đã tồn tại.', 'danger')
            return render_template('admin/user_form.html', form=form, action='add')

        if User.query.filter_by(email=form.email.data).first():
            flash('Email đã tồn tại.', 'danger')
            return render_template('admin/user_form.html', form=form, action='add')

        user = User(
            username=form.username.data,
            email=form.email.data,
            role=form.role.data,
            is_active=form.is_active.data
        )

        # Chỉ set password nếu có nhập
        if form.password.data:
            user.set_password(form.password.data)

        try:
            db.session.add(user)
            db.session.commit()
            flash(f'Đã thêm user "{user.username}" thành công!', 'success')
            return redirect(url_for('admin.users'))
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi. Vui lòng thử lại.', 'danger')

    return render_template('admin/user_form.html', form=form, action='add')


@admin_bp.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    """Sửa user"""
    user = User.query.get_or_404(user_id)
    form = UserForm(obj=user)

    if form.validate_on_submit():
        # Kiểm tra trùng username (trừ user hiện tại)
        existing_username = User.query.filter(
            User.username == form.username.data,
            User.id != user_id
        ).first()
        if existing_username:
            flash('Tên đăng nhập đã tồn tại.', 'danger')
            return render_template('admin/user_form.html', form=form, action='edit', user=user)

        # Kiểm tra trùng email (trừ user hiện tại)
        existing_email = User.query.filter(
            User.email == form.email.data,
            User.id != user_id
        ).first()
        if existing_email:
            flash('Email đã tồn tại.', 'danger')
            return render_template('admin/user_form.html', form=form, action='edit', user=user)

        user.username = form.username.data
        user.email = form.email.data
        user.role = form.role.data
        user.is_active = form.is_active.data

        # Chỉ đổi password nếu có nhập mới
        if form.password.data:
            user.set_password(form.password.data)

        try:
            db.session.commit()
            flash(f'Đã cập nhật user "{user.username}"!', 'success')
            return redirect(url_for('admin.users'))
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi. Vui lòng thử lại.', 'danger')

    return render_template('admin/user_form.html', form=form, action='edit', user=user)


@admin_bp.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    """Xóa user"""
    user = User.query.get_or_404(user_id)

    # Không cho xóa chính mình
    if user.id == current_user.id:
        flash('Bạn không thể xóa tài khoản của chính mình.', 'danger')
        return redirect(url_for('admin.users'))

    try:
        db.session.delete(user)
        db.session.commit()
        flash(f'Đã xóa user "{user.username}".', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Đã xảy ra lỗi khi xóa user.', 'danger')

    return redirect(url_for('admin.users'))


@admin_bp.route('/users/toggle-status/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    """Khóa/mở khóa tài khoản user"""
    user = User.query.get_or_404(user_id)

    # Không cho khóa chính mình
    if user.id == current_user.id:
        flash('Bạn không thể khóa tài khoản của chính mình.', 'danger')
        return redirect(url_for('admin.users'))

    user.is_active = not user.is_active
    status_text = 'mở khóa' if user.is_active else 'khóa'

    try:
        db.session.commit()
        flash(f'Đã {status_text} tài khoản "{user.username}".', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Đã xảy ra lỗi.', 'danger')

    return redirect(url_for('admin.users'))


# ==================== PRODUCT MANAGEMENT ====================

@admin_bp.route('/products')
@login_required
@admin_required
def products():
    """Danh sách sản phẩm"""
    page = request.args.get('page', 1, type=int)
    per_page = 10

    products = Product.query.order_by(Product.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('admin/products.html', products=products)


@admin_bp.route('/products/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_product():
    """Thêm sản phẩm mới"""
    form = ProductForm()

    if form.validate_on_submit():
        product = Product(
            name=form.name.data,
            description=form.description.data,
            price=form.price.data,
            stock=form.stock.data,
            category=form.category.data,
            image=form.image.data
        )

        try:
            db.session.add(product)
            db.session.commit()
            flash(f'Đã thêm sản phẩm "{product.name}"!', 'success')
            return redirect(url_for('admin.products'))
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi. Vui lòng thử lại.', 'danger')

    return render_template('admin/product_form.html', form=form, action='add')


@admin_bp.route('/products/edit/<int:product_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_product(product_id):
    """Sửa sản phẩm"""
    product = Product.query.get_or_404(product_id)
    form = ProductForm(obj=product)

    if form.validate_on_submit():
        product.name = form.name.data
        product.description = form.description.data
        product.price = form.price.data
        product.stock = form.stock.data
        product.category = form.category.data
        product.image = form.image.data

        try:
            db.session.commit()
            flash(f'Đã cập nhật sản phẩm "{product.name}"!', 'success')
            return redirect(url_for('admin.products'))
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi. Vui lòng thử lại.', 'danger')

    return render_template('admin/product_form.html', form=form, action='edit', product=product)


@admin_bp.route('/products/delete/<int:product_id>', methods=['POST'])
@login_required
@admin_required
def delete_product(product_id):
    """Xóa sản phẩm"""
    product = Product.query.get_or_404(product_id)

    try:
        db.session.delete(product)
        db.session.commit()
        flash(f'Đã xóa sản phẩm "{product.name}".', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Đã xảy ra lỗi khi xóa sản phẩm.', 'danger')

    return redirect(url_for('admin.products'))


# ==================== ORDER MANAGEMENT ====================

@admin_bp.route('/orders')
@login_required
@admin_required
def orders():
    """Danh sách tất cả đơn hàng"""
    page = request.args.get('page', 1, type=int)
    per_page = 15

    orders = Order.query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('admin/orders.html', orders=orders)


@admin_bp.route('/orders/<int:order_id>')
@login_required
@admin_required
def order_detail(order_id):
    """Chi tiết đơn hàng"""
    order = Order.query.get_or_404(order_id)
    return render_template('admin/order_detail.html', order=order)


@admin_bp.route('/orders/update-status/<int:order_id>', methods=['POST'])
@login_required
@admin_required
def update_order_status(order_id):
    """Cập nhật trạng thái đơn hàng"""
    from forms import OrderStatusForm
    order = Order.query.get_or_404(order_id)
    form = OrderStatusForm()

    if form.validate_on_submit():
        order.status = form.status.data
        try:
            db.session.commit()
            flash(f'Đã cập nhật trạng thái đơn hàng "{order.order_code}".', 'success')
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi.', 'danger')

    return redirect(url_for('admin.order_detail', order_id=order_id))
