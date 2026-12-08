"""ExpenseController: reads requests, calls ExpenseService, picks the view (FR-08, FR-12)."""
from datetime import date

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services.expense_service import ExpenseService, PermissionDenied, ValidationError
from app.session_manager import login_required

expense_bp = Blueprint("expense", __name__, url_prefix="/expenses")


@expense_bp.errorhandler(PermissionDenied)
def permission_denied(error):
    return render_template("expenses/error.html", message=str(error)), 403


def no_group_page():
    return render_template("expenses/error.html",
                           message="Join or create a group before adding an expense.")


def read_split_form():
    participants = request.form.getlist("participants", type=int)
    custom = {uid: request.form.get(f"share_{uid}") for uid in participants}
    return participants, custom


@expense_bp.route("/")
@login_required
def list_expenses():
    user_id = g.user.user_id
    groups = ExpenseService.get_user_groups(user_id)
    if not groups:
        return no_group_page()
    group_id = request.args.get("group_id", groups[0].group_id, type=int)
    expenses = ExpenseService.list_expenses(user_id, group_id)
    return render_template("expenses/list.html", groups=groups, group_id=group_id,
                           expenses=expenses)


@expense_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_expense():
    user_id = g.user.user_id
    groups = ExpenseService.get_user_groups(user_id)
    if not groups:
        return no_group_page()

    source = request.form if request.method == "POST" else request.args
    group_id = source.get("group_id", groups[0].group_id, type=int)
    ExpenseService.require_member(user_id, group_id)
    members = ExpenseService.get_active_members(group_id)

    errors = []
    if request.method == "POST":
        participants, custom = read_split_form()
        data = {
            "title": request.form.get("title"),
            "amount": request.form.get("amount"),
            "expense_date": request.form.get("expense_date"),
            "paid_by": request.form.get("paid_by", type=int),
            "category_id": request.form.get("category_id", type=int),
            "notes": request.form.get("notes"),
            "split_method": request.form.get("split_method"),
            "participants": participants,
            "custom_amounts": custom,
        }
        try:
            expense = ExpenseService.add_expense(user_id, group_id, data)
            flash("Expense saved.", "success")
            return redirect(url_for("expense.show_expense", expense_id=expense.expense_id))
        except ValidationError as error:
            errors = error.errors
        form = dict(request.form.items())
        selected = set(participants)
    else:
        form = {"expense_date": date.today().isoformat(), "paid_by": str(user_id),
                "split_method": "equal"}
        selected = {m.user_id for m in members}

    return render_template(
        "expenses/add_expense.html", groups=groups, group_id=group_id, members=members,
        categories=ExpenseService.get_categories(),
        form=form, selected=selected, errors=errors), (422 if errors else 200)


@expense_bp.route("/<int:expense_id>")
@login_required
def show_expense(expense_id):
    expense = ExpenseService.get_expense(g.user.user_id, expense_id)
    return render_template("expenses/expense_detail.html", expense=expense)


@expense_bp.route("/<int:expense_id>/split", methods=["GET", "POST"])
@login_required
def split_expense(expense_id):
    user_id = g.user.user_id
    expense = ExpenseService.get_expense(user_id, expense_id)
    members = ExpenseService.get_active_members(expense.group_id)

    errors = []
    if request.method == "POST":
        participants, custom = read_split_form()
        try:
            ExpenseService.split_expense(user_id, expense_id, request.form.get("split_method"),
                                         participants, custom)
            flash("Split updated.", "success")
            return redirect(url_for("expense.show_expense", expense_id=expense_id))
        except ValidationError as error:
            errors = error.errors
        form = dict(request.form.items())
        selected = set(participants)
    else:
        form = {"split_method": expense.split_method}
        form.update({f"share_{s.user_id}": f"{s.share_amount:.2f}" for s in expense.shares})
        selected = {s.user_id for s in expense.shares}

    return render_template("expenses/split_expense.html", expense=expense, members=members,
                           form=form, selected=selected,
                           errors=errors), (422 if errors else 200)
