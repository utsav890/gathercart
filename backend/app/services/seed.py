from sqlalchemy import select, update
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

# Maps legacy slugs (or legacy names) -> canonical slug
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


def _reassign_and_delete(db: Session, legacy_cat: Category, canonical_cat: Category) -> None:
    """Reassign all foreign key references from legacy_cat to canonical_cat, then delete legacy_cat."""
    if legacy_cat.id == canonical_cat.id:
        return
    db.execute(
        update(Product)
        .where(Product.category_id == legacy_cat.id)
        .values(category_id=canonical_cat.id)
    )
    db.flush()
    db.delete(legacy_cat)
    db.flush()


def ensure_default_categories(db: Session) -> None:
    """Idempotently seed canonical categories using safe merge-before-rename consolidation."""
    all_cats = db.scalars(select(Category)).all()
    by_slug = {c.slug: c for c in all_cats}
    by_name = {c.name: c for c in all_cats}
    canonical_name_by_slug = {slug: name for name, slug, _ in DEFAULT_CATEGORIES}

    # Phase 1: Merge any duplicate rows BEFORE any rename or insert
    for old_slug, target_slug in LEGACY_SLUG_MERGE_MAP.items():
        old_cat = by_slug.get(old_slug)
        if not old_cat:
            continue

        target_name = canonical_name_by_slug[target_slug]
        target_cat = by_slug.get(target_slug) or by_name.get(target_name)

        if target_cat and target_cat.id != old_cat.id:
            # Case A: Both legacy and canonical rows exist -> reassign FKs & delete legacy
            _reassign_and_delete(db, old_cat, target_cat)
            by_slug.pop(old_slug, None)
            if by_name.get(old_cat.name) and by_name[old_cat.name].id == old_cat.id:
                by_name.pop(old_cat.name, None)
        elif not target_cat:
            # Case B: Legacy exists and canonical does not -> safe rename
            by_name.pop(old_cat.name, None)
            by_slug.pop(old_slug, None)
            old_cat.slug = target_slug
            old_cat.name = target_name
            db.flush()
            by_slug[target_slug] = old_cat
            by_name[target_name] = old_cat

    # Phase 2: Ensure all canonical categories exist and have canonical names without collisions
    for name, slug, icon in DEFAULT_CATEGORIES:
        slug_cat = by_slug.get(slug)
        name_cat = by_name.get(name)

        if slug_cat and name_cat and slug_cat.id != name_cat.id:
            # Collision between a row holding target slug and another holding target name
            _reassign_and_delete(db, slug_cat, name_cat)
            by_slug.pop(slug, None)
            name_cat.slug = slug
            name_cat.icon = icon
            db.flush()
            by_slug[slug] = name_cat
        elif slug_cat:
            if slug_cat.name != name:
                by_name.pop(slug_cat.name, None)
                slug_cat.name = name
                by_name[name] = slug_cat
            if slug_cat.icon != icon:
                slug_cat.icon = icon
            db.flush()
        elif name_cat:
            by_slug.pop(name_cat.slug, None)
            name_cat.slug = slug
            name_cat.icon = icon
            db.flush()
            by_slug[slug] = name_cat
        else:
            # Case C: Neither exists -> insert new canonical category
            cat = Category(name=name, slug=slug, icon=icon)
            db.add(cat)
            db.flush()
            by_slug[slug] = cat
            by_name[name] = cat

    db.commit()
