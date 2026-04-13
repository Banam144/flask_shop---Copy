# ============================================================
# ROUTE: SẢN PHẨM (PRODUCTS)
# ============================================================
# Chứa các route: danh sách, chi tiết, mua hàng
# ============================================================

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Product, Order, OrderItem
from forms import BuyProductForm

products_bp = Blueprint('products', __name__, url_prefix='/products')


@products_bp.route('/')
def index():
    """Danh sách sản phẩm"""
    category = request.args.get('category')
    search = request.args.get('search')

    query = Product.query
    if category:
        query = query.filter(Product.category == category)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))

    products = query.order_by(Product.created_at.desc()).all()

    categories = db.session.query(Product.category).filter(
        Product.category.isnot(None)
    ).distinct().all()
    categories = [c[0] for c in categories if c[0]]

    return render_template('products/index.html',
                           products=products,
                           categories=categories,
                           selected_category=category,
                           search_query=search)


@products_bp.route('/<int:product_id>')
def detail(product_id):
    """Chi tiết sản phẩm"""
    product = Product.query.get_or_404(product_id)
    form = BuyProductForm()

    return render_template('products/detail.html', product=product, form=form)


@products_bp.route('/<int:product_id>/buy', methods=['POST'])
@login_required
def buy(product_id):
    """Mua sản phẩm"""
    product = Product.query.get_or_404(product_id)
    form = BuyProductForm()

    if form.validate_on_submit():
        quantity = form.quantity.data

        # Kiểm tra tồn kho
        if quantity > product.stock:
            flash(f'Sản phẩm "{product.name}" chỉ còn {product.stock} cái trong kho.', 'danger')
            return redirect(url_for('products.detail', product_id=product_id))

        # Tính tổng tiền
        total = product.price * quantity

        if current_user.balance < total:
            flash('Số dư không đủ cần nạp thêm', 'warning')
            return redirect(url_for('products.detail', product_id=product_id))

        # Tạo đơn hàng
        order = Order(
            user_id=current_user.id,
            total_amount=total,
            status='pending'
        )
        db.session.add(order)
        db.session.flush()  # Lấy ID của order

        # Tạo chi tiết đơn hàng
        order_item = OrderItem(
            order_id=order.id,
            product_id=product.id,
            product_name=product.name,
            quantity=quantity,
            price_at_purchase=product.price
        )
        db.session.add(order_item)

        # Trừ tồn kho
        product.stock -= quantity
        current_user.balance -= total

        try:
            db.session.commit()
            flash(f'Đặt hàng thành công! Mã đơn: {order.order_code}', 'success')
            return redirect(url_for('orders.my_orders'))
        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi khi đặt hàng. Vui lòng thử lại.', 'danger')

    # Nếu form không hợp lệ
    for field, errors in form.errors.items():
        for error in errors:
            flash(f'{getattr(form, field).label.text}: {error}', 'danger')

    return redirect(url_for('products.detail', product_id=product_id))
