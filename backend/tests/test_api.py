from app.models.user import User


def _register_and_login(client, email: str, username: str, password: str = "StrongPass123!"):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": username, "password": password, "display_name": username.title()},
    )
    assert res.status_code == 201, res.text
    data = res.json()
    return data["access_token"], data["refresh_token"], data["user"]


def _auth_header(token: str):
    return {"Authorization": f"Bearer {token}"}


def test_auth_lifecycle_and_password_reset(client):
    access, refresh, user = _register_and_login(client, "alice@example.com", "alice_shop")
    assert user["username"] == "alice_shop"

    # Duplicate email registration (case-insensitive) must be rejected with clear error
    dup_email = client.post(
        "/api/v1/auth/register",
        json={"email": "ALICE@example.com", "username": "alice_other", "password": "StrongPass123!"},
    )
    assert dup_email.status_code == 409
    assert "already registered" in dup_email.json()["detail"].lower()

    # Me endpoint
    me = client.get("/api/v1/auth/me", headers=_auth_header(access))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Refresh token
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]

    # Password reset flow
    reset_req = client.post("/api/v1/auth/password-reset/request", json={"email": "alice@example.com"})
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["dev_reset_token"]
    reset_confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": reset_token, "new_password": "NewStrongPass456!"},
    )
    assert reset_confirm.status_code == 200

    # Login with new password
    login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "alice_shop", "password": "NewStrongPass456!"},
    )
    assert login.status_code == 200

    # Logout revokes current access token
    out = client.post("/api/v1/auth/logout", headers=_auth_header(new_access))
    assert out.status_code == 200
    revoked_check = client.get("/api/v1/auth/me", headers=_auth_header(new_access))
    assert revoked_check.status_code == 401


def test_url_safety_and_duplicate_detection(client):
    token, _, _ = _register_and_login(client, "bob@example.com", "bob_finds")

    # Dangerous schemes rejected
    for bad_url in [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "data:text/html,<script>alert(1)</script>",
        "http://localhost:8000/admin",
    ]:
        bad = client.post(
            "/api/v1/products",
            headers=_auth_header(token),
            json={"url": bad_url, "title": "Bad Product"},
        )
        assert bad.status_code == 422

    # Valid submission
    prod_res = client.post(
        "/api/v1/products",
        headers=_auth_header(token),
        json={
            "url": "https://www.amazon.in/dp/B09TEST123?utm_source=share&ref=abc",
            "title": "Stainless Steel Electric Kettle",
            "brand": "Pigeon",
            "category_slug": "home-kitchen",
            "observed_price": 799.00,
            "currency": "INR",
            "description": "Fast boil, great for hostel rooms.",
            "tags": "kettle,hostel,budget",
        },
    )
    assert prod_res.status_code == 201, prod_res.text
    prod = prod_res.json()
    assert prod["primary_link"]["platform"] == "Amazon"
    assert prod["price_disclaimer"] == "Community reported — not independently verified."

    # Duplicate URL (even with different tracking params) is detected
    dup_check = client.get(
        "/api/v1/products/check-url",
        params={"url": "https://amazon.in/dp/B09TEST123/?utm_medium=social"},
    )
    assert dup_check.status_code == 200
    assert dup_check.json()["exists"] is True

    dup_submit = client.post(
        "/api/v1/products",
        headers=_auth_header(token),
        json={"url": "https://amazon.in/dp/B09TEST123/", "title": "Duplicate Kettle"},
    )
    assert dup_submit.status_code == 409

    # Safe outbound check
    outbound = client.get(f"/api/v1/products/{prod['id']}/outbound")
    assert outbound.status_code == 200
    assert outbound.json()["domain"] == "amazon.in"


def test_social_feed_collections_cart_and_collaborative_lists(client, db_session):
    t1, _, u1 = _register_and_login(client, "carol@example.com", "carol_c")
    t2, _, u2 = _register_and_login(client, "dave@example.com", "dave_d")

    # Carol submits a Flipkart product and a Zepto product
    p1 = client.post(
        "/api/v1/products",
        headers=_auth_header(t1),
        json={
            "url": "https://www.flipkart.com/study-lamp/p/itm123",
            "title": "Rechargeable Desk Lamp",
            "category_slug": "dorm-hostel",
            "observed_price": 450,
            "caption": "Must-have for late night study!",
        },
    ).json()

    p2 = client.post(
        "/api/v1/products",
        headers=_auth_header(t1),
        json={
            "url": "https://www.zeptonow.com/pn/oat-milk/pvid/999",
            "title": "Barista Oat Milk 1L",
            "category_slug": "groceries-essentials",
            "caption": "No price entered yet — check local Zepto.",
        },
    ).json()

    # Dave discovers feed, likes, comments, follows Carol
    feed = client.get("/api/v1/feed", headers=_auth_header(t2))
    assert feed.status_code == 200
    posts = feed.json()
    assert len(posts) >= 2
    post_id = posts[0]["id"]

    like_res = client.post(f"/api/v1/posts/{post_id}/like", headers=_auth_header(t2))
    assert like_res.status_code == 200 and like_res.json()["liked"] is True

    comm_res = client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=_auth_header(t2),
        json={"content": "Ordered this yesterday, super bright!"},
    )
    assert comm_res.status_code == 201

    follow_res = client.post(f"/api/v1/users/{u1['id']}/follow", headers=_auth_header(t2))
    assert follow_res.status_code == 200 and follow_res.json()["following"] is True

    # Carol checks notifications
    notifs = client.get("/api/v1/notifications", headers=_auth_header(t1))
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 3

    # Carol creates a private collection; Dave cannot view it
    priv_col = client.post(
        "/api/v1/collections",
        headers=_auth_header(t1),
        json={"title": "Carol Secret Gifts", "is_public": False},
    ).json()
    forbidden = client.get(f"/api/v1/collections/{priv_col['id']}", headers=_auth_header(t2))
    assert forbidden.status_code == 403

    # Dave uses Organizer Cart (grouped by platform; unpriced item does not fake 0 subtotal)
    client.post("/api/v1/cart/items", headers=_auth_header(t2), json={"product_id": p1["id"], "quantity": 2})
    cart = client.post("/api/v1/cart/items", headers=_auth_header(t2), json={"product_id": p2["id"], "quantity": 1}).json()
    assert cart["total_items"] == 3
    platforms = {g["platform"]: g for g in cart["groups"]}
    assert "Flipkart" in platforms
    assert float(platforms["Flipkart"]["estimated_subtotal"]) == 900.0
    assert "Zepto" in platforms
    assert platforms["Zepto"]["estimated_subtotal"] is None

    # Carol creates a shared shopping list and invites Dave
    slist = client.post(
        "/api/v1/lists",
        headers=_auth_header(t1),
        json={"title": "Hostel Essentials", "description": "Shared room setup"},
    ).json()
    inv = client.post(
        f"/api/v1/lists/{slist['id']}/invite",
        headers=_auth_header(t1),
        json={"identifier": "dave_d", "role": "editor"},
    )
    assert inv.status_code == 201

    # Dave adds item, Carol and Dave test optimistic concurrency
    item = client.post(
        f"/api/v1/lists/{slist['id']}/items",
        headers=_auth_header(t2),
        json={"product_id": p1["id"], "quantity": 1},
    ).json()
    assert item["version"] == 1

    # Carol updates quantity with version=1 -> succeeds and bumps version to 2
    upd1 = client.patch(
        f"/api/v1/lists/{slist['id']}/items/{item['id']}",
        headers=_auth_header(t1),
        json={"quantity": 2, "expected_version": 1},
    )
    assert upd1.status_code == 200
    assert upd1.json()["version"] == 2

    # Dave tries stale version=1 -> 409 Conflict!
    stale = client.patch(
        f"/api/v1/lists/{slist['id']}/items/{item['id']}",
        headers=_auth_header(t2),
        json={"is_completed": True, "expected_version": 1},
    )
    assert stale.status_code == 409

    # Dave retries with version=2 -> succeeds!
    upd2 = client.patch(
        f"/api/v1/lists/{slist['id']}/items/{item['id']}",
        headers=_auth_header(t2),
        json={"is_completed": True, "expected_version": 2},
    )
    assert upd2.status_code == 200
    assert upd2.json()["is_completed"] is True


def test_moderation_and_rbac(client, db_session):
    user_token, _, u = _register_and_login(client, "eve@example.com", "eve_user")
    mod_token, _, m = _register_and_login(client, "mod@example.com", "mod_admin")

    # Promote mod_admin in DB
    mod_user = db_session.get(User, m["id"])
    mod_user.role = "admin"
    db_session.commit()

    # Re-login to get admin role in JWT
    mod_token = client.post(
        "/api/v1/auth/login", json={"identifier": "mod_admin", "password": "StrongPass123!"}
    ).json()["access_token"]

    # Regular user cannot access admin routes
    denied = client.get("/api/v1/admin/reports", headers=_auth_header(user_token))
    assert denied.status_code == 403

    # User submits a product, then reports it
    prod = client.post(
        "/api/v1/products",
        headers=_auth_header(user_token),
        json={"url": "https://example.com/spam-item", "title": "Suspicious Promo"},
    ).json()

    rep = client.post(
        "/api/v1/reports",
        headers=_auth_header(user_token),
        json={"target_type": "product", "target_id": prod["id"], "reason": "Spam link"},
    )
    assert rep.status_code == 201
    report_id = rep.json()["id"]

    # Admin moderates report
    mod_res = client.post(
        f"/api/v1/admin/reports/{report_id}/moderate",
        headers=_auth_header(mod_token),
        json={"action": "remove_product", "reason": "Confirmed spam product"},
    )
    assert mod_res.status_code == 200

    # Removed product is no longer visible
    gone = client.get(f"/api/v1/products/{prod['id']}")
    assert gone.status_code == 404


def test_deployment_health_readiness_config_and_media_guard(client):
    from app.core.config import Settings

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"

    # Verify Supabase URL normalization & CORS wildcard protection
    cfg = Settings(
        database_url="postgres://user:pass@db.xyz.supabase.co:5432/postgres",
        frontend_url="https://gathercart.vercel.app/",
        cors_origins="*,https://preview.vercel.app/",
    )
    assert cfg.normalized_database_url == "postgresql+psycopg://user:pass@db.xyz.supabase.co:5432/postgres?sslmode=require"
    assert "*" not in cfg.cors_origin_list
    assert "https://gathercart.vercel.app" in cfg.cors_origin_list
    assert "https://preview.vercel.app" in cfg.cors_origin_list

    # Unauthenticated media upload rejected
    unauth = client.post("/api/v1/media/upload", files={"file": ("test.png", b"123", "image/png")})
    assert unauth.status_code == 401

    # Authenticated media upload returns 503 when Supabase Storage is not configured
    token, _, _ = _register_and_login(client, "media@example.com", "media_user")
    not_conf = client.post(
        "/api/v1/media/upload",
        headers=_auth_header(token),
        files={"file": ("test.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert not_conf.status_code == 503
