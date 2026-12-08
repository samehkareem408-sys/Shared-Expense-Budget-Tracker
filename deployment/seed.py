"""Fill the database with demo data:  python deployment/seed.py

Every demo account uses the password  Password123
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.budget_service import BudgetService  # noqa: E402
from app.services.expense_service import ExpenseService  # noqa: E402
from app.services.group_service import GroupService  # noqa: E402

PASSWORD = "Password123"


def seed():
    if User.query.first():
        print("Database already has data. Delete src/instance/spendwise.db to start again.")
        return
    users = [User(full_name=name, email=f"{name.lower()}@example.com",
                  password_hash=generate_password_hash(PASSWORD))
             for name in ("Ahmed", "Omar", "Mariam", "Salma")]
    db.session.add_all(users)
    db.session.commit()
    ahmed, omar, mariam, salma = (u.user_id for u in users)

    apartment = GroupService.create_group(ahmed, "Apartment", "Rent, bills and groceries")
    for user_id in (omar, mariam):
        GroupService.join_group_by_code(user_id, apartment.invite_code)
    trip = GroupService.create_group(omar, "University trip", "Dahab weekend")
    GroupService.join_group_by_code(salma, trip.invite_code)

    categories = {c.category_name: c.category_id for c in ExpenseService.get_categories()}
    for title, amount, day, payer, category in (
            ("Groceries", "850", 3, ahmed, "Food"),
            ("Internet", "600", 5, omar, "Utilities"),
            ("Dinner", "450", 9, mariam, "Food"),
            ("Electricity", "1000", 12, ahmed, "Utilities")):
        ExpenseService.add_expense(ahmed, apartment.group_id, {
            "title": title, "amount": amount, "expense_date": date(2026, 12, day).isoformat(),
            "paid_by": payer, "category_id": categories[category], "split_method": "equal",
            "participants": [ahmed, omar, mariam]})

    BudgetService.create_budget(apartment.group_id, ahmed, "December apartment budget", "3500",
                                date(2026, 12, 1), date(2026, 12, 31), 80)
    print("Demo data ready. Log in as ahmed@example.com /", PASSWORD)


if __name__ == "__main__":
    with create_app().app_context():
        seed()
