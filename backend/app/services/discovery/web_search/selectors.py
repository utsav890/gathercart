import json
import os
import re
from typing import Any, Dict

from bs4 import BeautifulSoup
from urllib.parse import urlparse


_PLATFORM_SELECTORS: Dict[str, Any] = {}


def _load_platform_selectors() -> Dict[str, Any]:
    global _PLATFORM_SELECTORS
    if not _PLATFORM_SELECTORS:
        selectors_path = os.path.join(
            os.path.dirname(__file__), "platform_selectors.json"
        )
        try:
            with open(selectors_path, "r") as f:
                _PLATFORM_SELECTORS = json.load(f)
        except Exception:
            _PLATFORM_SELECTORS = {}
    return _PLATFORM_SELECTORS


def extract_with_platform_selectors(
    html_text: str,
    url: str,
) -> Dict[str, Any]:
    """Extract metadata using platform-specific CSS selectors."""
    selectors_config = _load_platform_selectors()
    domain = urlparse(url).netloc.lower().replace("www.", "")

    # Find matching platform config
    config = None
    for platform_domain, pcfg in selectors_config.items():
        if platform_domain in domain:
            config = pcfg
            break

    if not config:
        return {}

    soup = BeautifulSoup(html_text, "html.parser")
    results: Dict[str, Any] = {}

    for field, selectors in config.get("selectors", {}).items():
        for selector in selectors:
            try:
                elements = soup.select(selector)
                if elements:
                    if field in ["price", "mrp"]:
                        text = elements[0].get_text(strip=True)
                        price_match = re.search(r"[\d,]+\.?\d*", text.replace(",", ""))
                        if price_match:
                            results[field] = float(price_match.group())
                            break
                    elif field == "image":
                        img = elements[0]
                        src = img.get("src") or img.get("data-src") or img.get("data-lazy")
                        if src and src.startswith("http"):
                            results[field] = src
                            break
                    else:
                        results[field] = elements[0].get_text(strip=True)
                        break
            except Exception:
                continue

    return results