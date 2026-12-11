from app.models.user import User
from app.services.discovery.adapters import PLATFORM_ADAPTERS, get_adapter_for_platform
from app.services.url_resolver.platform_detector import detect_platform


def test_platform_and_quick_commerce_distinctions():
    # Flipkart Minutes vs Standard Flipkart
    fm = detect_platform("https://www.flipkart.com/minutes/amul-milk/p/itm111")
    fk = detect_platform("https://www.flipkart.com/amul-milk/p/itm111")
    assert fm.platform_id == "flipkart_minutes"
    assert fm.parent_platform == "Flipkart"
    assert fm.service_type == "quick_commerce"
    assert fk.platform_id == "flipkart"
    assert fk.service_type == "ecommerce"

    # Amazon Now vs Standard Amazon India
    an = detect_platform("https://www.amazon.in/now/fresh-tomatoes/dp/B09NOW1234")
    amz = detect_platform("https://www.amazon.in/dp/B09NOW1234")
    assert an.platform_id == "amazon_now"
    assert an.parent_platform == "Amazon"
    assert an.service_type == "quick_commerce"
    assert amz.platform_id == "amazon_india"
    assert amz.service_type == "ecommerce"

    # BigBasket Now vs Standard BigBasket
    bbn = detect_platform("https://www.bigbasket.com/bbnow/pd/40012345/amul-butter/")
    bb = detect_platform("https://www.bigbasket.com/pd/40012345/amul-butter/")
    assert bbn.platform_id == "bigbasket_now"
    assert bbn.parent_platform == "BigBasket"
    assert bbn.service_type == "quick_commerce"
    assert bb.platform_id == "bigbasket"
    assert bb.service_type == "scheduled_grocery"


def test_all_10_platform_adapters():
    expected_ids = {
        "blinkit",
        "zepto",
        "swiggy_instamart",
        "flipkart_minutes",
        "flipkart",
        "amazon_now",
        "amazon_india",
        "bigbasket_now",
        "bigbasket",
        "myntra",
    }
    assert set(PLATFORM_ADAPTERS.keys()) == expected_ids

    bb_adapter = get_adapter_for_platform("bigbasket_now")
    assert bb_adapter is not None
    assert bb_adapter.extract_product_id("https://www.bigbasket.com/bbnow/pd/40012345/milk/") == "40012345"
    assert "bigbasket.com" in bb_adapter.build_search_url("Amul Milk")

    fm_adapter = get_adapter_for_platform("flipkart_minutes")
    assert fm_adapter is not None
    assert "HYPERLOCAL" in fm_adapter.build_search_url("Amul Milk")


def test_cross_platform_comparison_location_and_duplicate_prevention(client, db_session):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "plat@example.com", "username": "plat_mod", "password": "StrongPass123!"},
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]
    u = db_session.get(User, user_id)
    u.role = "moderator"
    db_session.commit()

    token = client.post(
        "/api/v1/auth/login", json={"identifier": "plat_mod", "password": "StrongPass123!"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Submit on Flipkart Minutes (560001)
    r1 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "url": "https://www.flipkart.com/minutes/amul-ghee-1l/p/itm777",
            "title": "Amul Pure Ghee 1L",
            "brand": "Amul",
            "pack_size": "1L",
            "price": 620,
            "location": "560001",
        },
    )
    assert r1.status_code == 201, r1.text
    prod_id = r1.json()["product_id"]

    # Submit same product on Amazon Now (without passing product_id -> duplicate prevention attaches to same product!)
    r2 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "url": "https://www.amazon.in/now/amul-ghee-1l/dp/B09GHEE123",
            "title": "Amul Pure Ghee 1L",
            "brand": "Amul",
            "pack_size": "1L",
            "price": 599,
            "location": "560001",
        },
    )
    assert r2.status_code == 201, r2.text
    assert r2.json()["product_id"] == prod_id
    assert r2.json()["deal_qualified"] is True

    # Compare with location filter
    comp = client.get(f"/api/v1/products/{prod_id}/compare", params={"location": "560001"}).json()
    assert len(comp["verified_listings"]) == 2
    assert comp["verified_listings"][0]["platform"] == "Amazon Now"
    assert comp["verified_listings"][0]["service_type"] == "quick_commerce"
    assert comp["verified_listings"][0]["location_matched"] is True
