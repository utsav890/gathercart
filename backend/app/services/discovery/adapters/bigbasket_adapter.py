from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class BigBasketAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="bigbasket",
            display_name="BigBasket",
            parent_platform="BigBasket",
            service_type="scheduled_grocery",
            search_url_template="https://www.bigbasket.com/ps/?q={q}",
            permits_public_metadata=True,
        )
