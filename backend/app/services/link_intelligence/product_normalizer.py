import html
import re
from typing import Optional

TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
PACK_SIZE_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:ml|l|litre|litres|g|gm|grams|kg|pcs|pack|capsules|tablets|oz|sheets|w))\b",
    re.IGNORECASE,
)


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
