import re
from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def validate_username(username: str) -> tuple[bool, str]:
    if not username or len(username) < 3:
        return False, "Username must be at least 3 characters."
    if len(username) > 50:
        return False, "Username must be under 50 characters."
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username may only contain letters, numbers, and underscores."
    return True, ""


def validate_password(password: str) -> tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters."
    if len(password) > 128:
        return False, "Password is too long."
    return True, ""


def sanitize_input(value: str) -> str:
    if not isinstance(value, str):
        return str(value)
    return value.strip()


def validate_prediction_input(data: dict) -> tuple[bool, str]:
    required_fields = ['age', 'income', 'loan_amount', 'credit_score', 'employment_years']
    for field in required_fields:
        if field not in data:
            return False, f"Missing field: {field}"
        try:
            val = float(data[field])
            if val < 0:
                return False, f"Field '{field}' must be non-negative."
        except (ValueError, TypeError):
            return False, f"Field '{field}' must be a number."
    return True, ""
