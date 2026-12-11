from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class ZeptoAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="zepto",
            display_name="Zepto",
            parent_platform="Zepto",
            service_type="quick_commerce",
            search_url_template="https://www.zepto.com/search?query={q}",
            permits_public_metadata=True,
        )
