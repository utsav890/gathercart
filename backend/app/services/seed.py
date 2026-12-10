from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Category

DEFAULT_CATEGORIES = [
    ("Electronics & Gadgets", "electronics-gadgets", "cpu"),
    ("Home & Kitchen", "home-kitchen", "home"),
    ("Fashion & Apparel", "fashion-apparel", "shirt"),
    ("Groceries & Essentials", "groceries-essentials", "shopping-basket"),
    ("Beauty & Personal Care", "beauty-personal-care", "sparkles"),
    ("Books & Stationery", "books-stationery", "book-open"),
    ("Sports & Outdoors", "sports-outdoors", "compass"),
    ("Dorm & Hostel", "dorm-hostel", "lamp"),
]


def ensure_default_categories(db: Session) -> None:
    """Seed standard shopping categories if missing (no fake products or users)."""
    existing_slugs = set(db.scalars(select(Category.slug)).all())
    added = False
    for name, slug, icon in DEFAULT_CATEGORIES:
        if slug not in existing_slugs:
            db.add(Category(name=name, slug=slug, icon=icon))
            added = True
    if added:
        db.commit()
