from dataclasses import dataclass
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.product import Product, ProductLink


@dataclass
class DuplicateCheckResult:
    exists: bool
    match_type: Optional[str] = None  # canonical_url, original_url, gtin, brand_title
    product: Optional[Product] = None


def detect_duplicate_product(
    db: Session,
    *,
    canonical_url: Optional[str] = None,
    original_url: Optional[str] = None,
    gtin: Optional[str] = None,
    brand: Optional[str] = None,
    title: Optional[str] = None,
    variant: Optional[str] = None,
) -> DuplicateCheckResult:
    """Detect existing products by canonical URL, original URL, GTIN, or brand+title."""
    if canonical_url or original_url:
        conditions = []
        if canonical_url:
            conditions.append(ProductLink.normalized_url == canonical_url)
        if original_url:
            conditions.append(ProductLink.url == original_url)

        link = db.scalar(
            select(ProductLink)
            .join(Product, Product.id == ProductLink.product_id)
            .where(
                or_(*conditions),
                ProductLink.is_removed.is_(False),
                Product.is_removed.is_(False),
            )
        )
        if link:
            prod = db.get(Product, link.product_id)
            if prod:
                match_type = "canonical_url" if link.normalized_url == canonical_url else "original_url"
                return DuplicateCheckResult(exists=True, match_type=match_type, product=prod)

    if gtin:
        clean_gtin = gtin.strip()
        if clean_gtin:
            prod = db.scalar(
                select(Product).where(Product.gtin == clean_gtin, Product.is_removed.is_(False))
            )
            if prod:
                return DuplicateCheckResult(exists=True, match_type="gtin", product=prod)

    if brand and title:
        stmt = select(Product).where(
            func.lower(Product.brand) == brand.strip().lower(),
            func.lower(Product.title) == title.strip().lower(),
            Product.is_removed.is_(False),
        )
        candidates = db.scalars(stmt).all()
        for cand in candidates:
            # Do not merge unrelated product variants
            cand_var = (cand.variant or "").strip().lower()
            req_var = (variant or "").strip().lower()
            if cand_var == req_var or (not cand_var and not req_var):
                return DuplicateCheckResult(exists=True, match_type="brand_title", product=cand)

    return DuplicateCheckResult(exists=False)
