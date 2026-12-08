from datetime import datetime

from app.extensions import db


class Membership(db.Model):
    """Links one user to one group with a role (owner / member) and a status (active / removed)."""

    __tablename__ = "memberships"
    __table_args__ = (db.UniqueConstraint("group_id", "user_id", name="uq_group_user"),)

    OWNER = "owner"
    MEMBER = "member"

    membership_id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.ForeignKey("groups.group_id"), nullable=False)
    user_id = db.Column(db.ForeignKey("users.user_id"), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=MEMBER)
    status = db.Column(db.String(20), nullable=False, default="active")
    joined_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    group = db.relationship("Group", back_populates="memberships")
    user = db.relationship("User")
