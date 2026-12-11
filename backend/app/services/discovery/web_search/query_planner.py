import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.ai.base_provider import BaseAIProvider
from app.services.ai.nemotron_provider import NemotronProvider


@dataclass
class SearchQueryPlan:
    queries: List[str]
    method: str  # "nemotron" or "deterministic"
    platform_targets: List[str]


WEB_SEARCH_QUERY_PLANNING_PROMPT = (
    "You are GatherCart's search query planner for Indian shopping platforms. "
    "Given a product name, brand, quantity, and list of target platforms, "
    "generate 1-2 targeted search queries PER PLATFORM that will find real "
    "product pages with prices.\n\n"
    "RULES:\n"
    "1. Return ONLY valid JSON with key 'queries' (array of strings).\n"
    "2. Each query must include the platform name or domain.\n"
    "3. Include quantity/unit in queries (e.g., '1L', '1 litre', '500ml').\n"
    "4. Use Indian context: 'price India', 'buy online', 'delivery'.\n"
    "5. Quick-commerce platforms: add 'price', 'delivery', 'app'.\n"
    "6. Marketplaces: add 'site:domain.com', 'price', 'offer'.\n"
    "7. Maximum 20 queries total.\n"
    "8. No duplicate queries.\n\n"
    "Example output:\n"
    "{\n"
    '  "queries": [\n'
    '    "Amul Taaza milk 1L Blinkit price",\n'
    '    "Amul Taaza milk 1 litre Zepto delivery",\n'
    '    "Amul Taaza milk 1L site:zepto.com",\n'
    '    "Amul Taaza 1L BigBasket price",\n'
    '    "Amul Taaza milk 1 litre Amazon India"\n'
    '  ]\n'
    "}"
)


DETERMINISTIC_QUERY_TEMPLATES = {
    "blinkit": [
        "{product} {quantity} Blinkit price",
        "{product} {quantity} Blinkit delivery",
        "{brand} {product} {quantity} Blinkit",
    ],
    "zepto": [
        "{product} {quantity} Zepto price",
        "{product} {quantity} Zepto 10 min delivery",
        "{brand} {product} {quantity} Zepto",
    ],
    "instamart": [
        "{product} {quantity} Swiggy Instamart price",
        "{product} {quantity} Instamart delivery",
    ],
    "flipkart_minutes": [
        "{product} {quantity} Flipkart Minutes price",
        "{product} {quantity} Flipkart Minutes",
    ],
    "flipkart": [
        "{product} {quantity} site:flipkart.com price",
        "{brand} {product} {quantity} Flipkart",
    ],
    "amazon_now": [
        "{product} {quantity} Amazon Now price",
        "{product} {quantity} Amazon Fresh",
    ],
    "amazon": [
        "{product} {quantity} site:amazon.in price",
        "{brand} {product} {quantity} Amazon India",
    ],
    "bigbasket_now": [
        "{product} {quantity} BigBasket Now price",
        "{product} {quantity} BB Now delivery",
    ],
    "bigbasket": [
        "{product} {quantity} site:bigbasket.com price",
        "{brand} {product} {quantity} BigBasket",
    ],
    "myntra": [
        "{product} {quantity} site:myntra.com price",
        "{brand} {product} {quantity} Myntra",
    ],
}


PLATFORM_CATEGORIES = {
    "blinkit": "quick_commerce",
    "zepto": "quick_commerce",
    "instamart": "quick_commerce",
    "flipkart_minutes": "quick_commerce",
    "flipkart": "marketplace",
    "amazon_now": "quick_commerce",
    "amazon": "marketplace",
    "bigbasket_now": "quick_commerce",
    "bigbasket": "marketplace",
    "myntra": "marketplace",
}


class QueryPlanner:
    def __init__(self):
        self._settings = get_settings()

    def _build_product_string(
        self,
        product_name: str,
        brand: Optional[str],
        quantity: Optional[str],
    ) -> tuple[str, str, str]:
        """Build product, brand, quantity strings for templates."""
        product = product_name or ""
        brand_str = brand or ""
        quantity_str = quantity or ""

        if brand_str and brand_str.lower() not in product.lower():
            product = f"{brand_str} {product}"

        return product.strip(), brand_str.strip(), quantity_str.strip()

    def _generate_deterministic_queries(
        self,
        product_name: str,
        brand: Optional[str],
        quantity: Optional[str],
        platforms: List[Dict[str, Any]],
    ) -> List[str]:
        """Generate queries using deterministic templates."""
        product, brand_str, quantity_str = self._build_product_string(
            product_name, brand, quantity
        )

        all_queries: List[str] = []
        for platform in platforms:
            pid = platform.get("platform_id", "")
            templates = DETERMINISTIC_QUERY_TEMPLATES.get(pid, [])

            for template in templates:
                query = template.format(
                    product=product,
                    brand=brand_str,
                    quantity=quantity_str,
                ).strip()
                # Collapse multiple spaces
                query = re.sub(r"\s+", " ", query)
                if query and len(query) >= 3:
                    all_queries.append(query)

        # Deduplicate while preserving order
        seen = set()
        unique_queries = []
        for q in all_queries:
            if q not in seen:
                seen.add(q)
                unique_queries.append(q)

        return unique_queries[: self._settings.web_search_max_queries]

    async def _generate_nemotron_queries(
        self,
        product_name: str,
        brand: Optional[str],
        quantity: Optional[str],
        platforms: List[Dict[str, Any]],
        nemotron_provider: BaseAIProvider,
    ) -> Optional[List[str]]:
        """Generate queries using Nemotron."""
        if not nemotron_provider.is_configured:
            return None

        platform_names = [p.get("display_name", p.get("platform_id", "")) for p in platforms]

        user_prompt = (
            f"Product: {product_name}\n"
            f"Brand: {brand or 'unknown'}\n"
            f"Quantity: {quantity or 'unknown'}\n"
            f"Target platforms: {', '.join(platform_names)}\n"
        )

        try:
            raw_json = nemotron_provider.chat_completion(
                [
                    {"role": "system", "content": WEB_SEARCH_QUERY_PLANNING_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.0,
                max_tokens=500,
            )
            if not raw_json:
                return None

            # Extract JSON block
            match = re.search(r"\{.*\}", raw_json, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                queries = parsed.get("queries", [])
                if isinstance(queries, list):
                    # Validate and deduplicate
                    valid_queries = []
                    seen = set()
                    for q in queries:
                        if isinstance(q, str) and len(q) >= 3 and q not in seen:
                            seen.add(q)
                            valid_queries.append(q)
                    return valid_queries[: self._settings.web_search_max_queries]
        except Exception:
            pass
        return None

    async def generate_queries(
        self,
        product_name: str,
        brand: Optional[str],
        quantity: Optional[str],
        platforms: List[Dict[str, Any]],
        nemotron_provider: Optional[BaseAIProvider] = None,
    ) -> SearchQueryPlan:
        """
        Generate targeted search queries for each platform.
        Uses Nemotron when available, deterministic templates otherwise.
        """
        provider = nemotron_provider or NemotronProvider()

        # Try Nemotron first
        nemotron_queries = await self._generate_nemotron_queries(
            product_name, brand, quantity, platforms, provider
        )

        if nemotron_queries:
            return SearchQueryPlan(
                queries=nemotron_queries,
                method="nemotron",
                platform_targets=[p.get("platform_id", "") for p in platforms],
            )

        # Fallback to deterministic
        deterministic_queries = self._generate_deterministic_queries(
            product_name, brand, quantity, platforms
        )
        return SearchQueryPlan(
            queries=deterministic_queries,
            method="deterministic",
            platform_targets=[p.get("platform_id", "") for p in platforms],
        )