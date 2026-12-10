import html
import re
from typing import Optional
from urllib.parse import unquote, urlparse

TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
PACK_SIZE_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:ml|l|litre|litres|g|gm|grams|kg|pcs|pack|capsules|tablets|oz|sheets|w))\b",
    re.IGNORECASE,
)
IGNORED_SLUG_SEGMENTS = {
    "p",
    "pn",
    "dp",
    "gp",
    "product",
    "products",
    "item",
    "items",
    "pvid",
    "buy",
    "shop",
    "store",
    "pd",
}


def extract_title_from_url_slug(raw_url: Optional[str]) -> Optional[str]:
    """Derive a readable product title from a descriptive URL path slug when HTML metadata is unavailable."""
    if not raw_url:
        return None
    parsed = urlparse(raw_url)
    segments = [unquote(seg).strip() for seg in parsed.path.split("/") if seg.strip()]
    best_seg = None
    best_score = 0

    for seg in segments:
        low = seg.lower()
        if low in IGNORED_SLUG_SEGMENTS:
            continue
        # Skip pure IDs, Amazon ASINs (B0...), Flipkart itm..., UUIDs
        if re.match(r"^(b0[a-z0-9]{8}|itm[a-z0-9]+|[0-9a-f-]{16,}|[0-9]+)$", low):
            continue
        if "-" in seg or "_" in seg:
            words = [w for w in re.split(r"[-_]+", seg) if w]
            # Require at least 2 words and some alphabetic content
            alpha_words = [w for w in words if re.search(r"[a-zA-Z]{2,}", w)]
            if len(alpha_words) >= 2 and len(words) > best_score:
                best_score = len(words)
                best_seg = words

    if not best_seg:
        return None

    formatted = " ".join(
        w if re.match(r"^\d+([a-zA-Z]+)?$", w) else w.capitalize()
        for w in best_seg
    )
    return formatted[:200] if formatted else None


def sanitize_text(raw: Optional[str], max_len: int = 1500) -> Optional[str]:
    """Strip HTML tags, unescape entities safely, normalize whitespace, and bound length."""
    if not raw or not isinstance(raw, str):
        return None
    stripped = TAG_RE.sub(" ", raw)
    unescaped = html.unescape(stripped)
    normalized = WHITESPACE_RE.sub(" ", unescaped).strip()
    if not normalized:
        return None
    return normalized[:max_len]


def extract_pack_size(title: Optional[str], description: Optional[str] = None) -> Optional[str]:
    """Detect common pack size or capacity tokens from title/description without inventing data."""
    for text in (title, description):
        if text:
            m = PACK_SIZE_RE.search(text)
            if m:
                return WHITESPACE_RE.sub(" ", m.group(1)).strip()
    return None


def normalize_brand_and_title(brand: Optional[str], title: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    clean_brand = sanitize_text(brand, max_len=100)
    clean_title = sanitize_text(title, max_len=200)
    return clean_brand, clean_title
