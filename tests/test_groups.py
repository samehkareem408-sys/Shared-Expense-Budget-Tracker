"""Tests for FR-05 Create Group, FR-06 Invite or Join Group, FR-07 Manage Group Members."""
import pytest

from app.extensions import db
from app.models.membership import Membership
from app.models.user import User
from app.services.group_service import GroupService
from conftest import log_in_as


@pytest.fixture
def users(app):
    people = [User(full_name=name, email=f"{name.lower()}@example.com", password_hash="x")
              for name in ("Ahmed", "Omar", "Mariam")]
    db.session.add_all(people)
    db.session.commit()
    return [u.user_id for u in people]


def member_ids(group_id):
    return [m.user_id for m in GroupService.get_active_members(group_id)]


def test_creator_becomes_owner(users):
    group = GroupService.create_group(users[0], "Trip", "Weekend trip")
    assert group.invite_code
    assert GroupService.is_owner(group.group_id, users[0])
    assert member_ids(group.group_id) == [users[0]]


def test_group_name_is_required(users):
    with pytest.raises(ValueError):
        GroupService.create_group(users[0], "   ")


def test_join_by_code_and_no_duplicate(users):
    group = GroupService.create_group(users[0], "Flatmates")
    membership = GroupService.join_group_by_code(users[1], group.invite_code.lower())
    assert membership.role == Membership.MEMBER
    with pytest.raises(ValueError):
        GroupService.join_group_by_code(users[1], group.invite_code)


def test_invalid_code_is_rejected(users):
    with pytest.raises(ValueError):
        GroupService.join_group_by_code(users[1], "NOTREAL1")


def test_owner_adds_member_by_email(users):
    group = GroupService.create_group(users[0], "Team")
    GroupService.add_member_by_email(group.group_id, users[0], "OMAR@example.com")
    assert member_ids(group.group_id) == users[:2]
    with pytest.raises(ValueError):
        GroupService.add_member_by_email(group.group_id, users[0], "nobody@example.com")


def test_non_member_cannot_see_group(users):
    group = GroupService.create_group(users[0], "Private")
    with pytest.raises(PermissionError):
        GroupService.get_group_members_view(group.group_id, users[2])


def test_promote_remove_and_protect_last_owner(users):
    group = GroupService.create_group(users[0], "Project")
    GroupService.join_group_by_code(users[1], group.invite_code)
    GroupService.promote_member(group.group_id, users[0], users[1])
    assert GroupService.is_owner(group.group_id, users[1])

    GroupService.remove_member(group.group_id, users[0], users[1])
    assert member_ids(group.group_id) == [users[0]]
    # History is kept: the membership row still exists with status "removed".
    assert Membership.query.filter_by(user_id=users[1], status="removed").count() == 1

    with pytest.raises(ValueError):
        GroupService.remove_member(group.group_id, users[0], users[0])


def test_member_cannot_remove_others(users):
    group = GroupService.create_group(users[0], "Team")
    GroupService.join_group_by_code(users[1], group.invite_code)
    with pytest.raises(PermissionError):
        GroupService.remove_member(group.group_id, users[1], users[0])


def test_removed_member_can_rejoin(users):
    group = GroupService.create_group(users[0], "Team")
    GroupService.join_group_by_code(users[1], group.invite_code)
    GroupService.remove_member(group.group_id, users[0], users[1])
    GroupService.join_group_by_code(users[1], group.invite_code)
    assert member_ids(group.group_id) == users[:2]


def test_group_pages(client, users):
    assert client.get("/groups/").status_code == 302  # login required
    log_in_as(client, users[0])
    response = client.post("/groups/create", data={"name": "Apartment"}, follow_redirects=True)
    assert b"Apartment" in response.data
    group_id = GroupService.get_user_groups(users[0])[0].group_id
    assert client.get(f"/groups/{group_id}/members").status_code == 200
    log_in_as(client, users[2])
    response = client.get(f"/groups/{group_id}/members", follow_redirects=True)
    assert b"not an active member" in response.data
