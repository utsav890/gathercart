from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class MyntraAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="myntra",
            display_name="Myntra",
            parent_platform="Myntra",
            service_type="fashion_ecommerce",
            search_url_template="https://www.myntra.com/{q}",
            permits_public_metadata=False,
        )
