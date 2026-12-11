from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.models.deals import PriceObservation, ProductListing
from app.models.product import Product
from app.models.user import User


def _setup_moderator_and_deals(client, db_session, suffix: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"search_mod_{suffix}@example.com",
            "username": f"search_mod_{suffix}",
            "password": "StrongPass123!",
        },
    )
    assert reg.status_code == 201
    u = db_session.get(User, reg.json()["user"]["id"])
    u.role = "moderator"
    db_session.commit()

    token = client.post(
        "/api/v1/auth/login",
        json={"identifier": f"search_mod_{suffix}", "password": "StrongPass123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Exact product with 2 verified listings (Blinkit ₹58, Zepto ₹52)
    s1 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "url": f"https://blinkit.com/prn/amul-taaza-milk-1l/prid/901{suffix}",
            "title": "Amul Taaza Toned Milk 1L",
            "brand": "Amul",
            "pack_size": "1L",
            "price": 58,
            "auto_verify_if_admin": True,
        },
    )
    assert s1.status_code == 201
    pid = s1.json()["product_id"]

    s2 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "product_id": pid,
            "url": f"https://www.zepto.com/pn/amul-taaza-milk-1l/pvid/902{suffix}",
            "platform": "Zepto",
            "price": 52,
            "auto_verify_if_admin": True,
        },
    )
    assert s2.status_code == 201

    # Add an alternative brand product
    alt = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "url": f"https://www.bigbasket.com/pd/903{suffix}/mother-dairy-milk-1l/",
            "title": "Mother Dairy Toned Milk 1L",
            "brand": "Mother Dairy",
            "pack_size": "1L",
            "price": 50,
            "auto_verify_if_admin": True,
        },
    )
    assert alt.status_code == 201
    return pid


def test_ai_search_nl_lowest_price_alternatives_and_followup(client, db_session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()

    _setup_moderator_and_deals(client, db_session, "1")

    with patch(
        "app.services.discovery.adapters.base_adapter.fetch_public_html",
        side_effect=PermissionError("Platform restricts automated search"),
    ):
        res = client.post(
            "/api/v1/search/ai",
            json={"query": "Find the cheapest Amul Taaza milk 1L"},
        )
    assert res.status_code == 200
    body = res.json()
    print(f"Response status: {body.get('status')}")
    print(f"Response keys: {list(body.keys())}")
    print(f"Verified listings: {len(body.get('verified_listings', []))}")
    print(f"Pending listings: {len(body.get('pending_listings', []))}")
    print(f"Discovery products: {len(body.get('discovery_products', []))}")
    print(f"Alternatives: {len(body.get('alternatives', []))}")
    print(f"Lowest verified: {body.get('lowest_verified_price')}")
    search_id = body["search_id"]

    assert body["status"] == "completed"
    assert len(body["stages"]) == 8  # Now includes web_discovery stage
    # Debug: print all stages
    for s in body["stages"]:
        print(f"Stage: {s['key']} = {s['status']} - {s.get('detail', '')}")
    # Web discovery returns "no_results" when mocked with empty results
    assert all(s["status"] in ("completed", "no_results", "partially_completed") for s in body["stages"])
    # Verify web_discovery stage exists
    web_discovery_stage = next((s for s in body["stages"] if s["key"] == "web_discovery"), None)
    assert web_discovery_stage is not None
    assert web_discovery_stage["status"] in ("completed", "no_results")
    assert body["checked_platforms_count"] == 2
    assert len(body["verified_listings"]) == 2
    assert body["verified_listings"][0]["platform"] == "Zepto"
    assert body["verified_listings"][0]["effective_price"] == 52.0
    assert body["verified_listings"][1]["platform"] == "Blinkit"
    assert body["verified_listings"][1]["effective_price"] == 58.0

    lowest = body["lowest_verified_price"]
    assert lowest is not None
    assert lowest["platform"] == "Zepto"
    assert lowest["savings_amount"] == 6.0
    assert lowest["label"] == "Lowest verified price among 2 checked platforms."

    assert len(body["alternatives"]) >= 1
    assert any("Mother Dairy" in a["product_name"] for a in body["alternatives"])

    assert any(
        p["status"] in {"not_supported", "not_accessible", "not_checked"}
        and p["search_url"].startswith("https://")
        for p in body["unchecked_platforms"]
    )

    st = client.get(f"/api/v1/search/{search_id}/status")
    assert st.status_code == 200
    assert st.json()["status"] == "completed"

    saved = client.get(f"/api/v1/search/{search_id}/results")
    assert saved.status_code == 200
    assert saved.json()["search_id"] == search_id

    fu = client.post(
        f"/api/v1/search/{search_id}/follow-up",
        json={"message": "Show only Blinkit"},
    )
    assert fu.status_code == 200
    fu_body = fu.json()
    assert fu_body["applied_filters"]["platforms"] == ["Blinkit"]
    assert len(fu_body["results"]["verified_listings"]) == 1
    assert fu_body["results"]["lowest_verified_price"] is None


def test_ai_search_url_and_nemotron_failure_fallback(client, db_session, monkeypatch):
    from app.core.config import get_settings

    _setup_moderator_and_deals(client, db_session, "2")

    url_res = client.post(
        "/api/v1/search/url",
        json={"url": "https://www.zepto.com/pn/amul-taaza-milk-1l/pvid/9022"},
    )
    assert url_res.status_code == 200
    assert url_res.json()["query_type"] == "url"
    assert url_res.json()["lowest_verified_price"]["platform"] == "Zepto"

    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test-key")
    get_settings.cache_clear()
    with patch(
        "app.services.ai.nemotron_provider.NemotronProvider.chat_completion",
        side_effect=RuntimeError("API down"),
    ):
        fb = client.post("/api/v1/search/ai", json={"query": "Amul Taaza milk"})
        assert fb.status_code == 200
        assert fb.json()["status"] == "completed"
        assert fb.json()["lowest_verified_price"]["platform"] == "Zepto"
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()


def test_ai_search_stale_listing_excluded_from_lowest(client, db_session, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()
    
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "stale_owner@example.com", "username": "stale_owner", "password": "StrongPass123!"},
    )
    owner_id = reg.json()["user"]["id"]
    prod = Product(
        title="Stale Test Coffee 200g",
        brand="Bru",
        pack_size="200g",
        created_by=owner_id,
    )
    db_session.add(prod)
    db_session.flush()

    lst = ProductListing(
        product_id=prod.id,
        platform="Amazon India",
        platform_id="amazon_india",
        original_url="https://www.amazon.in/dp/STALE1",
        canonical_url="https://www.amazon.in/dp/STALE1",
        availability="in_stock",
    )
    db_session.add(lst)
    db_session.flush()

    obs = PriceObservation(
        product_id=prod.id,
        listing_id=lst.id,
        platform="Amazon India",
        price=350,
        effective_price=350,
        currency="INR",
        source="community",
        verification_method="manual",
        verification_status="verified",
        observed_at=datetime.now(timezone.utc) - timedelta(days=5),
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db_session.add(obs)
    db_session.commit()

    res = client.post("/api/v1/search/ai", json={"query": "Stale Test Coffee 200g"})
    assert res.status_code == 200
    body = res.json()
    assert body["lowest_verified_price"] is None
    assert len(body["verified_listings"]) == 0
    assert len(body["pending_listings"]) == 1


def test_share_product_link_preview_nemotron_enrichment(client, monkeypatch):
    from unittest.mock import MagicMock
    from app.core.config import get_settings

    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-test-key")
    get_settings.cache_clear()

    content = (
        '{"title": "Nirmal 3-in-1 Wet Dhoop Zipper", '
        '"brand": "Nirmal", '
        '"category": "Home & Kitchen", '
        '"description": "3-in-1 wet dhoop sticks in a resealable zipper pack.", '
        '"variant": "3-in-1", '
        '"pack_size": "1 Pack", '
        '"tags": "dhoop, pooja, fragrance"}'
    )

    with patch("app.services.ai.nemotron_provider.NemotronProvider.chat_completion", return_value=content):
        res = client.post(
            "/api/v1/link-preview",
            json={"url": "https://www.zepto.com/pn/nirmal-3-in-1-wet-dhoop-zipper/pvid/2cd45207"},
        )
        assert res.status_code == 200
        det = res.json()["detected"]
        assert det["ai_enriched"] is True
        assert det["brand"] == "Nirmal"
        assert det["variant"] == "3-in-1"
        assert det["pack_size"] == "1 Pack"
        assert det["tags"] == "dhoop, pooja, fragrance"
        assert det["description"] == "3-in-1 wet dhoop sticks in a resealable zipper pack."
        assert det["price"] is None

    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()


def test_deduplicated_search_query_and_ai_localization():
    from app.services.ai.nemotron_agent import SYSTEM_SYNTHESIS_PROMPT, sanitize_ai_reply
    from app.services.discovery.search_query_builder import build_deduplicated_search_query

    assert (
        build_deduplicated_search_query(
            "Coolberg",
            "Coolberg Cranberry Non Alcoholic Beer 330 ml",
            "330 ml",
        )
        == "Coolberg Cranberry Non Alcoholic Beer 330 ml"
    )
    assert (
        build_deduplicated_search_query("Amul", "Taaza   Toned Milk", "1 L")
        == "Amul Taaza Toned Milk 1000ml"
    )

    assert "Amazon India" in SYSTEM_SYNTHESIS_PROMPT
    assert "₹" in SYSTEM_SYNTHESIS_PROMPT
    assert (
        sanitize_ai_reply('Best 27\\" 144Hz monitors on Flipkart')
        == 'Best 27" 144Hz monitors on Flipkart'
    )


def test_ai_search_empty_broad_and_location_validation(client, db_session, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()
    
    _setup_moderator_and_deals(client, db_session, "3")

    with patch(
        "app.services.discovery.adapters.base_adapter.fetch_public_html",
        side_effect=PermissionError("Platform restricts automated search"),
    ):
        # 1. Empty query result -> honest no_results (NOT completed!)
        empty_res = client.post(
            "/api/v1/search/ai",
            json={"query": "Nonexistent Quantum Blender 9000", "location": "560001"},
        )
        assert empty_res.status_code == 200
        eb = empty_res.json()
        assert eb["status"] == "no_results"
        assert eb["empty_reason"] is not None
        assert len(eb["platform_statuses"]) == 10
        assert any(p["status"] == "not_accessible" for p in eb["platform_statuses"])
        assert any(p["status"] == "not_supported" for p in eb["platform_statuses"])
        assert any(s["status"] == "no_results" for s in eb["stages"])

        # 2. Invalid PIN -> quick-commerce marked location_unsupported
        bad_loc = client.post(
            "/api/v1/search/ai",
            json={"query": "Nonexistent Quantum Blender 9000", "location": "12"},
        )
        assert bad_loc.status_code == 200
        bl = bad_loc.json()
        assert bl["location_validation"]["valid"] is False
        assert any(p["status"] == "location_unsupported" for p in bl["platform_statuses"])

        # 3. Broad query ("Milk") -> discovery mode across brands without forced exact comparison
        broad = client.post("/api/v1/search/ai", json={"query": "Milk"})
        assert broad.status_code == 200
        bb = broad.json()
        assert bb["search_mode"] == "broad"
        assert bb["status"] == "completed"
        assert len(bb["discovery_products"]) >= 2
        assert bb["lowest_verified_price"] is None

        # 4. Follow-up: Compare a different quantity
        fu_qty = client.post(
            f"/api/v1/search/{bb['search_id']}/follow-up",
            json={"message": "Compare a different quantity"},
        )
        assert fu_qty.status_code == 200
        assert fu_qty.json()["applied_filters"].get("quantity_variants") is True



