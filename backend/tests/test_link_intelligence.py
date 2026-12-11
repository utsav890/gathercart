import socket
from unittest.mock import patch

import httpx
import pytest

from app.services.link_intelligence.category_classifier import classify_product_category
from app.services.link_intelligence.metadata_extractor import extract_metadata_from_html, fetch_public_html
from app.services.link_intelligence.store_detector import detect_store
from app.services.link_intelligence.url_validator import UnsafeUrlError, validate_product_url

JSONLD_FIXTURE = """
<!doctype html>
<html>
<head>
  <title>Ignored Page Title</title>
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Product",
    "name": "Borosil Glass Electric Kettle 1.5L",
    "description": "<b>Fast boiling</b> glass kettle for kitchen &amp; dorm.",
    "brand": {"@type": "Brand", "name": "Borosil"},
    "category": "Home and Kitchen",
    "sku": "BR-KTL-15",
    "gtin13": "8901234567890",
    "size": "1.5L",
    "image": ["https://cdn.example-store.com/kettle.jpg"],
    "offers": {
      "@type": "Offer",
      "price": "1499.00",
      "priceCurrency": "INR",
      "availability": "https://schema.org/InStock"
    }
  }
  </script>
</head>
<body><p>EMI starts at ₹99/month. MRP ₹2999.</p></body>
</html>
"""

OG_FIXTURE = """
<!doctype html>
<html>
<head>
  <meta property="og:title" content="Sony WH-1000XM5 Wireless Headphones" />
  <meta property="og:description" content="Noise cancelling over-ear headphones" />
  <meta property="og:image" content="https://cdn.example-store.com/xm5.png" />
  <meta property="product:price:amount" content="24990" />
  <meta property="product:price:currency" content="INR" />
</head>
<body></body>
</html>
"""

BAD_PRICE_AND_IMAGE_FIXTURE = """
<!doctype html>
<html>
<head>
  <title>Minimal Product</title>
  <meta property="og:image" content="javascript:alert(1)" />
  <meta property="product:price:amount" content="₹199/mo EMI" />
  <meta property="product:price:currency" content="FAKECOIN" />
</head>
<body></body>
</html>
"""


def test_url_validator_security_and_canonicalization():
    # Valid URL strips tracking params
    v = validate_product_url("https://www.example-store.com/p/kettle/?utm_source=ig&id=42")
    assert v.canonical_url == "https://example-store.com/p/kettle?id=42"
    assert v.domain == "example-store.com"

    # Reject dangerous schemes, localhost, private IPs, and cloud metadata
    for bad in [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "data:text/html,hi",
        "http://localhost:8000/secret",
        "http://127.0.0.1/admin",
        "http://10.0.0.5/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
    ]:
        with pytest.raises(UnsafeUrlError):
            validate_product_url(bad)


def test_dns_rebinding_protection():
    with patch("socket.getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]):
        with pytest.raises(UnsafeUrlError):
            validate_product_url("https://rebind.attacker.example/item", resolve_dns=True)


def test_store_detector_capabilities():
    amz = detect_store("amazon.in")
    assert amz.store_name == "Amazon India"
    assert amz.extraction_support_status == "restricted_manual_fallback"

    fm = detect_store("flipkart.com", "/minutes/dairy-bread/p/123")
    assert fm.store_name == "Flipkart Minutes"

    bb = detect_store("bigbasket.com")
    assert bb.store_name == "BigBasket"

    other = detect_store("boutique-shop.example.com")
    assert other.store_name == "Other Store"
    assert other.extraction_support_status == "best_effort_public"


def test_itemprop_and_next_data_extraction():
    next_html = """
    <!doctype html>
    <html>
    <head>
      <link rel="image_src" href="https://cdn.example-store.com/dhoop.jpg" />
      <meta itemprop="price" content="₹125.00" />
      <meta itemprop="priceCurrency" content="INR" />
      <script id="__NEXT_DATA__" type="application/json">
      {"props":{"pageProps":{"product":{"productName":"Nirmal Wet Dhoop","brandName":"Nirmal","formattedPacksize":"30 Sticks"}}}}
      </script>
    </head>
    <body></body>
    </html>
    """
    meta = extract_metadata_from_html(next_html, "https://example-store.com/pn/dhoop")
    assert meta.title == "Nirmal Wet Dhoop"
    assert meta.brand == "Nirmal"
    assert meta.pack_size == "30 Sticks"
    assert meta.image_url == "https://cdn.example-store.com/dhoop.jpg"
    assert str(meta.price.amount) == "125.00"
    assert meta.price.currency == "INR"


def test_jsonld_og_and_fallback_extraction():
    meta = extract_metadata_from_html(JSONLD_FIXTURE, "https://example-store.com/p/kettle")
    assert meta.title == "Borosil Glass Electric Kettle 1.5L"
    assert meta.brand == "Borosil"
    assert meta.description == "Fast boiling glass kettle for kitchen & dorm."
    assert meta.sku == "BR-KTL-15"
    assert meta.gtin == "8901234567890"
    assert meta.pack_size == "1.5L"
    assert meta.image_url == "https://cdn.example-store.com/kettle.jpg"
    assert str(meta.price.amount) == "1499.00"
    assert meta.price.currency == "INR"
    assert meta.extraction_source == "jsonld"

    og_meta = extract_metadata_from_html(OG_FIXTURE, "https://example-store.com/p/xm5")
    assert og_meta.title == "Sony WH-1000XM5 Wireless Headphones"
    assert og_meta.image_url == "https://cdn.example-store.com/xm5.png"
    assert str(og_meta.price.amount) == "24990"
    assert og_meta.extraction_source == "opengraph"

    bad_meta = extract_metadata_from_html(BAD_PRICE_AND_IMAGE_FIXTURE, "https://example-store.com/p/min")
    assert bad_meta.title == "Minimal Product"
    assert bad_meta.image_url is None
    assert bad_meta.price.amount is None
    assert bad_meta.price.price_type == "unknown"


def test_category_classifier():
    c1 = classify_product_category(title="Sony WH-1000XM5 Wireless Headphones", brand="Sony")
    assert c1.category_slug == "electronics"
    c2 = classify_product_category(title="Matte Lipstick Set", raw_category="Beauty")
    assert c2.category_slug == "beauty-personal-care"
    c3 = classify_product_category(title="Unrecognized Mystery Item 9000")
    assert c3.category_slug == "other"


def test_slug_decimal_acronyms_brand_and_category_dedup(db_session):
    from app.services.link_intelligence.product_normalizer import (
        extract_brand_from_url,
        extract_pack_size,
        extract_title_from_url_slug,
    )
    from app.services.seed import ensure_default_categories
    from app.models.product import Category
    from sqlalchemy import select

    # Decimal unit + acronym preservation
    title = extract_title_from_url_slug(
        "https://www.amazon.in/pigeon-led-electric-kettle-1-5-ltr/dp/B09KTL1234"
    )
    assert title == "Pigeon LED Electric Kettle 1.5 Ltr"
    assert extract_pack_size(title) == "1.5 Ltr"
    assert extract_brand_from_url("https://www.amazon.in/pigeon-led-electric-kettle-1-5-ltr/dp/B09KTL1234", title) == "Pigeon"

    # Myntra structured path brand & category
    myntra_url = "https://www.myntra.com/jeans/levis/levis-mens-511-slim-fit-jeans/12345678/buy"
    assert extract_brand_from_url(myntra_url) == "Levis"
    assert classify_product_category(title="Mens 511 Slim Fit Jeans", url_path="/jeans/levis/").category_slug == "fashion"

    # Category deduplication: simulate DB with BOTH "Electronics" (slug: electronics)
    # and "Electronics & Gadgets" (slug: electronics-gadgets) with linked products
    from app.models.product import Product
    from app.models.user import User

    test_user = db_session.scalar(select(User))
    if not test_user:
        test_user = User(email="cat_seed@example.com", username="cat_seed", password_hash="x")
        db_session.add(test_user)
        db_session.flush()

    c_elec = db_session.scalar(select(Category).where(Category.slug == "electronics"))
    c_elec.name = "Electronics"
    db_session.flush()

    c_legacy = Category(name="Electronics & Gadgets", slug="electronics-gadgets", icon="cpu")
    db_session.add(c_legacy)
    db_session.flush()

    p_legacy = Product(title="Legacy Gadget", created_by=test_user.id, category_id=c_legacy.id)
    p_short = Product(title="Short Elec", created_by=test_user.id, category_id=c_elec.id)
    db_session.add_all([p_legacy, p_short])
    db_session.commit()

    # Must merge cleanly without UniqueViolation and remain idempotent on second call
    ensure_default_categories(db_session)
    ensure_default_categories(db_session)

    cats = db_session.scalars(select(Category)).all()
    slugs = [c.slug for c in cats]
    names = [c.name for c in cats]
    assert len(slugs) == len(set(slugs))
    assert len(names) == len(set(names))
    assert "electronics-gadgets" not in slugs
    assert "Electronics & Gadgets" in names
    assert "Electronics" not in names

    db_session.refresh(p_legacy)
    db_session.refresh(p_short)
    assert p_legacy.category_id == p_short.category_id


def test_redirect_to_private_ip_blocked_and_timeout_handled():
    class FakeResp:
        def __init__(self, status_code, headers):
            self.status_code = status_code
            self.headers = headers

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("httpx.Client.stream", return_value=FakeResp(302, {"location": "http://127.0.0.1/internal"})):
        with pytest.raises(UnsafeUrlError):
            fetch_public_html("https://example-store.com/redirect", resolve_dns=False)

    with patch("httpx.Client.stream", side_effect=httpx.ReadTimeout("timed out")):
        with pytest.raises(httpx.ReadTimeout):
            fetch_public_html("https://example-store.com/slow", resolve_dns=False)


def test_link_preview_duplicate_edit_and_refresh_api(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "intel@example.com",
            "username": "intel_user",
            "password": "StrongPass123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Zepto best-effort public preview infers title & category even if public HTML fetch is unavailable
    with patch(
        "app.services.link_intelligence.link_preview_service.fetch_public_html",
        side_effect=PermissionError("Target site returned HTTP 403 (restricted)."),
    ):
        zepto_preview = client.post(
            "/api/v1/link-preview",
            json={"url": "https://www.zepto.com/pn/nirmal-3-in-1-wet-dhoop-zipper/pvid/2cd45207"},
        )
    assert zepto_preview.status_code == 200
    assert zepto_preview.json()["store"]["store_name"] == "Zepto"
    assert zepto_preview.json()["detected"]["title"] == "Nirmal 3 In 1 Wet Dhoop Zipper"
    assert zepto_preview.json()["detected"]["category_slug"] == "home-kitchen"
    assert zepto_preview.json()["extraction"]["status"] == "restricted"

    # Link-only submission (no title passed) succeeds using URL slug & store fallback
    link_only = client.post(
        "/api/v1/products",
        headers=headers,
        json={"url": "https://www.zepto.com/pn/nirmal-3-in-1-wet-dhoop-zipper/pvid/2cd45207"},
    )
    assert link_only.status_code == 201, link_only.text
    assert link_only.json()["title"] == "Nirmal 3 In 1 Wet Dhoop Zipper"
    assert link_only.json()["primary_link"]["platform"] == "Zepto"

    amz_preview = client.post(
        "/api/v1/link-preview",
        json={"url": "https://www.amazon.in/dp/B09INTEL12"},
    )
    assert amz_preview.status_code == 200
    assert amz_preview.json()["store"]["store_name"] == "Amazon India"
    assert amz_preview.json()["extraction"]["status"] == "restricted"

    # 2. Public HTML fixture via mocked fetch_public_html
    with patch(
        "app.services.link_intelligence.link_preview_service.fetch_public_html",
        return_value=(JSONLD_FIXTURE, "https://example-store.com/p/kettle"),
    ):
        preview = client.post(
            "/api/v1/link-preview",
            json={"url": "https://example-store.com/p/kettle?utm_source=test"},
        )
        assert preview.status_code == 200
        pdata = preview.json()
        assert pdata["detected"]["title"] == "Borosil Glass Electric Kettle 1.5L"
        assert pdata["detected"]["category_slug"] == "home-kitchen"
        assert float(pdata["detected"]["price"]) == 1499.0

    # 3. Publish edited product
    pub = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "url": "https://example-store.com/p/kettle",
            "title": "Borosil Glass Electric Kettle 1.5L (Edited)",
            "brand": "Borosil",
            "gtin": "8901234567890",
            "variant": "1.5L",
            "category_slug": "home-kitchen",
            "extracted_price": 1499.00,
            "extracted_currency": "INR",
            "observed_price": 1499.00,
            "extraction_source": "jsonld",
            "extraction_status": "extracted",
        },
    )
    assert pub.status_code == 201, pub.text
    prod_id = pub.json()["id"]

    # 4. Duplicate check by GTIN and by URL
    dup_gtin = client.post("/api/v1/products/check-duplicate", json={"gtin": "8901234567890"})
    assert dup_gtin.status_code == 200
    assert dup_gtin.json()["exists"] is True
    assert dup_gtin.json()["match_type"] == "gtin"

    # 5. Owner can edit product via PATCH
    upd = client.patch(
        f"/api/v1/products/{prod_id}",
        headers=headers,
        json={"title": "Borosil Glass Electric Kettle 1.5L Updated", "pack_size": "1.5L"},
    )
    assert upd.status_code == 200
    assert upd.json()["metadata_version"] == 2

    # 6. Refresh metadata failure handled gracefully
    with patch("app.api.routes.products.fetch_public_html", side_effect=httpx.ConnectTimeout("timeout")):
        ref = client.post(f"/api/v1/products/{prod_id}/refresh-metadata", headers=headers)
        assert ref.status_code == 200
        assert ref.json()["last_refresh_status"] == "failed"
