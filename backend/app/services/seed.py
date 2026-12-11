from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.product import Category, Product

DEFAULT_CATEGORIES = [
    ("Electronics & Gadgets", "electronics", "cpu"),
    ("Fashion & Apparel", "fashion", "shirt"),
    ("Beauty & Personal Care", "beauty-personal-care", "sparkles"),
    ("Groceries & Essentials", "groceries", "shopping-basket"),
    ("Food & Beverages", "food-beverages", "coffee"),
    ("Home & Kitchen", "home-kitchen", "home"),
    ("Furniture", "furniture", "armchair"),
    ("Books & Stationery", "books", "book-open"),
    ("Sports & Fitness", "sports-fitness", "dumbbell"),
    ("Toys & Games", "toys-games", "gamepad-2"),
    ("Automotive", "automotive", "car"),
    ("Accessories", "accessories", "watch"),
    ("Other", "other", "tag"),
]

LEGACY_SLUG_MERGE_MAP = {
    "electronics-gadgets": "electronics",
    "fashion-apparel": "fashion",
    "beauty": "beauty-personal-care",
    "personal-care": "beauty-personal-care",
    "grocery": "groceries",
    "groceries-essentials": "groceries",
    "books-stationery": "books",
    "sports-outdoors": "sports-fitness",
    "dorm-hostel": "home-kitchen",
}


def ensure_default_categories(db: Session) -> None:
    """Seed canonical categories and merge any legacy duplicate category slugs."""
    existing = {c.slug: c for c in db.scalars(select(Category)).all()}
    changed = False

    for name, slug, icon in DEFAULT_CATEGORIES:
        if slug not in existing:
            cat = Category(name=name, slug=slug, icon=icon)
            db.add(cat)
            db.flush()
            existing[slug] = cat
            changed = True
        elif existing[slug].name != name:
            existing[slug].name = name
            changed = True

    # Merge legacy duplicate categories into canonical slugs
    for old_slug, target_slug in LEGACY_SLUG_MERGE_MAP.items():
        old_cat = existing.get(old_slug)
        target_cat = existing.get(target_slug)
        if old_cat and target_cat and old_cat.id != target_cat.id:
            products = db.scalars(select(Product).where(Product.category_id == old_cat.id)).all()
            for p in products:
                p.category_id = target_cat.id
            db.delete(old_cat)
            changed = True

    if changed:
        db.commit()
