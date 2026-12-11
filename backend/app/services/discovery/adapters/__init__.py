from typing import Dict, Optional

from app.services.discovery.adapters.amazon_adapter import AmazonAdapter
from app.services.discovery.adapters.amazon_now_adapter import AmazonNowAdapter
from app.services.discovery.adapters.base_adapter import BasePlatformAdapter
from app.services.discovery.adapters.bigbasket_adapter import BigBasketAdapter
from app.services.discovery.adapters.bigbasket_now_adapter import BigBasketNowAdapter
from app.services.discovery.adapters.blinkit_adapter import BlinkitAdapter
from app.services.discovery.adapters.flipkart_adapter import FlipkartAdapter
from app.services.discovery.adapters.flipkart_minutes_adapter import FlipkartMinutesAdapter
from app.services.discovery.adapters.instamart_adapter import InstamartAdapter
from app.services.discovery.adapters.myntra_adapter import MyntraAdapter
from app.services.discovery.adapters.zepto_adapter import ZeptoAdapter

PLATFORM_ADAPTERS: Dict[str, BasePlatformAdapter] = {
    a.platform_id: a
    for a in (
        BlinkitAdapter(),
        ZeptoAdapter(),
        InstamartAdapter(),
        FlipkartMinutesAdapter(),
        FlipkartAdapter(),
        AmazonNowAdapter(),
        AmazonAdapter(),
        BigBasketNowAdapter(),
        BigBasketAdapter(),
        MyntraAdapter(),
    )
}


def get_adapter_for_platform(platform_id: str) -> Optional[BasePlatformAdapter]:
    return PLATFORM_ADAPTERS.get(platform_id)
