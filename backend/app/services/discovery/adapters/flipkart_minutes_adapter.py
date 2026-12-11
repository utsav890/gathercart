from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class FlipkartMinutesAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="flipkart_minutes",
            display_name="Flipkart Minutes",
            parent_platform="Flipkart",
            service_type="quick_commerce",
            search_url_template="https://www.flipkart.com/search?q={q}&marketplace=HYPERLOCAL",
            permits_public_metadata=False,
        )
