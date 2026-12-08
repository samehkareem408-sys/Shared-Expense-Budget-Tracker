"""GroupController: group pages and member management (FR-05, FR-06, FR-07)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app.services.group_service import GroupService
from app.session_manager import login_required

group_bp = Blueprint("groups", __name__, url_prefix="/groups")


@group_bp.route("/")
@login_required
def index():
    groups = GroupService.get_user_groups(g.user.user_id)
    return render_template("groups/index.html", groups=groups)


@group_bp.route("/create", methods=["POST"])
@login_required
def create_group():
    try:
        group = GroupService.create_group(g.user.user_id, request.form.get("name"),
                                          request.form.get("description"))
        flash(f"Group created. Invite code: {group.invite_code}", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("groups.index"))


@group_bp.route("/join", methods=["POST"])
@login_required
def join_group():
    try:
        membership = GroupService.join_group_by_code(g.user.user_id,
                                                     request.form.get("invite_code"))
        flash(f"You joined {membership.group.group_name}.", "success")
    except ValueError as error:
        flash(str(error), "danger")
    return redirect(url_for("groups.index"))


@group_bp.route("/<int:group_id>/members")
@login_required
def members(group_id):
    try:
        group, rows, is_owner = GroupService.get_group_members_view(group_id, g.user.user_id)
    except PermissionError as error:
        flash(str(error), "danger")
        return redirect(url_for("groups.index"))
    return render_template("groups/members.html", group=group, members=rows, is_owner=is_owner)


def _member_action(group_id, action, success_message):
    try:
        action()
        flash(success_message, "success")
    except (ValueError, PermissionError) as error:
        flash(str(error), "danger")
    return redirect(url_for("groups.members", group_id=group_id))


@group_bp.route("/<int:group_id>/members/add", methods=["POST"])
@login_required
def add_member(group_id):
    return _member_action(group_id, lambda: GroupService.add_member_by_email(
        group_id, g.user.user_id, request.form.get("email")), "Member added.")


@group_bp.route("/<int:group_id>/members/<int:target_user_id>/promote", methods=["POST"])
@login_required
def promote_member(group_id, target_user_id):
    return _member_action(group_id, lambda: GroupService.promote_member(
        group_id, g.user.user_id, target_user_id), "Member is now an owner.")


@group_bp.route("/<int:group_id>/members/<int:target_user_id>/remove", methods=["POST"])
@login_required
def remove_member(group_id, target_user_id):
    return _member_action(group_id, lambda: GroupService.remove_member(
        group_id, g.user.user_id, target_user_id), "Member removed.")
