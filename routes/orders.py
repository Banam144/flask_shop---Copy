# ============================================================
# ROUTE: ĐƠN HÀNG (ORDERS)
# ============================================================
# Chứa các route: lịch sử mua hàng của user
# ============================================================

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, Order

orders_bp = Blueprint('orders', __name__, url_prefix='/orders')


@orders_bp.route('/my-orders')
@login_required
def my_orders():
    """Lịch sử mua hàng của user hiện tại"""
    page = request.args.get('page', 1, type=int)
    per_page = 10

    orders = Order.query.filter_by(user_id=current_user.id).order_by(
        Order.created_at.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)

    return render_template('orders/my_orders.html', orders=orders)


@orders_bp.route('/<int:order_id>')
@login_required
def order_detail(order_id):
    """Chi tiết đơn hàng"""
    order = Order.query.filter_by(
        id=order_id,
        user_id=current_user.id
    ).first_or_404()

    return render_template('orders/order_detail.html', order=order)
