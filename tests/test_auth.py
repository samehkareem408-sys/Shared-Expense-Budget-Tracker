"""Tests for FR-01 Register, FR-02 Log In, FR-03 Log Out (and NFR-02 password hashing)."""
import re

import pytest

from app.models.user import User


def register(client, email="ali@example.com", password="pass1234"):
    data = {"full_name": "Ali", "email": email, "password": password, "confirm": password}
    return client.post("/register", data=data, follow_redirects=True)


def login(client, email="ali@example.com", password="pass1234"):
    return client.post("/login", data={"email": email, "password": password}, follow_redirects=True)


def test_register_hashes_password(app, client):
    assert b"Account created" in register(client).data
    assert User.query.one().password_hash != "pass1234"


def test_duplicate_email_is_rejected(client):
    register(client)
    assert b"already registered" in register(client, email="ALI@example.com").data
    assert User.query.count() == 1


def test_weak_password_is_rejected(client):
    assert b"at least 8" in register(client, password="a1").data
    assert User.query.count() == 0


def test_login_opens_dashboard(client):
    register(client)
    assert b"Welcome, Ali" in login(client).data


def test_wrong_password_and_unknown_email_get_same_error(client):
    register(client)
    assert b"Invalid email or password" in login(client, password="wrong123").data
    assert b"Invalid email or password" in login(client, email="no@example.com").data


def test_private_page_needs_login(client):
    assert client.get("/dashboard").status_code == 302


def test_logout_ends_session(client):
    register(client)
    login(client)
    client.post("/logout")
    assert client.get("/dashboard").status_code == 302


@pytest.mark.csrf
def test_form_without_csrf_token_is_rejected(client):
    assert client.post("/login", data={"email": "a@b.co", "password": "x"}).status_code == 400
    page = client.get("/login").data.decode()
    token = re.search(r'name="csrf_token" value="(\w+)"', page).group(1)
    response = client.post("/login", data={"email": "a@b.co", "password": "x", "csrf_token": token})
    assert response.status_code == 200
