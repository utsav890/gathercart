from dataclasses import dataclass
import re
from typing import Optional

UNIT_CONVERSIONS = {
    "kg": ("g", 1000.0),
    "g": ("g", 1.0),
    "gm": ("g", 1.0),
    "grams": ("g", 1.0),
    "l": ("ml", 1000.0),
    "litre": ("ml", 1000.0),
    "litres": ("ml", 1000.0),
    "ml": ("ml", 1.0),
    "pcs": ("pcs", 1.0),
    "pack": ("pcs", 1.0),
    "sticks": ("pcs", 1.0),
    "tablets": ("pcs", 1.0),
    "capsules": ("pcs", 1.0),
}

QUANTITY_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(kg|gm|grams|g|litres|litre|l|ml|pcs|pack|sticks|tablets|capsules)\b",
    re.IGNORECASE,
)
MODEL_RE = re.compile(r"\b([A-Z]{1,4}-?\d{2,5}[A-Z0-9-]*)\b")
FLAVOUR_WORDS = {
    "chocolate", "vanilla", "strawberry", "mango", "mint", "masala",
    "classic", "original", "salted", "unsalted", "spicy", "lemon", "orange",
}


@dataclass
class NormalizedQuantity:
    value: float
    unit: str  # g, ml, pcs
    raw: str


def extract_normalized_quantity(text: Optional[str]) -> Optional[NormalizedQuantity]:
    if not text:
        return None
    m = QUANTITY_RE.search(text)
    if not m:
        return None
    num = float(m.group(1))
    unit_raw = m.group(2).lower()
    base_unit, factor = UNIT_CONVERSIONS.get(unit_raw, (unit_raw, 1.0))
    return NormalizedQuantity(value=round(num * factor, 3), unit=base_unit, raw=m.group(0))


def extract_model_number(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    m = MODEL_RE.search(text)
    return m.group(1).upper() if m else None


def extract_flavour(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    words = set(re.findall(r"[a-z]+", text.lower()))
    for f in FLAVOUR_WORDS:
        if f in words:
            return f
    return None
