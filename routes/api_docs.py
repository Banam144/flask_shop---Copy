# ============================================================
# ROUTE: TÀI LIỆU API
# ============================================================
# Trang web hiển thị tài liệu API của hệ thống
# ============================================================

from flask import Blueprint, render_template

api_docs_bp = Blueprint('api_docs', __name__, url_prefix='/api-docs')


@api_docs_bp.route('/')
def api_docs():
    """Trang tài liệu API"""
    return render_template('api_docs.html')
