"""Tests for FR-08 Add Expense and FR-12 Split Expense (and NFR-04 exact amounts)."""
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.category import Category
from app.models.expense import Expense
from app.models.expense_share import ExpenseShare
from app.models.group import Group
from app.models.membership import Membership
from app.models.user import User
from app.services.expense_service import ExpenseService, PermissionDenied, ValidationError
from conftest import log_in_as


@pytest.fixture(autouse=True)
def demo_data(app):
    """Users 1-4. Group 1 "Apartment": users 1-4. Group 2 "University trip": users 1-3.
    Categories 1-5: Food, Transport, Utilities, Rent, Other."""
    users = [User(full_name=n, email=f"{n.lower()}@example.com", password_hash="x")
             for n in ("Ahmed", "Omar", "Mariam", "Salma")]
    db.session.add_all(users)
    db.session.flush()
    for code, (name, members) in enumerate((("Apartment", users), ("University trip", users[:3]))):
        group = Group(group_name=name, invite_code=f"CODE{code}", created_by=users[0].user_id)
        db.session.add(group)
        db.session.flush()
        db.session.add_all(Membership(group_id=group.group_id, user_id=u.user_id,
                                      role="owner" if u is users[0] else "member")
                           for u in members)
    db.session.add_all(Category(category_name=n)
                       for n in ("Food", "Transport", "Utilities", "Rent", "Other"))
    db.session.commit()


def data(**changes):
    base = {"title": "Dinner", "amount": "900", "expense_date": "2026-12-01", "paid_by": 1,
            "category_id": 1, "split_method": "equal", "participants": [1, 2, 3]}
    return {**base, **changes}


def amounts(expense):
    return [s.share_amount for s in expense.shares]


def test_equal_split_900_by_3():
    expense = ExpenseService.add_expense(1, 1, data())
    assert amounts(expense) == [Decimal("300.00")] * 3


@pytest.mark.parametrize("amount,count", [("100", 3), ("0.05", 3), ("1000.01", 4), ("9999999999.99", 3)])
def test_rounding_is_exact(amount, count):
    expense = ExpenseService.add_expense(1, 1, data(amount=amount, participants=list(range(1, count + 1))))
    values = amounts(expense)
    assert sum(values) == Decimal(amount)
    assert max(values) - min(values) <= Decimal("0.01")


@pytest.mark.parametrize("changes", [
    {"amount": "0"}, {"amount": "-5"}, {"amount": "abc"}, {"amount": "1.005"},
    {"amount": "NaN"}, {"amount": "1e3"}, {"amount": ""}, {"amount": "0.02"},
    {"title": "  "}, {"title": "x" * 121}, {"expense_date": "2026-02-30"},
    {"paid_by": 99}, {"category_id": 99}, {"participants": []},
    {"participants": [1, 1]}, {"participants": [1, 99]}, {"split_method": "other"},
])
def test_invalid_input_saves_nothing(changes):
    with pytest.raises(ValidationError):
        ExpenseService.add_expense(1, 1, data(**changes))
    assert Expense.query.count() == 0 and ExpenseShare.query.count() == 0


def test_all_errors_reported_together():
    with pytest.raises(ValidationError) as caught:
        ExpenseService.add_expense(1, 1, data(title="", participants=[]))
    assert len(caught.value.errors) == 2


def test_payer_need_not_participate():
    expense = ExpenseService.add_expense(1, 1, data(paid_by=4, participants=[1, 2]))
    assert expense.paid_by == 4 and [s.user_id for s in expense.shares] == [1, 2]


def test_inactive_member_rejected():
    Membership.query.filter_by(group_id=1, user_id=3).one().status = "removed"
    db.session.commit()
    with pytest.raises(ValidationError):
        ExpenseService.add_expense(1, 1, data())


def test_outsider_cannot_add_or_view():
    expense = ExpenseService.add_expense(1, 2, data())
    with pytest.raises(PermissionDenied):
        ExpenseService.add_expense(4, 2, data())
    with pytest.raises(PermissionDenied):
        ExpenseService.get_expense(4, expense.expense_id)


def test_resplit_custom_then_equal():
    eid = ExpenseService.add_expense(1, 1, data()).expense_id
    expense = ExpenseService.split_expense(1, eid, "custom", [1, 2], {1: "600", 2: "300"})
    assert amounts(expense) == [Decimal("600.00"), Decimal("300.00")]
    expense = ExpenseService.split_expense(1, eid, "equal", [1, 2, 3, 4])
    assert amounts(expense) == [Decimal("225.00")] * 4
    assert ExpenseShare.query.count() == 4


def test_bad_custom_split_keeps_old_shares():
    eid = ExpenseService.add_expense(1, 1, data()).expense_id
    with pytest.raises(ValidationError):
        ExpenseService.split_expense(1, eid, "custom", [1, 2], {1: "600", 2: "299.99"})
    assert amounts(db.session.get(Expense, eid)) == [Decimal("300.00")] * 3


def test_web_flow(client):
    assert client.get("/expenses/add").status_code == 302  # login required
    log_in_as(client, 1)
    form = {"group_id": 1, "title": "Internet", "amount": "600", "expense_date": "2026-12-01",
            "paid_by": 1, "category_id": 3, "split_method": "equal", "participants": [1, 2, 3]}
    response = client.post("/expenses/add", data=form, follow_redirects=True)
    assert response.status_code == 200 and b"200.00" in response.data
    assert b"Internet" in client.get("/expenses/?group_id=1").data
    assert client.get("/expenses/1/split").status_code == 200
    bad = client.post("/expenses/add", data={**form, "amount": "-1"})
    assert bad.status_code == 422
    assert client.get("/expenses/999").status_code == 403
    assert client.get("/expenses/add?group_id=999").status_code == 403


@pytest.mark.csrf
def test_expense_form_needs_csrf_token(client):
    log_in_as(client, 1)
    form = {"group_id": 1, "title": "Internet", "amount": "600", "expense_date": "2026-12-01",
            "paid_by": 1, "category_id": 3, "split_method": "equal", "participants": [1, 2, 3]}
    assert client.post("/expenses/add", data=form).status_code == 400
    assert Expense.query.count() == 0


def test_inactive_category_rejected():
    db.session.get(Category, 1).active = False
    db.session.commit()
    with pytest.raises(ValidationError):
        ExpenseService.add_expense(1, 1, data(category_id=1))
