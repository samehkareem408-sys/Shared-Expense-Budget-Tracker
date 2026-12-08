"""AuthService: registration and login rules (FR-01, FR-02)."""
import re

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import User

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_registration(full_name, email, password, confirm):
    if not full_name or not email or not password:
        return "All fields are required."
    if len(full_name) > 100 or len(email) > 255:
        return "Name or email is too long."
    if not EMAIL_PATTERN.match(email):
        return "Please enter a valid email."
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"[0-9]", password):
        return "Password must contain letters and numbers."
    if password != confirm:
        return "Passwords do not match."
    return None


def register(full_name, email, password, confirm):
    """Create the account. Returns an error message, or None on success."""
    full_name = (full_name or "").strip()
    email = (email or "").strip().lower()

    error = validate_registration(full_name, email, password, confirm)
    if error:
        return error

    if User.query.filter_by(email=email).first():
        return "This email is already registered."

    user = User(full_name=full_name, email=email, password_hash=generate_password_hash(password))
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return "This email is already registered."
    return None


def authenticate(email, password):
    """Return the active user for these credentials, or None (same answer for every failure)."""
    user = User.query.filter_by(email=(email or "").strip().lower()).first()
    if user and user.status == "active" and check_password_hash(user.password_hash, password or ""):
        return user
    return None
