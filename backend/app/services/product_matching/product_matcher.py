import re
from typing import Any, Dict, List, Optional
from rapidfuzz import fuzz

from app.services.product_matching.attribute_matcher import (
    extract_flavour,
    extract_model_number,
    extract_normalized_quantity,
)
from app.services.product_matching.brand_matcher import compare_brands
from app.services.product_matching.matching_config import (
    POSSIBLE_MATCH_THRESHOLD,
    STRONG_MATCH_THRESHOLD,
    WEIGHTS,
)


def _clean_name(name: Optional[str]) -> str:
    if not name:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s]", " ", name.lower())).strip()


def match_products(
    product_a: Dict[str, Optional[str]],
    product_b: Dict[str, Optional[str]],
) -> Dict[str, Any]:
    """Deterministic RapidFuzz + attribute-rule product matcher with hard rejection rules."""
    reasons: List[str] = []
    mismatches: List[str] = []

    # 1. Brand check
    brand_score, brand_mismatch = compare_brands(product_a.get("brand"), product_b.get("brand"))
    if brand_mismatch:
        mismatches.append("brand")
    elif brand_score >= 95:
        reasons.append("brand_match")

    # 2. Quantity / Weight / Volume check
    qa = extract_normalized_quantity(product_a.get("pack_size") or product_a.get("title"))
    qb = extract_normalized_quantity(product_b.get("pack_size") or product_b.get("title"))
    qty_score = 50.0
    if qa and qb:
        if qa.unit != qb.unit or abs(qa.value - qb.value) > 0.01:
            mismatches.append("quantity")
            qty_score = 0.0
        else:
            qty_score = 100.0
            reasons.append("quantity_match")

    # 3. Variant / Flavour / Model check
    va = (product_a.get("variant") or "").strip().lower()
    vb = (product_b.get("variant") or "").strip().lower()
    variant_score = 60.0
    if va and vb:
        if va != vb:
            mismatches.append("variant")
            variant_score = 0.0
        else:
            variant_score = 100.0
            reasons.append("variant_match")

    fa = extract_flavour(product_a.get("title"))
    fb = extract_flavour(product_b.get("title"))
    if fa and fb and fa != fb:
        mismatches.append("flavour")

    ma = extract_model_number(product_a.get("title"))
    mb = extract_model_number(product_b.get("title"))
    if ma and mb and ma != mb:
        mismatches.append("model_number")

    # 4. Name similarity (RapidFuzz)
    na = _clean_name(product_a.get("title"))
    nb = _clean_name(product_b.get("title"))
    name_score = float(fuzz.token_sort_ratio(na, nb)) if (na and nb) else 0.0
    if name_score >= 85:
        reasons.append("name_similarity")

    # 5. Category similarity
    ca = (product_a.get("category") or "").strip().lower()
    cb = (product_b.get("category") or "").strip().lower()
    cat_score = 100.0 if (ca and cb and ca == cb) else (50.0 if (not ca or not cb) else 0.0)

    weighted = (
        brand_score * WEIGHTS["brand"]
        + name_score * WEIGHTS["name"]
        + qty_score * WEIGHTS["quantity"]
        + variant_score * WEIGHTS["variant"]
        + cat_score * WEIGHTS["category"]
    )
    final_score = round(weighted)

    # Hard rejection rules: never classify different brands/quantities/variants/flavours/models as identical
    if mismatches:
        if "brand" in mismatches and name_score >= 70 and "quantity" not in mismatches:
            status = "alternative_product"
        else:
            status = "mismatch"
        return {
            "match_score": min(final_score, 49) if status == "mismatch" else final_score,
            "match_status": status,
            "matching_reasons": reasons,
            "mismatched_attributes": mismatches,
            "verification_required": True,
        }

    if final_score >= STRONG_MATCH_THRESHOLD and name_score >= 75:
        status = "strong_match"
        verification_required = False
    elif final_score >= POSSIBLE_MATCH_THRESHOLD:
        status = "possible_match"
        verification_required = True
    else:
        status = "mismatch"
        verification_required = True

    return {
        "match_score": final_score,
        "match_status": status,
        "matching_reasons": reasons,
        "mismatched_attributes": mismatches,
        "verification_required": verification_required,
    }
