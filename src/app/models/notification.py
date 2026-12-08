from datetime import datetime

from app.extensions import db


class Notification(db.Model):
    """An in-app message for one user, e.g. a budget warning."""

    __tablename__ = "notifications"

    notification_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.user_id"), nullable=False, index=True)
    type = db.Column(db.String(30), nullable=False, default="general")
    message = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
