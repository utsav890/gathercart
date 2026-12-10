import json
import re
from typing import Any, Dict, List, Optional

JSONLD_SCRIPT_RE = re.compile(
    r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


def _iter_product_nodes(data: Any) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    if isinstance(data, list):
        for item in data:
            found.extend(_iter_product_nodes(item))
    elif isinstance(data, dict):
        node_type = data.get("@type")
        types = node_type if isinstance(node_type, list) else [node_type]
        if any(isinstance(t, str) and t.lower() in {"product", "productmodel", "individualproduct"} for t in types):
            found.append(data)
        if "@graph" in data:
            found.extend(_iter_product_nodes(data["@graph"]))
        if "mainEntity" in data:
            found.extend(_iter_product_nodes(data["mainEntity"]))
    return found


def _extract_brand(brand_val: Any) -> Optional[str]:
    if isinstance(brand_val, str):
        return brand_val.strip() or None
    if isinstance(brand_val, dict):
        name = brand_val.get("name")
        if isinstance(name, str):
            return name.strip() or None
    return None


def _extract_images(image_val: Any) -> List[str]:
    urls: List[str] = []
    if isinstance(image_val, str):
        urls.append(image_val.strip())
    elif isinstance(image_val, list):
        for item in image_val:
            urls.extend(_extract_images(item))
    elif isinstance(image_val, dict):
        u = image_val.get("url") or image_val.get("contentUrl")
        if isinstance(u, str):
            urls.append(u.strip())
    return [u for u in urls if u]


def parse_jsonld_product(html: str) -> Dict[str, Any]:
    """Extract structured Product schema fields from JSON-LD script blocks."""
    for match in JSONLD_SCRIPT_RE.finditer(html or ""):
        raw = match.group(1).strip()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            continue

        products = _iter_product_nodes(parsed)
        if not products:
            continue

        node = products[0]
        offers = node.get("offers")
        offer_list: List[Dict[str, Any]] = []
        if isinstance(offers, dict):
            offer_list = [offers]
        elif isinstance(offers, list):
            offer_list = [o for o in offers if isinstance(o, dict)]

        # Flatten priceSpecification into offer dict if present
        expanded_offers: List[Dict[str, Any]] = []
        for o in offer_list:
            expanded_offers.append(o)
            ps = o.get("priceSpecification")
            if isinstance(ps, dict):
                expanded_offers.append({**ps, "availability": o.get("availability")})
            elif isinstance(ps, list):
                for item in ps:
                    if isinstance(item, dict):
                        expanded_offers.append({**item, "availability": o.get("availability")})

        gtin = (
            node.get("gtin13")
            or node.get("gtin12")
            or node.get("gtin14")
            or node.get("gtin8")
            or node.get("gtin")
        )

        return {
            "name": node.get("name") if isinstance(node.get("name"), str) else None,
            "description": node.get("description") if isinstance(node.get("description"), str) else None,
            "brand": _extract_brand(node.get("brand")),
            "category": node.get("category") if isinstance(node.get("category"), str) else None,
            "sku": str(node["sku"]).strip() if node.get("sku") else None,
            "gtin": str(gtin).strip() if gtin else None,
            "variant": str(node["size"] or node.get("color") or "").strip() or None
            if (node.get("size") or node.get("color"))
            else None,
            "images": _extract_images(node.get("image")),
            "offers": expanded_offers,
        }

    return {}
