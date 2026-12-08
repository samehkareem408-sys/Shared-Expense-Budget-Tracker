"""Tests for FR-13 Set Budget and FR-14 Monitor Budget."""
from datetime import date
from decimal import Decimal

import pytest

from app.extensions import db
from app.models.budget import Budget
from app.models.category import Category
from app.models.expense import Expense
from app.models.notification import Notification
from app.models.user import User
from app.services.budget_service import (BudgetPermissionError, BudgetService,
                                         BudgetValidationError)
from app.services.group_service import GroupService
from conftest import log_in_as


@pytest.fixture
def setup(app):
    """Owner (user 1) and member (user 2) in one group; user 3 is an outsider."""
    users = [User(full_name=n, email=f"{n.lower()}@example.com", password_hash="x")
             for n in ("Ahmed", "Omar", "Salma")]
    db.session.add_all(users)
    db.session.add(Category(category_name="Food"))
    db.session.commit()
    group = GroupService.create_group(users[0].user_id, "Apartment")
    GroupService.join_group_by_code(users[1].user_id, group.invite_code)
    return {"group": group.group_id, "owner": users[0].user_id,
            "member": users[1].user_id, "outsider": users[2].user_id}


def make_budget(setup, **changes):
    args = {"group_id": setup["group"], "created_by": setup["owner"], "name": "Monthly",
            "limit_amount": "1000", "start_date": date(2026, 12, 1),
            "end_date": date(2026, 12, 31), "threshold_percent": 80}
    args.update(changes)
    return BudgetService.create_budget(**args)


def add_expense(setup, amount, day):
    db.session.add(Expense(group_id=setup["group"], paid_by=setup["owner"], category_id=1,
                           title="Item", amount=Decimal(amount), expense_date=day))
    db.session.commit()


def test_create_budget_persists_record(setup):
    budget = make_budget(setup)
    assert budget.budget_id is not None
    assert budget.limit_amount == Decimal("1000")
    assert budget.threshold_percent == 80


@pytest.mark.parametrize("changes", [
    {"limit_amount": "0"}, {"limit_amount": "-5"}, {"limit_amount": "abc"},
    {"limit_amount": "NaN"}, {"limit_amount": "1.005"}, {"name": "  "},
    {"start_date": date(2026, 12, 31), "end_date": date(2026, 12, 1)},
    {"threshold_percent": 0}, {"threshold_percent": 101},
])
def test_invalid_budget_is_rejected(setup, changes):
    with pytest.raises(BudgetValidationError):
        make_budget(setup, **changes)
    assert Budget.query.count() == 0


def test_outsider_cannot_create_or_view_budget(setup):
    with pytest.raises(BudgetPermissionError):
        make_budget(setup, created_by=setup["outsider"])
    budget = make_budget(setup)
    with pytest.raises(BudgetPermissionError):
        BudgetService.get_budget(setup["outsider"], budget.budget_id)


def test_calculates_spending_and_remaining(setup):
    budget = make_budget(setup)
    add_expense(setup, "250", date(2026, 12, 5))
    add_expense(setup, "150", date(2026, 12, 8))
    summary = BudgetService.get_summary(budget)
    assert summary["spent"] == Decimal("400.00")
    assert summary["remaining"] == Decimal("600.00")
    assert summary["percentage_used"] == Decimal("40")
    assert not summary["threshold_reached"]


def test_expenses_outside_period_are_excluded(setup):
    budget = make_budget(setup)
    add_expense(setup, "500", date(2026, 11, 30))
    assert BudgetService.get_spending(budget) == Decimal("0.00")


def test_warning_goes_to_every_member_once(setup):
    budget = make_budget(setup)
    add_expense(setup, "850", date(2026, 12, 10))
    assert len(BudgetService.create_warning_if_needed(budget)) == 2
    assert BudgetService.create_warning_if_needed(budget) == []
    assert Notification.query.count() == 2


def test_over_limit_is_flagged(setup):
    budget = make_budget(setup)
    add_expense(setup, "1200", date(2026, 12, 10))
    summary = BudgetService.get_summary(budget)
    assert summary["is_over_budget"] and summary["remaining"] == Decimal("-200.00")


def test_budget_pages(client, setup):
    assert client.get("/budgets/").status_code == 302  # login required
    log_in_as(client, setup["owner"])
    assert client.get("/budgets/create").status_code == 200
    form = {"budget_name": "December", "group_id": setup["group"], "limit_amount": "1000",
            "start_date": "2026-12-01", "end_date": "2026-12-31", "threshold_percent": "80"}
    response = client.post("/budgets/create", data=form, follow_redirects=True)
    assert response.status_code == 200 and b"December" in response.data
    log_in_as(client, setup["outsider"])
    response = client.get("/budgets/1", follow_redirects=True)
    assert b"not an active member" in response.data
