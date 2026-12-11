from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class AmazonNowAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="amazon_now",
            display_name="Amazon Now",
            parent_platform="Amazon",
            service_type="quick_commerce",
            search_url_template="https://www.amazon.in/s?k={q}&i=nowstore",
            permits_public_metadata=False,
        )
