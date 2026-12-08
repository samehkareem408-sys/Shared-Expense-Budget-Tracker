"""AuthController: register, log in, log out, dashboard (FR-01, FR-02, FR-03)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services import auth_service
from app.session_manager import create_session, current_user, end_session, login_required

auth_bp = Blueprint("auth", __name__)


@auth_bp.app_context_processor
def inject_current_user():
    return {"current_user": current_user()}


@auth_bp.after_app_request
def no_cache(response):
    # Pages must not be shown again from the browser cache after logout (FR-03).
    response.headers["Cache-Control"] = "no-store"
    return response


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":
        error = auth_service.register(
            request.form.get("full_name", ""),
            request.form.get("email", ""),
            request.form.get("password", ""),
            request.form.get("confirm", ""),
        )
        if error:
            flash(error, "danger")
        else:
            flash("Account created. You can log in now.", "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":
        user = auth_service.authenticate(request.form.get("email", ""),
                                         request.form.get("password", ""))
        if user:
            create_session(user)
            return redirect(url_for("auth.dashboard"))
        flash("Invalid email or password.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("auth/dashboard.html", user=g.user)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    end_session()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
