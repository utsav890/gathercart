from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class BlinkitAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="blinkit",
            display_name="Blinkit",
            parent_platform="Blinkit",
            service_type="quick_commerce",
            search_url_template="https://blinkit.com/s/?q={q}",
            permits_public_metadata=False,
        )
