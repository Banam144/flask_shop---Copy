# ============================================================
# ROUTE: VÍ & NẠP TIỀN (WALLET)
# ============================================================
# Chứa các route: nạp tiền, lịch sử giao dịch, tạo VietQR
# ============================================================

import random
import string
import requests
from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, make_response
from flask_login import login_required, current_user
from models import db, WalletTransaction
from urllib.parse import urlencode

wallet_bp = Blueprint('wallet', __name__, url_prefix='/wallet')

# Cấu hình VietQR (MB Bank - theo qr.py của user)
MB_BANK_ID = "970422"          # Mã BIN ngân hàng MB Bank
MB_ACCOUNT_NO = "0002092885414"  # Số tài khoản (có số 0 đầu)
MB_ACCOUNT_NAME = "Nguyen Duy Anh"  # Tên tài khoản

# Thời gian hết hạn (5 phút)
EXPIRY_MINUTES = 5

# API lịch sử giao dịch MB Bank
MB_BANK_HISTORY_API = "https://api.sieuthicode.net/historyapimbbank/13162f570a3046403625ef92966e2355"
MB_BANK_API_TIMEOUT = 10


def generate_random_description():
    """Tạo nội dung chuyển khoản ngẫu nhiên 10 ký tự có NDA ở đầu"""
    chars = string.ascii_uppercase + string.digits
    random_part = ''.join(random.choices(chars, k=10))
    return f"NDA{random_part}"


def create_vietqr_url(amount, description):
    """
    Tạo URL ảnh QR VietQR cho MB Bank
    Dựa trên mẫu qr.py của user

    Quy ước VietQR:
    - BANK_ID: 970422 (mã BIN của MB Bank)
    - ACCOUNT_NO: Số tài khoản người nhận
    - AMOUNT: Số tiền chuyển khoản
    - DESCRIPTION: Nội dung chuyển khoản (có NDA đầu tiên)
    - TEMPLATE: compact2 (540x640)
    """
    template = "compact2"
    qr_url = f"https://img.vietqr.io/image/{MB_BANK_ID}-{MB_ACCOUNT_NO}-{template}.png"
    qr_url += f"?amount={int(amount)}&addInfo={description}&accountName={MB_ACCOUNT_NAME}"
    return qr_url


@wallet_bp.route('/')
@login_required
def index():
    """Trang chủ ví - tổng quan số dư và lịch sử"""
    # Cập nhật trạng thái các giao dịch hết hạn
    _auto_expire_transactions()

    # Lấy 10 giao dịch gần nhất
    recent_transactions = WalletTransaction.query.filter_by(
        user_id=current_user.id
    ).order_by(WalletTransaction.created_at.desc()).limit(10).all()

    # Tính tổng nạp tiền
    total_deposited = db.session.query(db.func.sum(
        WalletTransaction.amount
    )).filter(
        WalletTransaction.user_id == current_user.id,
        WalletTransaction.status == 'completed'
    ).scalar() or 0

    return render_template('wallet/index.html',
                           user=current_user,
                           recent_transactions=recent_transactions,
                           total_deposited=total_deposited)


def _auto_expire_transactions():
    """Tự động hủy các giao dịch hết hạn"""
    expired_transactions = WalletTransaction.query.filter(
        WalletTransaction.status == 'pending',
        WalletTransaction.expired_at < datetime.utcnow()
    ).all()

    for tx in expired_transactions:
        tx.status = 'expired'
    db.session.commit()


def check_bank_transaction(description, amount):
    """Kiểm tra giao dịch đã vào MB Bank chưa"""
    try:
        response = requests.get(MB_BANK_HISTORY_API, timeout=MB_BANK_API_TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return None

    if data.get('status') != 'success':
        return None

    for transaction in data.get('TranList', []):
        add_description = (transaction.get('addDescription') or '').strip()
        account_no = (transaction.get('accountNo') or '').strip()

        try:
            credit_amount = float(transaction.get('creditAmount') or 0)
        except (TypeError, ValueError):
            continue

        if add_description != description:
            continue

        if credit_amount != float(amount):
            continue

        if account_no != MB_ACCOUNT_NO:
            continue

        return transaction

    return None


@wallet_bp.route('/deposit', methods=['GET', 'POST'])
@login_required
def deposit():
    """Trang nạp tiền - tạo QR VietQR"""
    from forms import DepositForm

    form = DepositForm()
    if form.validate_on_submit():
        amount = form.amount.data

        # Tạo nội dung chuyển khoản với NDA
        description = generate_random_description()

        # Tạo URL QR VietQR
        qr_url = create_vietqr_url(amount, description)

        # Tính thời gian hết hạn (5 phút)
        expired_at = datetime.utcnow() + timedelta(minutes=EXPIRY_MINUTES)

        # Lưu giao dịch vào database với status pending
        transaction = WalletTransaction(
            user_id=current_user.id,
            amount=amount,
            description=description,
            qr_url=qr_url,
            status='pending',
            expired_at=expired_at
        )
        db.session.add(transaction)
        db.session.commit()

        flash(f'Đã tạo mã QR nạp tiền. Mã giao dịch: {transaction.transaction_code}', 'success')
        return redirect(url_for('wallet.deposit_confirm', transaction_id=transaction.id))

    # GET request - hiển thị form nạp tiền
    return render_template('wallet/deposit.html', user=current_user, form=form)


@wallet_bp.route('/deposit/confirm/<int:transaction_id>')
@login_required
def deposit_confirm(transaction_id):
    """Trang xác nhận nạp tiền - hiển thị QR"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first_or_404()

    # Kiểm tra và tự động hủy nếu hết hạn
    if transaction.is_expired:
        transaction.status = 'expired'
        db.session.commit()
        flash('Giao dịch đã hết hạn. Vui lòng tạo mã QR mới.', 'warning')
        return redirect(url_for('wallet.deposit'))

    return render_template('wallet/deposit_confirm.html',
                           transaction=transaction,
                           user=current_user,
                           expiry_minutes=EXPIRY_MINUTES)


@wallet_bp.route('/deposit/complete/<int:transaction_id>', methods=['POST'])
@login_required
def deposit_complete(transaction_id):
    """Không dùng nữa: hệ thống tự động xác nhận giao dịch"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first_or_404()

    if transaction.status == 'completed':
        flash('Giao dịch đã được xác nhận thành công.', 'success')
    elif transaction.status in ['expired', 'cancelled']:
        flash('Giao dịch này đã hết hạn hoặc đã bị hủy.', 'warning')
    else:
        flash('Hệ thống đang tự động kiểm tra thanh toán. Vui lòng chờ trong giây lát.', 'info')

    return redirect(url_for('wallet.deposit_confirm', transaction_id=transaction.id))


@wallet_bp.route('/deposit/cancel/<int:transaction_id>', methods=['POST'])
@login_required
def deposit_cancel(transaction_id):
    """Hủy giao dịch nạp tiền"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first_or_404()

    if transaction.status != 'pending':
        flash('Giao dịch này đã được xử lý.', 'warning')
        return redirect(url_for('wallet.index'))

    transaction.status = 'cancelled'
    db.session.commit()
    flash('Đã hủy giao dịch.', 'info')
    return redirect(url_for('wallet.index'))


@wallet_bp.route('/history')
@login_required
def history():
    """Lịch sử giao dịch nạp tiền"""
    # Cập nhật trạng thái các giao dịch hết hạn
    _auto_expire_transactions()

    page = request.args.get('page', 1, type=int)
    per_page = 20

    transactions = WalletTransaction.query.filter_by(
        user_id=current_user.id
    ).order_by(WalletTransaction.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template('wallet/history.html',
                           transactions=transactions,
                           user=current_user)


@wallet_bp.route('/api/check-expiry/<int:transaction_id>')
@login_required
def api_check_expiry(transaction_id):
    """API kiểm tra trạng thái hết hạn (dùng cho countdown)"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first()

    if not transaction:
        return jsonify({"success": False, "message": "Không tìm thấy giao dịch"}), 404

    # Cập nhật trạng thái nếu hết hạn
    if transaction.is_expired and transaction.status == 'pending':
        transaction.status = 'expired'
        db.session.commit()
        return jsonify({
            "success": True,
            "expired": True,
            "status": "expired"
        })

    time_remaining = transaction.time_remaining

    return jsonify({
        "success": True,
        "expired": False,
        "time_remaining": time_remaining,
        "status": transaction.status
    })


@wallet_bp.route('/api/check-payment/<int:transaction_id>')
@login_required
def api_check_payment(transaction_id):
    """API tự động kiểm tra giao dịch nạp tiền"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first()

    if not transaction:
        return jsonify({"success": False, "message": "Không tìm thấy giao dịch"}), 404

    if transaction.status == 'completed':
        return jsonify({
            "success": True,
            "status": "completed",
            "message": "Giao dịch đã hoàn thành",
            "amount": transaction.amount,
            "balance": current_user.balance,
            "transaction_code": transaction.transaction_code
        })

    if transaction.status in ['cancelled', 'expired']:
        return jsonify({
            "success": False,
            "status": transaction.status,
            "message": "Giao dịch không còn hiệu lực"
        })

    if transaction.is_expired:
        transaction.status = 'expired'
        db.session.commit()
        return jsonify({
            "success": False,
            "status": "expired",
            "message": "Giao dịch đã hết hạn"
        })

    bank_transaction = check_bank_transaction(transaction.description, transaction.amount)
    if not bank_transaction:
        return jsonify({
            "success": True,
            "status": "pending",
            "message": "Chưa tìm thấy giao dịch",
            "time_remaining": transaction.time_remaining
        })

    locked_transaction = WalletTransaction.query.filter_by(
        id=transaction.id,
        user_id=current_user.id
    ).with_for_update().first()

    if not locked_transaction:
        return jsonify({"success": False, "message": "Không tìm thấy giao dịch"}), 404

    if locked_transaction.status == 'pending':
        locked_transaction.status = 'completed'
        locked_transaction.transaction_ref = bank_transaction.get('refNo') or bank_transaction.get('tranId')
        current_user.balance += locked_transaction.amount
        db.session.commit()
    else:
        db.session.rollback()

    return jsonify({
        "success": True,
        "status": locked_transaction.status,
        "message": "Nạp tiền thành công",
        "amount": locked_transaction.amount,
        "balance": current_user.balance,
        "transaction_code": locked_transaction.transaction_code
    })


@wallet_bp.route('/api/create-qr', methods=['POST'])
@login_required
def api_create_qr():
    """API tạo QR code VietQR (JSON)"""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "Dữ liệu không hợp lệ"}), 400

    try:
        amount = float(data.get('amount', 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Số tiền không hợp lệ"}), 400

    if amount < 10000:
        return jsonify({"success": False, "message": "Số tiền tối thiểu 10,000 VND"}), 400

    description = generate_random_description()
    qr_url = create_vietqr_url(amount, description)
    expired_at = datetime.utcnow() + timedelta(minutes=EXPIRY_MINUTES)

    # Lưu giao dịch
    transaction = WalletTransaction(
        user_id=current_user.id,
        amount=amount,
        description=description,
        qr_url=qr_url,
        status='pending',
        expired_at=expired_at
    )
    db.session.add(transaction)
    db.session.commit()

    return jsonify({
        "success": True,
        "message": "Tạo QR thành công",
        "data": {
            "transaction_id": transaction.id,
            "transaction_code": transaction.transaction_code,
            "amount": amount,
            "description": description,
            "qr_url": qr_url,
            "bank_id": MB_BANK_ID,
            "account_no": MB_ACCOUNT_NO,
            "account_name": MB_ACCOUNT_NAME,
            "expired_at": expired_at.isoformat(),
            "expiry_seconds": EXPIRY_MINUTES * 60
        }
    }), 201


@wallet_bp.route('/api/confirm-deposit/<int:transaction_id>', methods=['POST'])
@login_required
def api_confirm_deposit(transaction_id):
    """Không dùng nữa: hệ thống tự động xác nhận qua API check-payment"""
    transaction = WalletTransaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first()

    if not transaction:
        return jsonify({"success": False, "message": "Giao dịch không tồn tại"}), 404

    return jsonify({
        "success": False,
        "message": "Tính năng xác nhận thủ công đã tắt. Vui lòng dùng kiểm tra tự động.",
        "status": transaction.status,
        "transaction_code": transaction.transaction_code
    }), 400
