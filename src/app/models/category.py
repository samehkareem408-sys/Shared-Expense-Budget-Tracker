from app.extensions import db

DEFAULT_CATEGORIES = ("Food", "Transport", "Utilities", "Rent", "Other")


class Category(db.Model):
    """Classifies expenses for filtering and reporting."""

    __tablename__ = "categories"

    category_id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(60), unique=True, nullable=False)
    description = db.Column(db.String(255))
    active = db.Column(db.Boolean, nullable=False, default=True)
