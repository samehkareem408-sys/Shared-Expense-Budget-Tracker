from datetime import date

from app.extensions import db


class Budget(db.Model):
    """A spending limit for a group over a period (FR-13)."""

    __tablename__ = "budgets"
    __table_args__ = (db.CheckConstraint("limit_amount > 0", name="ck_budget_limit"),)

    budget_id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.ForeignKey("groups.group_id"), nullable=False, index=True)
    created_by = db.Column(db.ForeignKey("users.user_id"), nullable=False)
    budget_name = db.Column(db.String(100), nullable=False)
    limit_amount = db.Column(db.Numeric(12, 2), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    # Warning threshold in percent (FR-14: configurable, 80% by default).
    threshold_percent = db.Column(db.Integer, nullable=False, default=80)

    group = db.relationship("Group")
    creator = db.relationship("User")

    def is_active_on(self, day=None):
        day = day or date.today()
        return self.start_date <= day <= self.end_date
