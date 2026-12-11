from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class InstamartAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="swiggy_instamart",
            display_name="Swiggy Instamart",
            parent_platform="Swiggy",
            service_type="quick_commerce",
            search_url_template="https://www.swiggy.com/instamart/search?custom_back=true&query={q}",
            permits_public_metadata=False,
        )
