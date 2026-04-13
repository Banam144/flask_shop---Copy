# ============================================================
# ROUTE: CHỨC NĂNG CHÍNH (MAIN)
# ============================================================
# Chứa các route: trang chủ, giới thiệu
# ============================================================

from flask import Blueprint, render_template, request
from models import db, Product

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def home():
    """Trang chủ - hiển thị danh sách sản phẩm"""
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

    return render_template('home.html',
                           products=products,
                           categories=categories,
                           selected_category=category,
                           search_query=search)


@main_bp.route('/about')
def about():
    """Trang giới thiệu"""
    return render_template('about.html')
