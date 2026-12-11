import html
import re
from typing import Optional
from urllib.parse import unquote, urlparse

TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
PACK_SIZE_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:ml|ltr|l|litre|litres|g|gm|grams|kg|pcs|pack|capsules|tablets|oz|sheets|w))\b",
    re.IGNORECASE,
)
DECIMAL_HYPHEN_UNIT_RE = re.compile(
    r"(?<!\d)(\d+)-(\d+)-(ltr|l|ml|kg|gm|g|oz|inch|cm|mm)\b",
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
    "prid",
    "prn",
    "buy",
    "shop",
    "store",
    "pd",
    "minutes",
    "now",
    "bbnow",
}

UPPERCASE_ACRONYMS = {
    "ai", "led", "usb", "5g", "4g", "hd", "uhd", "4k", "tv", "ac",
    "ssd", "ram", "rgb", "uv", "spf", "xl", "xxl", "xxxl", "nc",
}

KNOWN_BRAND_TOKENS = {
    "amazon", "amul", "apple", "asus", "bajaj", "boat", "borosil", "casio",
    "cello", "colgate", "daikin", "dell", "dove", "epigamia", "eureka",
    "fastrack", "garmin", "havells", "hp", "iqoo", "jbl", "karcher",
    "lenovo", "levis", "lg", "loreal", "mamaearth", "milton", "minimalist",
    "morphe", "motorola", "nike", "nirmal", "nivea", "oneplus", "oppo",
    "panasonic", "philips", "pigeon", "prestige", "puma", "realme", "redmi",
    "samsung", "sennheiser", "sony", "stovekraft", "titan", "vivo", "whirlpool",
    "xiaomi",
}


def _format_slug_token(token: str) -> str:
    low = token.lower()
    if low in UPPERCASE_ACRONYMS:
        return token.upper()
    if re.match(r"^\d+(\.\d+)?[a-zA-Z]*$", token):
        return token
    return token.capitalize()


def extract_title_from_url_slug(raw_url: Optional[str]) -> Optional[str]:
    """Derive a readable product title from a descriptive URL path slug, preserving decimals and acronyms."""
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
        if re.match(r"^(b0[a-z0-9]{8}|itm[a-z0-9]+|[0-9a-f-]{16,}|[0-9]+)$", low):
            continue
        if "-" in seg or "_" in seg:
            # Preserve decimal numbers before hyphenated units (e.g. 1-5-Ltr -> 1.5-Ltr)
            prepped = DECIMAL_HYPHEN_UNIT_RE.sub(r"\1.\2-\3", seg)
            words = [w for w in re.split(r"[-_]+", prepped) if w]
            alpha_words = [w for w in words if re.search(r"[a-zA-Z]{2,}", w)]
            if len(alpha_words) >= 2 and len(words) > best_score:
                best_score = len(words)
                best_seg = words

    if not best_seg:
        return None

    formatted = " ".join(_format_slug_token(w) for w in best_seg)
    return formatted[:200] if formatted else None


def extract_brand_from_url(raw_url: Optional[str], title: Optional[str] = None) -> Optional[str]:
    """Infer brand from structured URL paths (e.g. Myntra /<cat>/<brand>/<slug>/<id>/buy) or leading slug token."""
    if raw_url:
        parsed = urlparse(raw_url)
        domain = (parsed.hostname or "").lower()
        segments = [unquote(seg).strip() for seg in parsed.path.split("/") if seg.strip()]
        # Myntra pattern: /<category>/<brand>/<slug>/<id>/buy
        if "myntra.com" in domain and len(segments) >= 4 and segments[-1].lower() == "buy":
            brand_seg = segments[1].replace("-", " ").strip()
            if brand_seg and len(brand_seg) >= 2:
                return " ".join(_format_slug_token(w) for w in brand_seg.split())

    if title:
        first_word = re.sub(r"[^a-zA-Z0-9]", "", title.split()[0]).lower() if title.split() else ""
        if first_word in KNOWN_BRAND_TOKENS:
            return "boAt" if first_word == "boat" else title.split()[0].capitalize()

    return None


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
