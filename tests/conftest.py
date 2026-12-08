import pytest

from app import create_app
from app.extensions import db


@pytest.fixture
def app(request):
    """Fresh in-memory database per test. Mark a test with @pytest.mark.csrf to keep CSRF on."""
    csrf = request.node.get_closest_marker("csrf") is not None
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "CSRF_ENABLED": csrf,
    })
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def log_in_as(client, user_id):
    """Put a user in the test client's session without going through the login form."""
    with client.session_transaction() as session:
        session["user_id"] = user_id
