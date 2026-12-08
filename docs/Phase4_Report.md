# Phase 4: Core Functionality Implementation Report

**Project:** SpendWise: Shared Expense & Budget Tracker
**Stack:** Python 3, Flask, Flask-SQLAlchemy, SQLite (development) / MySQL, Bootstrap 5, pytest

## 1. Summary

10 of the 20 functional requirements in the SRS are implemented (50%). The code follows the
MVC pattern from the Phase 3 design: models and services form the Model layer, Flask blueprints
are the Controllers, and Jinja2 templates are the Views.

## 2. MVC mapping

| Layer | Files |
|---|---|
| Model (entities) | `src/app/models/`: user, group, membership, category, expense, expense_share, budget, notification |
| Model (business rules) | `src/app/services/`: auth_service, group_service, expense_service, budget_service |
| Controller | `src/app/controllers/`: auth_controller, group_controller, expense_controller, budget_controller, main_controller |
| View | `src/app/views/`: base.html, auth/, groups/, expenses/, budget/ |
| Infrastructure | `src/app/session_manager.py` (sessions, login_required), `src/app/extensions.py` (database) |

## 3. Traceability: implemented requirements

| FR | Requirement | Controller / routes | Service / model | View | Tests | Status |
|---|---|---|---|---|---|---|
| FR-01 | Register Account | `auth_controller.register` `/register` | `auth_service.register`, `User` | `auth/register.html` | `test_auth.py` | Completed |
| FR-02 | Log In | `auth_controller.login` `/login`, `/dashboard` | `auth_service.authenticate`, `session_manager` | `auth/login.html`, `auth/dashboard.html` | `test_auth.py` | Completed |
| FR-03 | Log Out and Session Control | `auth_controller.logout` `/logout` | `session_manager.end_session`, `login_required` | `base.html` | `test_auth.py` | Completed |
| FR-05 | Create Group | `group_controller.create_group` `/groups/create` | `GroupService.create_group`, `Group`, `Membership` | `groups/index.html` | `test_groups.py` | Completed |
| FR-06 | Invite or Join Group | `/groups/join`, `/groups/<id>/members/add` | `GroupService.join_group_by_code`, `add_member_by_email` | `groups/index.html`, `groups/members.html` | `test_groups.py` | Completed |
| FR-07 | Manage Group Members | `/groups/<id>/members`, `.../promote`, `.../remove` | `GroupService.promote_member`, `remove_member` | `groups/members.html` | `test_groups.py` | Completed |
| FR-08 | Add Expense | `expense_controller.add_expense` `/expenses/add`, `/expenses/` | `ExpenseService.add_expense`, `Expense` | `expenses/add_expense.html`, `expenses/list.html` | `test_expenses.py` | Completed |
| FR-12 | Split Expense | `expense_controller.split_expense` `/expenses/<id>/split` | `ExpenseService.calculate_split`, `ExpenseShare` | `expenses/split_expense.html`, `expenses/_split_fields.html` | `test_expenses.py` | Completed |
| FR-13 | Set Budget | `budget_controller.create_budget` `/budgets/create` | `BudgetService.create_budget`, `Budget` | `budget/create_budget.html` | `test_budget.py` | Completed |
| FR-14 | Monitor Budget | `budget_controller.budget_detail` `/budgets/<id>` | `BudgetService.get_summary`, `create_warning_if_needed`, `Notification` | `budget/spending_analytics.html` | `test_budget.py` | Completed |

## 4. Scheduled for Phase 5

| FR | Requirement | Note |
|---|---|---|
| FR-04 | Manage Profile and Reset Password | |
| FR-09 | Edit Expense | Re-split already exists (FR-12) |
| FR-10 | Delete Expense | |
| FR-11 | Attach Receipt | Optional in the SRS |
| FR-15 | Calculate and View Balances | |
| FR-16 | Record Settlement | |
| FR-17 | Search and Filter History | A per-group expense list exists |
| FR-18 | Export Summary | |
| FR-19 | Notifications | Budget warnings are already stored as notifications; a notifications page is still needed |
| FR-20 | Administration | |

## 5. Business rules implemented

- Passwords are stored only as hashes (Werkzeug). Login shows the same error for a wrong
  password and an unknown email.
- Every private page requires a logged-in, active user. Every POST form carries a CSRF token.
- Group data is visible only to active members. Only owners add, promote or remove members,
  and the last owner cannot be removed. Removed members are kept with status `removed`, so
  past expenses stay intact.
- Expense amounts are positive with at most 2 decimals and stored as DECIMAL(12,2).
  The payer and every participant must be active group members.
- An equal split rounds down and gives the leftover 0.01 units one by one, so the shares always
  add up exactly to the amount (100 / 3 = 33.34 + 33.33 + 33.33). Custom shares must add up
  exactly to the amount. An expense and its shares are saved in one transaction.
- A budget has a positive limit, a valid date range and a 1-100% warning threshold. Spending
  counts the group's expenses dated inside the period. When the threshold is reached, each
  active group member gets one notification.

## 6. Testing

`python -m pytest` runs 65 automated tests (auth, groups, expenses, budgets), including
validation errors, permission checks, rounding and the web routes.

## 7. Deviations from the Phase 3 design

- `Memberships` has a `status` column (needed for "active member" rules) and `Groups` has an
  `invite_code` column (FR-06).
- `Budgets` has a `threshold_percent` column (FR-14 configurable threshold).
- `Notifications` has a `type` column, and `Categories` has an `active` column (from the SRS
  class description).
- `ExpenseShares` references `users.user_id`, as in the Phase 3 database tables.
