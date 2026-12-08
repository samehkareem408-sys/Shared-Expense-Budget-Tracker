from datetime import datetime

from app.extensions import db


class Expense(db.Model):
    """A cost paid by one member for a group (FR-08)."""

    __tablename__ = "expenses"
    __table_args__ = (db.CheckConstraint("amount > 0", name="ck_expense_amount"),)

    expense_id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.ForeignKey("groups.group_id"), nullable=False, index=True)
    paid_by = db.Column(db.ForeignKey("users.user_id"), nullable=False)
    category_id = db.Column(db.ForeignKey("categories.category_id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False, index=True)
    split_method = db.Column(db.String(20), nullable=False, default="equal")
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    group = db.relationship("Group")
    payer = db.relationship("User")
    category = db.relationship("Category")
    shares = db.relationship("ExpenseShare", back_populates="expense",
                             cascade="all, delete-orphan", order_by="ExpenseShare.user_id")
