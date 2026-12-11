from typing import Optional
from rapidfuzz import fuzz

BRAND_ALIASES = {
    "hul": "hindustan unilever",
    "p&g": "procter & gamble",
    "pg": "procter & gamble",
    "boat": "boat",
    "mi": "xiaomi",
    "redmi": "xiaomi",
    "lg": "lg",
    "samsung": "samsung",
    "amul": "amul",
    "borosil": "borosil",
    "pigeon": "pigeon",
    "nirmal": "nirmal",
}


def normalize_brand(brand: Optional[str]) -> Optional[str]:
    if not brand:
        return None
    clean = brand.strip().lower()
    return BRAND_ALIASES.get(clean, clean)


def compare_brands(brand_a: Optional[str], brand_b: Optional[str]) -> tuple[float, bool]:
    """Return (score_0_to_100, is_hard_mismatch)."""
    na = normalize_brand(brand_a)
    nb = normalize_brand(brand_b)
    if not na or not nb:
        return 50.0, False  # Neutral when one side lacks brand
    if na == nb:
        return 100.0, False
    score = float(fuzz.token_sort_ratio(na, nb))
    if score < 70.0:
        return score, True
    return score, False
