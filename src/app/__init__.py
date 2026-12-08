"""Application factory for SpendWise (Shared Expense & Budget Tracker).

One monolithic Flask application organised with MVC:
  models/       -> Model      (domain entities, SQLAlchemy)
  services/     -> Model      (business rules used by the controllers)
  controllers/  -> Controller (Flask blueprints: receive requests, call services)
  views/        -> View       (Jinja2 templates)
"""
import importlib
import secrets

from flask import Flask, abort, current_app, request, session

from app.extensions import db
from config import Config

# Each team member's feature controller. A controller that is not merged yet is skipped,
# so the application runs at every stage of the merge.
FEATURE_BLUEPRINTS = [
    ("app.controllers.auth_controller", "auth_bp"),        # FR-01, FR-02, FR-03
    ("app.controllers.group_controller", "group_bp"),      # FR-05, FR-06, FR-07
    ("app.controllers.expense_controller", "expense_bp"),  # FR-08, FR-12
    ("app.controllers.budget_controller", "budget_bp"),    # FR-13, FR-14
]


def create_app(test_config=None):
    app = Flask(__name__, template_folder="views")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from app.controllers.main_controller import main_bp
    app.register_blueprint(main_bp)
    for module_name, attribute in FEATURE_BLUEPRINTS:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name == module_name:
                continue
            raise
        app.register_blueprint(getattr(module, attribute))

    @app.before_request
    def check_csrf():
        if request.method == "POST" and app.config.get("CSRF_ENABLED", True):
            token = session.get("csrf_token")
            sent = request.form.get("csrf_token", "")
            if not token or not secrets.compare_digest(token, sent):
                abort(400, "Invalid or missing form token. Reload the page and try again.")

    @app.context_processor
    def template_helpers():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return {
            "csrf_token": session["csrf_token"],
            "has_endpoint": lambda name: name in current_app.view_functions,
        }

    with app.app_context():
        db.create_all()

    return app
