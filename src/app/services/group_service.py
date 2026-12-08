"""GroupService: create groups, join with invite codes, manage members (FR-05, FR-06, FR-07)."""
import secrets
import string
from datetime import datetime

from app.extensions import db
from app.models.group import Group
from app.models.membership import Membership
from app.models.user import User


class GroupService:
    @staticmethod
    def _generate_invite_code(length=8):
        alphabet = string.ascii_uppercase + string.digits
        while True:
            code = "".join(secrets.choice(alphabet) for _ in range(length))
            if not Group.query.filter_by(invite_code=code).first():
                return code

    # ---------- queries ----------
    @staticmethod
    def get_active_membership(group_id, user_id):
        return Membership.query.filter_by(group_id=group_id, user_id=user_id,
                                          status="active").first()

    @staticmethod
    def get_user_groups(user_id):
        return (Group.query.join(Membership, Membership.group_id == Group.group_id)
                .filter(Membership.user_id == user_id, Membership.status == "active")
                .order_by(Group.group_id.desc()).all())

    @staticmethod
    def get_active_members(group_id):
        return (Membership.query.filter_by(group_id=group_id, status="active")
                .order_by(Membership.user_id).all())

    @classmethod
    def is_owner(cls, group_id, user_id):
        membership = cls.get_active_membership(group_id, user_id)
        return membership is not None and membership.role == Membership.OWNER

    @classmethod
    def get_group_members_view(cls, group_id, acting_user_id):
        """Return (group, active members, acting user is owner). Hidden from non-members."""
        group = db.session.get(Group, group_id)
        if group is None or cls.get_active_membership(group_id, acting_user_id) is None:
            # Same answer for "missing" and "not yours", so group IDs cannot be probed.
            raise PermissionError("You are not an active member of this group.")
        return group, cls.get_active_members(group_id), cls.is_owner(group_id, acting_user_id)

    # ---------- FR-05 ----------
    @classmethod
    def create_group(cls, creator_user_id, name, description=None):
        name = (name or "").strip()
        if not name:
            raise ValueError("Group name is required.")
        if len(name) > 100:
            raise ValueError("Group name can be at most 100 characters.")
        description = (description or "").strip() or None
        if description and len(description) > 255:
            raise ValueError("Description can be at most 255 characters.")

        group = Group(group_name=name, description=description,
                      invite_code=cls._generate_invite_code(), created_by=creator_user_id)
        db.session.add(group)
        db.session.flush()
        db.session.add(Membership(group_id=group.group_id, user_id=creator_user_id,
                                  role=Membership.OWNER))
        db.session.commit()
        return group

    # ---------- FR-06 ----------
    @staticmethod
    def _add_or_reactivate(group_id, user_id):
        existing = Membership.query.filter_by(group_id=group_id, user_id=user_id).first()
        if existing:
            if existing.status == "active":
                raise ValueError("This user is already a member of the group.")
            existing.status = "active"
            existing.role = Membership.MEMBER
            existing.joined_at = datetime.now()
            membership = existing
        else:
            membership = Membership(group_id=group_id, user_id=user_id, role=Membership.MEMBER)
            db.session.add(membership)
        db.session.commit()
        return membership

    @classmethod
    def join_group_by_code(cls, user_id, invite_code):
        code = (invite_code or "").strip().upper()
        if not code:
            raise ValueError("Invite code is required.")
        group = Group.query.filter_by(invite_code=code).first()
        if group is None:
            raise ValueError("Invalid invite code.")
        return cls._add_or_reactivate(group.group_id, user_id)

    @classmethod
    def add_member_by_email(cls, group_id, acting_user_id, email):
        if not cls.is_owner(group_id, acting_user_id):
            raise PermissionError("Only the group owner can add members.")
        user = User.query.filter_by(email=(email or "").strip().lower(), status="active").first()
        if user is None:
            raise ValueError("No registered user has this email.")
        return cls._add_or_reactivate(group_id, user.user_id)

    # ---------- FR-07 ----------
    @classmethod
    def promote_member(cls, group_id, acting_user_id, target_user_id):
        if not cls.is_owner(group_id, acting_user_id):
            raise PermissionError("Only the group owner can change roles.")
        target = cls.get_active_membership(group_id, target_user_id)
        if target is None:
            raise ValueError("That user is not an active member of this group.")
        target.role = Membership.OWNER
        db.session.commit()
        return target

    @classmethod
    def remove_member(cls, group_id, acting_user_id, target_user_id):
        """Soft remove: the membership is kept (status 'removed') so past expenses stay intact."""
        if not cls.is_owner(group_id, acting_user_id):
            raise PermissionError("Only the group owner can remove members.")
        target = cls.get_active_membership(group_id, target_user_id)
        if target is None:
            raise ValueError("That user is not an active member of this group.")
        if target.role == Membership.OWNER:
            owners = Membership.query.filter_by(group_id=group_id, role=Membership.OWNER,
                                                status="active").count()
            if owners <= 1:
                raise ValueError("Transfer ownership before removing the last owner.")
        target.status = "removed"
        db.session.commit()
