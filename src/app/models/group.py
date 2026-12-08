from datetime import datetime

from app.extensions import db


class Group(db.Model):
    """A set of people sharing costs (FR-05)."""

    __tablename__ = "groups"

    group_id = db.Column(db.Integer, primary_key=True)
    group_name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255))
    invite_code = db.Column(db.String(16), unique=True, nullable=False)
    created_by = db.Column(db.ForeignKey("users.user_id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    currency_code = db.Column(db.String(3), nullable=False, default="EGP")

    memberships = db.relationship("Membership", back_populates="group",
                                  cascade="all, delete-orphan")
