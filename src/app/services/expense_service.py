"""Business rules for adding (FR-08) and splitting (FR-12) expenses."""
import re
from datetime import date
from decimal import Decimal

from app.extensions import db
from app.models.category import DEFAULT_CATEGORIES, Category
from app.models.expense import Expense
from app.models.expense_share import CENT, ExpenseShare
from app.services.group_service import GroupService

AMOUNT_PATTERN = re.compile(r"[0-9]{1,10}(\.[0-9]{1,2})?")
SPLIT_METHODS = ("equal", "custom")


class ValidationError(Exception):
    def __init__(self, errors):
        self.errors = [errors] if isinstance(errors, str) else errors
        super().__init__("; ".join(self.errors))


class PermissionDenied(Exception):
    pass


class ExpenseService:
    # ---------- queries ----------
    @staticmethod
    def get_user_groups(user_id):
        return GroupService.get_user_groups(user_id)

    @staticmethod
    def get_active_members(group_id):
        return GroupService.get_active_members(group_id)

    @staticmethod
    def get_categories():
        """Active categories; the default list is created the first time it is needed."""
        if Category.query.first() is None:
            db.session.add_all(Category(category_name=name) for name in DEFAULT_CATEGORIES)
            db.session.commit()
        return Category.query.filter_by(active=True).order_by(Category.category_name).all()

    @classmethod
    def list_expenses(cls, user_id, group_id):
        cls.require_member(user_id, group_id)
        return (Expense.query.filter_by(group_id=group_id)
                .order_by(Expense.expense_date.desc(), Expense.expense_id.desc()).all())

    @classmethod
    def require_member(cls, user_id, group_id):
        if user_id not in {m.user_id for m in cls.get_active_members(group_id)}:
            raise PermissionDenied("You are not an active member of this group.")

    @classmethod
    def get_expense(cls, user_id, expense_id):
        expense = db.session.get(Expense, expense_id)
        # Same answer for "missing" and "not yours", so IDs cannot be probed.
        if expense is None:
            raise PermissionDenied("Expense not available.")
        cls.require_member(user_id, expense.group_id)
        return expense

    # ---------- validation ----------
    @staticmethod
    def parse_amount(text, label="Amount"):
        text = (text or "").strip()
        if not AMOUNT_PATTERN.fullmatch(text):
            raise ValidationError(f"{label} must be a positive number with at most 2 decimals.")
        value = Decimal(text).quantize(CENT)
        if value <= 0:
            raise ValidationError(f"{label} must be greater than zero.")
        return value

    @staticmethod
    def validate_participants(participant_ids, member_ids):
        if not participant_ids:
            raise ValidationError("Select at least one participant.")
        if len(participant_ids) != len(set(participant_ids)):
            raise ValidationError("A participant was selected more than once.")
        if not set(participant_ids) <= member_ids:
            raise ValidationError("Every participant must be an active member of the group.")

    @classmethod
    def validate_expense(cls, group_id, data):
        """Check every field and report all problems together."""
        errors, clean = [], {}
        member_ids = {m.user_id for m in cls.get_active_members(group_id)}

        title = (data.get("title") or "").strip()
        if not title or len(title) > 120:
            errors.append("Title is required (maximum 120 characters).")
        clean["title"] = title

        try:
            clean["amount"] = cls.parse_amount(data.get("amount"))
        except ValidationError as error:
            errors += error.errors

        try:
            clean["expense_date"] = date.fromisoformat(data.get("expense_date") or "")
        except ValueError:
            errors.append("Enter a valid date.")

        clean["paid_by"] = data.get("paid_by")
        if clean["paid_by"] not in member_ids:
            errors.append("The payer must be an active member of the group.")

        category_id = data.get("category_id")
        category = db.session.get(Category, category_id) if category_id is not None else None
        if category is None or not category.active:
            errors.append("Select a valid category.")
        clean["category_id"] = category_id

        clean["notes"] = (data.get("notes") or "").strip() or None
        if clean["notes"] and len(clean["notes"]) > 1000:
            errors.append("Notes can be at most 1000 characters.")

        if errors:
            raise ValidationError(errors)
        return clean

    # ---------- splitting ----------
    @staticmethod
    def apply_rounding(amount, base_share, participant_ids):
        """Hand out the leftover 0.01 units one by one so the total is exact."""
        ordered = sorted(participant_ids)
        extra = int((amount - base_share * len(ordered)) / CENT)
        return {uid: base_share + (CENT if i < extra else 0) for i, uid in enumerate(ordered)}

    @staticmethod
    def check_sum(shares, amount):
        total = sum(shares.values(), Decimal("0"))
        if total != amount:
            raise ValidationError(f"Shares add up to {total:.2f} but the expense is {amount:.2f}.")

    @classmethod
    def calculate_split(cls, group_id, amount, method, participant_ids, custom_amounts=None):
        """Return {user_id: share_amount} without saving anything."""
        if method not in SPLIT_METHODS:
            raise ValidationError("Choose an equal or custom split.")
        member_ids = {m.user_id for m in cls.get_active_members(group_id)}
        cls.validate_participants(participant_ids, member_ids)

        if method == "equal":
            base = ExpenseShare.calculate_share(amount, len(participant_ids))
            if base <= 0:
                raise ValidationError("Amount is too small to split between these participants.")
            shares = cls.apply_rounding(amount, base, participant_ids)
        else:
            custom_amounts = custom_amounts or {}
            shares = {uid: cls.parse_amount(custom_amounts.get(uid), "Each custom share")
                      for uid in participant_ids}
        cls.check_sum(shares, amount)
        return shares

    @staticmethod
    def _build_shares(shares):
        return [ExpenseShare(user_id=uid, share_amount=value) for uid, value in shares.items()]

    # ---------- commands ----------
    @classmethod
    def add_expense(cls, user_id, group_id, data):
        """FR-08: validate, split, then save the expense and shares in one transaction."""
        cls.require_member(user_id, group_id)
        errors = []
        try:
            clean = cls.validate_expense(group_id, data)
        except ValidationError as error:
            errors += error.errors
        method = data.get("split_method")
        try:
            # With an invalid amount there is nothing to split yet.
            amount = cls.parse_amount(data.get("amount"))
        except ValidationError:
            raise ValidationError(errors)
        try:
            shares = cls.calculate_split(group_id, amount, method,
                                         data.get("participants", []),
                                         data.get("custom_amounts"))
        except ValidationError as error:
            errors += error.errors
        if errors:
            raise ValidationError(errors)

        expense = Expense(group_id=group_id, split_method=method, **clean)
        expense.shares = cls._build_shares(shares)
        cls._commit(expense)
        return expense

    @classmethod
    def split_expense(cls, user_id, expense_id, method, participant_ids, custom_amounts=None):
        """FR-12: replace the split of an existing expense."""
        expense = cls.get_expense(user_id, expense_id)
        shares = cls.calculate_split(expense.group_id, expense.amount, method,
                                     participant_ids, custom_amounts)
        try:
            # Delete the old rows first so the unique key is not violated.
            expense.shares.clear()
            db.session.flush()
            expense.shares.extend(cls._build_shares(shares))
            expense.split_method = method
        except Exception:
            db.session.rollback()
            raise
        cls._commit(expense)
        return expense

    @staticmethod
    def _commit(expense):
        try:
            db.session.add(expense)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise
