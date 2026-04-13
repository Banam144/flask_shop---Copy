# ============================================================
# FORM VALIDATION
# ============================================================
# File này chứa định nghĩa các form dùng WTForms
# Dùng để validate dữ liệu đầu vào từ người dùng
# ============================================================

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, FloatField, IntegerField, SelectField, BooleanField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, EqualTo, ValidationError
from models import User


# ==================== AUTH FORMS ====================

class RegisterForm(FlaskForm):
    """Form đăng ký tài khoản mới"""
    username = StringField('Tên đăng nhập', validators=[
        DataRequired(message='Vui lòng nhập tên đăng nhập'),
        Length(min=3, max=80, message='Tên đăng nhập phải từ 3-80 ký tự')
    ])
    email = StringField('Email', validators=[
        DataRequired(message='Vui lòng nhập email'),
        Email(message='Email không hợp lệ')
    ])
    password = PasswordField('Mật khẩu', validators=[
        DataRequired(message='Vui lòng nhập mật khẩu'),
        Length(min=6, message='Mật khẩu phải ít nhất 6 ký tự')
    ])
    confirm_password = PasswordField('Xác nhận mật khẩu', validators=[
        DataRequired(message='Vui lòng xác nhận mật khẩu'),
        EqualTo('password', message='Mật khẩu xác nhận không khớp')
    ])

    def validate_username(self, field):
        """Kiểm tra username đã tồn tại chưa"""
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('Tên đăng nhập đã được sử dụng')

    def validate_email(self, field):
        """Kiểm tra email đã tồn tại chưa"""
        if User.query.filter_by(email=field.data).first():
            raise ValidationError('Email đã được sử dụng')


class LoginForm(FlaskForm):
    """Form đăng nhập"""
    username = StringField('Tên đăng nhập hoặc Email', validators=[
        DataRequired(message='Vui lòng nhập tên đăng nhập hoặc email')
    ])
    password = PasswordField('Mật khẩu', validators=[
        DataRequired(message='Vui lòng nhập mật khẩu')
    ])


class ChangePasswordForm(FlaskForm):
    """Form đổi mật khẩu"""
    current_password = PasswordField('Mật khẩu hiện tại', validators=[
        DataRequired(message='Vui lòng nhập mật khẩu hiện tại')
    ])
    new_password = PasswordField('Mật khẩu mới', validators=[
        DataRequired(message='Vui lòng nhập mật khẩu mới'),
        Length(min=6, message='Mật khẩu mới phải ít nhất 6 ký tự')
    ])
    confirm_new_password = PasswordField('Xác nhận mật khẩu mới', validators=[
        DataRequired(message='Vui lòng xác nhận mật khẩu mới'),
        EqualTo('new_password', message='Mật khẩu xác nhận không khớp')
    ])


class ApiKeyForm(FlaskForm):
    """Form tạo API key"""
    name = StringField('Tên API key', validators=[
        DataRequired(message='Vui lòng nhập tên API key'),
        Length(max=100, message='Tên API key không quá 100 ký tự')
    ])


# ==================== USER MANAGEMENT FORMS ====================

class UserForm(FlaskForm):
    """Form thêm/sửa user (admin)"""
    username = StringField('Tên đăng nhập', validators=[
        DataRequired(message='Vui lòng nhập tên đăng nhập'),
        Length(min=3, max=80, message='Tên đăng nhập phải từ 3-80 ký tự')
    ])
    email = StringField('Email', validators=[
        DataRequired(message='Vui lòng nhập email'),
        Email(message='Email không hợp lệ')
    ])
    password = PasswordField('Mật khẩu')  # Optional khi edit
    role = SelectField('Vai trò', choices=[('user', 'Người dùng'), ('admin', 'Quản trị')],
                       validators=[DataRequired(message='Vui lòng chọn vai trò')])
    is_active = BooleanField('Tài khoản hoạt động')


# ==================== PRODUCT FORMS ====================

class ProductForm(FlaskForm):
    """Form thêm/sửa sản phẩm (admin)"""
    name = StringField('Tên sản phẩm', validators=[
        DataRequired(message='Vui lòng nhập tên sản phẩm'),
        Length(max=200, message='Tên sản phẩm không quá 200 ký tự')
    ])
    description = TextAreaField('Mô tả', validators=[Optional()])
    price = FloatField('Giá (VND)', validators=[
        DataRequired(message='Vui lòng nhập giá'),
        NumberRange(min=0, message='Giá phải lớn hơn hoặc bằng 0')
    ])
    stock = IntegerField('Số lượng tồn kho', validators=[
        DataRequired(message='Vui lòng nhập số lượng'),
        NumberRange(min=0, message='Số lượng phải lớn hơn hoặc bằng 0')
    ])
    category = StringField('Danh mục', validators=[
        Optional(), Length(max=100, message='Danh mục không quá 100 ký tự')
    ])
    image = StringField('URL Ảnh', validators=[Optional()])


class BuyProductForm(FlaskForm):
    """Form mua sản phẩm"""
    quantity = IntegerField('Số lượng', validators=[
        DataRequired(message='Vui lòng nhập số lượng'),
        NumberRange(min=1, message='Số lượng phải ít nhất là 1')
    ])


# ==================== ORDER FORMS ====================

class OrderStatusForm(FlaskForm):
    """Form cập nhật trạng thái đơn hàng (admin)"""
    status = SelectField('Trạng thái',
                          choices=[
                              ('pending', 'Chờ xác nhận'),
                              ('confirmed', 'Đã xác nhận'),
                              ('shipped', 'Đang giao'),
                              ('delivered', 'Đã giao'),
                              ('cancelled', 'Đã hủy')
                          ],
                          validators=[DataRequired(message='Vui lòng chọn trạng thái')])


# ==================== WALLET FORMS ====================

class DepositForm(FlaskForm):
    """Form nạp tiền vào ví"""
    amount = FloatField('Số tiền nạp (VND)', validators=[
        DataRequired(message='Vui lòng nhập số tiền'),
        NumberRange(min=10000, message='Số tiền tối thiểu là 10,000 VND')
    ])
