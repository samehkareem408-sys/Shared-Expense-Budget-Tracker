"""BudgetService: set budgets and monitor spending (FR-13, FR-14)."""
from decimal import Decimal, InvalidOperation

from sqlalchemy import func

from app.extensions import db
from app.models.budget import Budget
from app.models.expense import Expense
from app.models.notification import Notification
from app.services.group_service import GroupService

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999.99")


class BudgetValidationError(ValueError):
    pass


class BudgetPermissionError(PermissionError):
    pass


class BudgetService:
    # ---------- access ----------
    @staticmethod
    def require_member(user_id, group_id):
        if GroupService.get_active_membership(group_id, user_id) is None:
            raise BudgetPermissionError("You are not an active member of this group.")

    @staticmethod
    def get_user_budgets(user_id):
        group_ids = [g.group_id for g in GroupService.get_user_groups(user_id)]
        if not group_ids:
            return []
        return (Budget.query.filter(Budget.group_id.in_(group_ids))
                .order_by(Budget.start_date.desc(), Budget.budget_id.desc()).all())

    @classmethod
    def get_budget(cls, user_id, budget_id):
        budget = db.session.get(Budget, budget_id)
        if budget is None:
            raise BudgetPermissionError("Budget not available.")
        cls.require_member(user_id, budget.group_id)
        return budget

    # ---------- FR-13 ----------
    @classmethod
    def create_budget(cls, group_id, created_by, name, limit_amount,
                      start_date, end_date, threshold_percent=80):
        cls.require_member(created_by, group_id)

        name = (name or "").strip()
        if not name:
            raise BudgetValidationError("Budget name is required.")
        if len(name) > 100:
            raise BudgetValidationError("Budget name can be at most 100 characters.")
        try:
            amount = Decimal(str(limit_amount).strip())
        except (InvalidOperation, ValueError) as error:
            raise BudgetValidationError("Enter a valid budget amount.") from error
        if not amount.is_finite() or amount <= 0:
            raise BudgetValidationError("Budget limit must be greater than zero.")
        if amount != amount.quantize(CENT) or amount > MAX_AMOUNT:
            raise BudgetValidationError("Budget limit can have at most 2 decimals.")
        if start_date is None or end_date is None:
            raise BudgetValidationError("Start and end dates are required.")
        if start_date > end_date:
            raise BudgetValidationError("End date must be on or after the start date.")
        try:
            threshold = int(threshold_percent)
        except (TypeError, ValueError) as error:
            raise BudgetValidationError("Warning threshold must be a whole number.") from error
        if not 1 <= threshold <= 100:
            raise BudgetValidationError("Warning threshold must be between 1 and 100.")

        budget = Budget(group_id=group_id, created_by=created_by, budget_name=name,
                        limit_amount=amount, start_date=start_date, end_date=end_date,
                        threshold_percent=threshold)
        db.session.add(budget)
        db.session.commit()
        return budget

    # ---------- FR-14 ----------
    @staticmethod
    def get_spending(budget):
        """Sum of the group's expenses dated inside the budget period."""
        total = db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
            Expense.group_id == budget.group_id,
            Expense.expense_date >= budget.start_date,
            Expense.expense_date <= budget.end_date,
        ).scalar()
        return Decimal(str(total or 0)).quantize(CENT)

    @classmethod
    def get_summary(cls, budget):
        spent = cls.get_spending(budget)
        limit_amount = Decimal(str(budget.limit_amount))
        percent = (spent / limit_amount * 100) if limit_amount else Decimal("0")
        return {
            "spent": spent,
            "remaining": limit_amount - spent,
            "percentage_used": percent,
            "is_over_budget": spent > limit_amount,
            "threshold_reached": percent >= budget.threshold_percent,
        }

    @classmethod
    def create_warning_if_needed(cls, budget):
        """Warn every active group member once when the threshold is reached."""
        summary = cls.get_summary(budget)
        if not summary["threshold_reached"]:
            return []

        marker = f"[Budget #{budget.budget_id}]"
        state = "is over its limit" if summary["is_over_budget"] else "reached its warning threshold"
        message = (f"{marker} '{budget.budget_name}' {state}: "
                   f"{summary['percentage_used']:.1f}% of the limit is used.")
        created = []
        for member in GroupService.get_active_members(budget.group_id):
            already = Notification.query.filter(Notification.user_id == member.user_id,
                                                Notification.message.like(f"{marker}%")).first()
            if already is None:
                created.append(Notification(user_id=member.user_id, type="budget_warning",
                                            message=message))
        if created:
            db.session.add_all(created)
            db.session.commit()
        return created

    @classmethod
    def get_budget_dashboard(cls, budget):
        summary = cls.get_summary(budget)
        cls.create_warning_if_needed(budget)
        return summary

    @staticmethod
    def get_budget_notifications(user_id, budget):
        return (Notification.query
                .filter(Notification.user_id == user_id,
                        Notification.message.like(f"[Budget #{budget.budget_id}]%"))
                .order_by(Notification.created_at.desc()).limit(10).all())
