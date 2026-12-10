from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Category

DEFAULT_CATEGORIES = [
    ("Electronics", "electronics", "cpu"),
    ("Fashion", "fashion", "shirt"),
    ("Beauty", "beauty", "sparkles"),
    ("Personal Care", "personal-care", "heart"),
    ("Grocery", "grocery", "shopping-basket"),
    ("Food and Beverages", "food-beverages", "coffee"),
    ("Home and Kitchen", "home-kitchen", "home"),
    ("Furniture", "furniture", "armchair"),
    ("Books", "books", "book-open"),
    ("Sports and Fitness", "sports-fitness", "dumbbell"),
    ("Toys and Games", "toys-games", "gamepad-2"),
    ("Automotive", "automotive", "car"),
    ("Accessories", "accessories", "watch"),
    ("Other", "other", "tag"),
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
