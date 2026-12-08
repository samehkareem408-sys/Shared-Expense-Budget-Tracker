from decimal import ROUND_DOWN, Decimal

from app.extensions import db

CENT = Decimal("0.01")


class ExpenseShare(db.Model):
    """One participant's part of an expense (FR-12). The shares add up to the expense amount."""

    __tablename__ = "expense_shares"
    __table_args__ = (db.UniqueConstraint("expense_id", "user_id", name="uq_expense_user"),
                      db.CheckConstraint("share_amount > 0", name="ck_share_amount"))

    share_id = db.Column(db.Integer, primary_key=True)
    expense_id = db.Column(db.ForeignKey("expenses.expense_id"), nullable=False)
    user_id = db.Column(db.ForeignKey("users.user_id"), nullable=False)
    share_amount = db.Column(db.Numeric(12, 2), nullable=False)

    expense = db.relationship("Expense", back_populates="shares")
    user = db.relationship("User")

    @staticmethod
    def calculate_share(amount, participant_count):
        """Base equal share, rounded down to 2 decimal places."""
        return (amount / participant_count).quantize(CENT, rounding=ROUND_DOWN)
