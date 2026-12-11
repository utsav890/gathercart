from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class AmazonAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="amazon_india",
            display_name="Amazon India",
            parent_platform="Amazon",
            service_type="ecommerce",
            search_url_template="https://www.amazon.in/s?k={q}",
            permits_public_metadata=False,
        )
