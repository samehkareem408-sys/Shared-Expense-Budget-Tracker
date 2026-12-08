"""BudgetController: create budgets and show spending analytics (FR-13, FR-14)."""
from datetime import date

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services.budget_service import (BudgetPermissionError, BudgetService,
                                         BudgetValidationError)
from app.services.group_service import GroupService
from app.session_manager import login_required

budget_bp = Blueprint("budget", __name__, url_prefix="/budgets")


def _parse_date(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


@budget_bp.route("/")
@login_required
def list_budgets():
    budgets = BudgetService.get_user_budgets(g.user.user_id)
    return render_template("budget/budgets.html", budgets=budgets)


@budget_bp.route("/create", methods=["GET", "POST"])
@login_required
def create_budget():
    groups = GroupService.get_user_groups(g.user.user_id)
    if request.method == "POST":
        try:
            budget = BudgetService.create_budget(
                group_id=request.form.get("group_id", type=int),
                created_by=g.user.user_id,
                name=request.form.get("budget_name", ""),
                limit_amount=request.form.get("limit_amount", ""),
                start_date=_parse_date(request.form.get("start_date")),
                end_date=_parse_date(request.form.get("end_date")),
                threshold_percent=request.form.get("threshold_percent", "80"),
            )
            flash("Budget created successfully.", "success")
            return redirect(url_for("budget.budget_detail", budget_id=budget.budget_id))
        except (BudgetValidationError, BudgetPermissionError) as error:
            flash(str(error), "danger")
    return render_template("budget/create_budget.html", groups=groups, form=request.form)


@budget_bp.route("/<int:budget_id>")
@login_required
def budget_detail(budget_id):
    try:
        budget = BudgetService.get_budget(g.user.user_id, budget_id)
    except BudgetPermissionError as error:
        flash(str(error), "danger")
        return redirect(url_for("budget.list_budgets"))
    summary = BudgetService.get_budget_dashboard(budget)
    notifications = BudgetService.get_budget_notifications(g.user.user_id, budget)
    return render_template("budget/spending_analytics.html", budget=budget, summary=summary,
                           notifications=notifications)
