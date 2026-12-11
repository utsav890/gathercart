from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models import Category, Product
from app.models.deals import ProductListing, VerifiedDeal
from app.services.discovery.discovery_engine import get_product_comparison
from app.services.link_intelligence.link_preview_service import generate_link_preview
from app.services.link_intelligence.url_validator import UnsafeUrlError
from app.services.serializers import build_product_summary


def tool_search_verified_deals(
    db: Session,
    *,
    keywords: Optional[str] = None,
    max_budget: Optional[Decimal] = None,
    category_slug: Optional[str] = None,
    viewer_id: Optional[str] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    """Retrieve ONLY real, active VerifiedDeals from the database."""
    stmt = (
        select(VerifiedDeal)
        .join(Product, Product.id == VerifiedDeal.product_id)
        .where(VerifiedDeal.status == "active", Product.is_removed.is_(False))
    )

    if keywords:
        tokens = [t.strip() for t in keywords.split() if len(t.strip()) >= 2][:4]
        for tok in tokens:
            like = f"%{tok}%"
            stmt = stmt.where(
                or_(
                    Product.title.ilike(like),
                    Product.brand.ilike(like),
                    Product.description.ilike(like),
                    Product.tags.ilike(like),
                )
            )

    if max_budget is not None:
        stmt = stmt.where(VerifiedDeal.effective_price <= max_budget)

    if category_slug:
        cat = db.scalar(select(Category).where(Category.slug == category_slug))
        if cat:
            stmt = stmt.where(Product.category_id == cat.id)

    deals = db.scalars(
        stmt.order_by(desc(VerifiedDeal.savings_percentage), desc(VerifiedDeal.verified_at)).limit(limit)
    ).all()

    results: List[Dict[str, Any]] = []
    for d in deals:
        prod = db.get(Product, d.product_id)
        lst = db.get(ProductListing, d.cheapest_listing_id)
        if not prod or not lst:
            continue
        summary = build_product_summary(db, prod, viewer_id)
        results.append(
            {
                "deal_id": d.id,
                "product_id": d.product_id,
                "title": prod.title,
                "brand": prod.brand,
                "platform": d.platform,
                "effective_price": float(d.effective_price),
                "competitor_price": float(d.competitor_price),
                "savings_amount": float(d.savings_amount),
                "savings_percentage": float(d.savings_percentage),
                "comparison_count": d.comparison_count,
                "cheapest_url": lst.original_url,
                "verified_at": d.verified_at.isoformat(),
                "product": summary.model_dump(),
            }
        )
    return results


def tool_search_community_products(
    db: Session,
    *,
    keywords: Optional[str] = None,
    max_budget: Optional[Decimal] = None,
    category_slug: Optional[str] = None,
    viewer_id: Optional[str] = None,
    limit: int = 6,
) -> List[Dict[str, Any]]:
    """Retrieve real community-shared products from the database."""
    stmt = select(Product).where(Product.is_removed.is_(False))
    if keywords:
        tokens = [t.strip() for t in keywords.split() if len(t.strip()) >= 2][:4]
        for tok in tokens:
            like = f"%{tok}%"
            stmt = stmt.where(
                or_(
                    Product.title.ilike(like),
                    Product.brand.ilike(like),
                    Product.description.ilike(like),
                    Product.tags.ilike(like),
                )
            )
    if category_slug:
        cat = db.scalar(select(Category).where(Category.slug == category_slug))
        if cat:
            stmt = stmt.where(Product.category_id == cat.id)

    products = db.scalars(stmt.order_by(desc(Product.created_at)).limit(limit * 2)).all()
    out: List[Dict[str, Any]] = []
    for p in products:
        summary = build_product_summary(db, p, viewer_id)
        if max_budget is not None and summary.latest_observed_price is not None:
            if summary.latest_observed_price > max_budget:
                continue
        out.append(summary.model_dump())
        if len(out) >= limit:
            break
    return out


def tool_compare_product(db: Session, product_id: str, location: Optional[str] = None) -> Optional[Dict[str, Any]]:
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        return None
    return get_product_comparison(db, product, location=location)


def tool_analyze_url(db: Session, url: str, viewer_id: Optional[str] = None) -> Dict[str, Any]:
    try:
        return generate_link_preview(
            db,
            raw_url=url,
            viewer_id=viewer_id,
            resolve_dns=False,
            allow_network_fetch=True,
        )
    except UnsafeUrlError as exc:
        return {"error": str(exc)}
