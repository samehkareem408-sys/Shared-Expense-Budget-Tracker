"""SessionManager: authenticated sessions and the login_required guard (FR-02, FR-03)."""
from functools import wraps

from flask import flash, g, redirect, session, url_for

from app.extensions import db
from app.models.user import User


def create_session(user):
    session.clear()
    session.permanent = True
    session["user_id"] = user.user_id


def end_session():
    session.clear()


def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return db.session.get(User, user_id)


def login_required(view):
    """Allow the view only for a logged-in, active user. The user is available as g.user."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None or user.status != "active":
            end_session()
            flash("Please log in first.", "danger")
            return redirect(url_for("auth.login"))
        g.user = user
        return view(*args, **kwargs)

    return wrapper
