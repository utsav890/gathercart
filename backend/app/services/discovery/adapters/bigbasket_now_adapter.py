from app.services.discovery.adapters.base_adapter import BasePlatformAdapter


class BigBasketNowAdapter(BasePlatformAdapter):
    def __init__(self):
        super().__init__(
            platform_id="bigbasket_now",
            display_name="BigBasket Now",
            parent_platform="BigBasket",
            service_type="quick_commerce",
            search_url_template="https://www.bigbasket.com/ps/?q={q}&nc=bbnow",
            permits_public_metadata=True,
        )
