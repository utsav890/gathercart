from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class FlipkartAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="flipkart",
            display_name="Flipkart",
            parent_platform="Flipkart",
            service_type="ecommerce",
            search_url_template="https://www.flipkart.com/search?q={q}",
            permits_public_metadata=False,
        )
