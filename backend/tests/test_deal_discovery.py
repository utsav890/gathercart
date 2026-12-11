from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models.deals import PriceObservation
from app.models.user import User
from app.services.deal_engine.deal_engine import expire_stale_deals
from app.services.product_matching.product_matcher import match_products
from app.services.url_resolver.product_resolver import resolve_product_url


def _reg(client, email: str, username: str):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": username, "password": "StrongPass123!"},
    )
    assert res.status_code == 201
    return res.json()["access_token"], res.json()["user"]


def test_url_resolver_and_platform_ids():
    amz = resolve_product_url("https://www.amazon.in/dp/B09KETTLE1?utm_source=share")
    assert amz.store.store_name == "Amazon India"
    assert amz.platform_product_id == "B09KETTLE1"

    fk = resolve_product_url("https://www.flipkart.com/study-lamp/p/itm9988abc")
    assert fk.store.store_name == "Flipkart"
    assert fk.platform_product_id == "itm9988abc"

    zp = resolve_product_url("https://www.zepto.com/pn/amul-milk/pvid/123e4567-e89b")
    assert zp.store.store_name == "Zepto"
    assert zp.platform_product_id == "123e4567-e89b"


def test_product_matching_and_hard_rejections():
    # 1 kg == 1000 g -> strong_match
    m1 = match_products(
        {"title": "Amul Taaza Toned Milk 1L", "brand": "Amul", "pack_size": "1L"},
        {"title": "Amul Taaza Toned Milk 1000 ml", "brand": "Amul", "pack_size": "1000 ml"},
    )
    assert m1["match_status"] == "strong_match"
    assert m1["match_score"] >= 85

    # Quantity mismatch -> hard rejection
    m2 = match_products(
        {"title": "Amul Taaza Milk 500 ml", "brand": "Amul", "pack_size": "500 ml"},
        {"title": "Amul Taaza Milk 1L", "brand": "Amul", "pack_size": "1L"},
    )
    assert m2["match_status"] == "mismatch"
    assert "quantity" in m2["mismatched_attributes"]

    # Flavour mismatch -> hard rejection
    m3 = match_products(
        {"title": "Protein Shake Chocolate 500ml", "brand": "Epigamia"},
        {"title": "Protein Shake Vanilla 500ml", "brand": "Epigamia"},
    )
    assert m3["match_status"] == "mismatch"
    assert "flavour" in m3["mismatched_attributes"]

    # Brand mismatch with same name/qty -> alternative_product
    m4 = match_products(
        {"title": "Toned Milk 1L", "brand": "Amul", "pack_size": "1L"},
        {"title": "Toned Milk 1L", "brand": "Mother Dairy", "pack_size": "1L"},
    )
    assert m4["match_status"] == "alternative_product"


def test_cheapest_only_feed_confirmations_expiration_and_sharing(client, db_session):
    t_user1, u1 = _reg(client, "deal1@example.com", "deal_u1")
    t_user2, _ = _reg(client, "deal2@example.com", "deal_u2")
    t_user3, _ = _reg(client, "deal3@example.com", "deal_u3")

    # 1. User 1 submits Blinkit price -> pending, NOT in cheapest-only /deals feed yet
    sub1 = client.post(
        "/api/v1/deals/submit",
        headers={"Authorization": f"Bearer {t_user1}"},
        json={
            "url": "https://blinkit.com/prn/amul-butter/prid/101",
            "title": "Amul Pasteurised Butter 500g",
            "brand": "Amul",
            "pack_size": "500g",
            "platform": "Blinkit",
            "price": 265,
            "delivery_fee": 15,
            "evidence_url": "https://cdn.example.com/ev-blinkit.png",
        },
    )
    assert sub1.status_code == 201, sub1.text
    prod_id = sub1.json()["product_id"]
    obs1_id = sub1.json()["observation_id"]
    assert sub1.json()["verification_status"] == "pending"
    assert sub1.json()["deal_qualified"] is False

    # Pending queue shows it, main /deals feed does NOT
    assert any(p["id"] == obs1_id for p in client.get("/api/v1/deals/pending").json())
    assert all(d["product_id"] != prod_id for d in client.get("/api/v1/deals").json())

    # 2. Duplicate evidence cannot count as independent confirmation
    dup_ev = client.post(
        f"/api/v1/deals/observations/{obs1_id}/confirm",
        headers={"Authorization": f"Bearer {t_user2}"},
        json={"evidence_url": "https://cdn.example.com/ev-blinkit.png"},
    )
    assert dup_ev.status_code == 400

    # User 2 and User 3 confirm independently -> community_confirmed
    c1 = client.post(
        f"/api/v1/deals/observations/{obs1_id}/confirm",
        headers={"Authorization": f"Bearer {t_user2}"},
        json={"evidence_url": "https://cdn.example.com/ev-user2.png"},
    )
    assert c1.status_code == 200
    c2 = client.post(
        f"/api/v1/deals/observations/{obs1_id}/confirm",
        headers={"Authorization": f"Bearer {t_user3}"},
        json={"evidence_url": "https://cdn.example.com/ev-user3.png"},
    )
    assert c2.status_code == 200
    assert c2.json()["verification_status"] == "community_confirmed"

    # Still only 1 listing -> NOT qualified for cheapest-only feed yet
    assert all(d["product_id"] != prod_id for d in client.get("/api/v1/deals").json())

    # 3. Submit a second verified listing on Zepto at lower effective price (250 + 0 delivery = 250 < 280)
    # Promote u1 to moderator for second listing verification
    u1_row = db_session.get(User, u1["id"])
    u1_row.role = "moderator"
    db_session.commit()
    t_mod = client.post(
        "/api/v1/auth/login", json={"identifier": "deal_u1", "password": "StrongPass123!"}
    ).json()["access_token"]

    sub2 = client.post(
        "/api/v1/deals/submit",
        headers={"Authorization": f"Bearer {t_mod}"},
        json={
            "product_id": prod_id,
            "url": "https://www.zepto.com/pn/amul-butter/pvid/202",
            "platform": "Zepto",
            "price": 250,
            "delivery_fee": 0,
        },
    )
    assert sub2.status_code == 201
    assert sub2.json()["deal_qualified"] is True
    obs2_id = sub2.json()["observation_id"]

    # Main /deals feed NOW shows Zepto as cheapest (effective 250 vs Blinkit effective 280, saving 30)
    deals = client.get("/api/v1/deals").json()
    matched = [d for d in deals if d["product_id"] == prod_id]
    assert len(matched) == 1
    assert matched[0]["platform"] == "Zepto"
    assert float(matched[0]["effective_price"]) == 250.0
    assert float(matched[0]["competitor_price"]) == 280.0
    assert float(matched[0]["savings_amount"]) == 30.0

    # 4. Cross-platform comparison & share link
    comp = client.get(f"/api/v1/products/{prod_id}/compare").json()
    assert len(comp["verified_listings"]) == 2
    assert len(comp["external_search_links"]) >= 4

    share = client.post(f"/api/v1/products/{prod_id}/share-link").json()
    shared = client.get(f"/api/v1/share/{share['share_slug']}").json()
    assert shared["product"]["id"] == prod_id

    # 5. Stale deal expiration removes deal from active /deals feed
    obs2_row = db_session.get(PriceObservation, obs2_id)
    obs2_row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()
    expire_stale_deals(db_session)

    assert all(d["product_id"] != prod_id for d in client.get("/api/v1/deals").json())
