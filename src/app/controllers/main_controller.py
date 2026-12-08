from flask import Blueprint, current_app, redirect, render_template, url_for

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if "auth.dashboard" in current_app.view_functions:
        return redirect(url_for("auth.dashboard"))
    return render_template("main/welcome.html")
