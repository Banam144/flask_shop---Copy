from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from models import db, ApiKey, LoginHistory
from forms import ChangePasswordForm, ApiKeyForm

account_bp = Blueprint('account', __name__, url_prefix='/account')


@account_bp.route('/')
@login_required
def index():
    """Trang tài khoản người dùng"""
    api_keys = ApiKey.query.filter_by(
        user_id=current_user.id,
        is_active=True
    ).order_by(ApiKey.created_at.desc()).all()

    login_histories = LoginHistory.query.filter_by(
        user_id=current_user.id
    ).order_by(LoginHistory.login_at.desc()).limit(5).all()

    return render_template('account/index.html',
                           user=current_user,
                           api_keys=api_keys,
                           login_histories=login_histories)


@account_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """Đổi mật khẩu"""
    form = ChangePasswordForm()

    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash('Mật khẩu hiện tại không đúng.', 'danger')
            return render_template('account/change_password.html', form=form, user=current_user)

        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash('Đổi mật khẩu thành công.', 'success')
        return redirect(url_for('account.index'))

    return render_template('account/change_password.html', form=form, user=current_user)


@account_bp.route('/api-keys/create', methods=['GET', 'POST'])
@login_required
def create_api_key():
    """Tạo API key mới"""
    form = ApiKeyForm()

    if form.validate_on_submit():
        ApiKey.query.filter_by(user_id=current_user.id, is_active=True).update({'is_active': False})

        raw_key = ApiKey.generate_key()
        api_key = ApiKey(
            user_id=current_user.id,
            key_hash=ApiKey.hash_key(raw_key),
            key_prefix=raw_key[:16],
            name=form.name.data,
            is_active=True
        )
        db.session.add(api_key)
        db.session.commit()

        flash('API key mới đã tạo thành công. Key active cũ đã được thu hồi tự động. Hãy lưu key ngay vì chỉ hiển thị 1 lần.', 'warning')
        return render_template('account/api_key_created.html',
                               api_key=raw_key,
                               key_name=api_key.name,
                               user=current_user)

    return render_template('account/create_api_key.html', form=form, user=current_user)


@account_bp.route('/api-keys/<int:key_id>/revoke', methods=['POST'])
@login_required
def revoke_api_key(key_id):
    """Thu hồi API key"""
    api_key = ApiKey.query.filter_by(
        id=key_id,
        user_id=current_user.id,
        is_active=True
    ).first_or_404()

    api_key.is_active = False
    db.session.commit()
    flash('Đã thu hồi API key.', 'info')
    return redirect(url_for('account.index'))


@account_bp.route('/api-keys/<int:key_id>/delete', methods=['POST'])
@login_required
def delete_api_key(key_id):
    """Xóa API key"""
    api_key = ApiKey.query.filter_by(
        id=key_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(api_key)
    db.session.commit()
    flash('Đã xóa API key.', 'success')
    return redirect(url_for('account.index'))
