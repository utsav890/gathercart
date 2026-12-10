from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

CATEGORY_KEYWORDS: List[Tuple[str, str, List[str]]] = [
    ("electronics", "Electronics", ["laptop", "phone", "smartphone", "earbuds", "headphones", "speaker", "charger", "power bank", "usb", "keyboard", "mouse", "monitor", "tv", "camera", "smartwatch", "tablet", "ssd", "router", "bluetooth"]),
    ("home-kitchen", "Home and Kitchen", ["kettle", "mixer", "blender", "cooker", "pan", "cookware", "mug", "bottle", "lamp", "bedsheet", "towel", "curtain", "vacuum", "iron", "storage", "organizer", "kitchen", "air fryer", "toaster", "coffee maker", "dhoop", "agarbatti", "incense", "candle", "diya", "pooja"]),
    ("furniture", "Furniture", ["chair", "desk", "table", "sofa", "bed", "mattress", "wardrobe", "bookshelf", "cabinet", "stool", "recliner"]),
    ("fashion", "Fashion", ["shirt", "t-shirt", "jeans", "dress", "jacket", "hoodie", "kurta", "saree", "sneakers", "shoes", "sandals", "heels", "trousers", "skirt", "apparel", "clothing"]),
    ("beauty", "Beauty", ["lipstick", "serum", "foundation", "mascara", "eyeliner", "blush", "makeup", "perfume", "fragrance", "nail polish", "concealer", "highlighter"]),
    ("personal-care", "Personal Care", ["shampoo", "conditioner", "face wash", "moisturizer", "sunscreen", "soap", "body wash", "toothbrush", "toothpaste", "trimmer", "razor", "deodorant", "skincare", "lotion"]),
    ("grocery", "Grocery", ["rice", "atta", "flour", "dal", "lentils", "oil", "ghee", "sugar", "salt", "spices", "detergent", "dishwash", "oat", "milk", "grocery", "pantry"]),
    ("food-beverages", "Food and Beverages", ["coffee", "tea", "matcha", "chocolate", "snack", "biscuit", "cookies", "protein bar", "juice", "soda", "beverage", "noodles", "pasta", "granola"]),
    ("books", "Books", ["book", "paperback", "hardcover", "novel", "biography", "textbook", "workbook", "notebook", "journal", "diary", "author"]),
    ("sports-fitness", "Sports and Fitness", ["yoga mat", "dumbbell", "treadmill", "cycle", "bicycle", "badminton", "cricket", "football", "gym", "fitness", "resistance band", "running"]),
    ("toys-games", "Toys and Games", ["lego", "puzzle", "board game", "doll", "action figure", "toy", "plush", "rc car", "card game"]),
    ("automotive", "Automotive", ["car", "bike", "helmet", "dashcam", "tyre", "tire", "wiper", "car cover", "engine oil", "motorcycle"]),
    ("accessories", "Accessories", ["backpack", "bag", "wallet", "belt", "sunglasses", "watch", "cap", "hat", "umbrella", "luggage", "suitcase", "phone case", "cover"]),
]


@dataclass
class CategoryClassification:
    category_slug: str
    category_name: str
    method: str
    confidence: float


def classify_product_category(
    *,
    title: Optional[str],
    description: Optional[str] = None,
    raw_category: Optional[str] = None,
    brand: Optional[str] = None,
) -> CategoryClassification:
    """Classify a product into one of the standard GatherCart categories."""
    combined = " ".join(
        part.lower() for part in (raw_category, title, description, brand) if part
    )
    if not combined.strip():
        return CategoryClassification(
            category_slug="other",
            category_name="Other",
            method="fallback",
            confidence=0.2,
        )

    best_slug = "other"
    best_name = "Other"
    best_score = 0

    for slug, name, keywords in CATEGORY_KEYWORDS:
        score = 0
        for kw in keywords:
            if kw in combined:
                # Longer multi-word phrases and raw_category matches score higher
                weight = 2 if " " in kw else 1
                if raw_category and kw in raw_category.lower():
                    weight += 2
                score += weight
        if score > best_score:
            best_score = score
            best_slug = slug
            best_name = name

    if best_score == 0:
        return CategoryClassification(
            category_slug="other",
            category_name="Other",
            method="fallback",
            confidence=0.25,
        )

    confidence = min(0.95, 0.5 + 0.15 * best_score)
    return CategoryClassification(
        category_slug=best_slug,
        category_name=best_name,
        method="keyword_metadata",
        confidence=round(confidence, 2),
    )
