from unittest.mock import MagicMock, patch

from app.models.user import User
from app.services.ai.nemotron_provider import NemotronProvider


def test_ai_status_and_deterministic_fallback(client, db_session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    get_settings.cache_clear()

    status_res = client.get("/api/v1/ai/status")
    assert status_res.status_code == 200
    assert status_res.json()["nemotron_configured"] is False
    assert status_res.json()["mode"] == "deterministic_tools_fallback"

    # Ambiguous query asks clarifying question
    ambig = client.post("/api/v1/ai/chat", json={"message": "hi"})
    assert ambig.status_code == 200
    assert ambig.json()["grounded_only"] is True
    assert ambig.json()["clarifying_question"] is not None

    # Create a verified cheapest deal in DB and query it via AI chat
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "ai@example.com", "username": "ai_mod", "password": "StrongPass123!"},
    )
    assert reg.status_code == 201
    u = db_session.get(User, reg.json()["user"]["id"])
    u.role = "moderator"
    db_session.commit()

    token = client.post(
        "/api/v1/auth/login", json={"identifier": "ai_mod", "password": "StrongPass123!"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    s1 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "url": "https://blinkit.com/prn/borosil-kettle/prid/501",
            "title": "Borosil Electric Kettle 1.5L",
            "brand": "Borosil",
            "price": 1499,
        },
    )
    assert s1.status_code == 201
    pid = s1.json()["product_id"]

    s2 = client.post(
        "/api/v1/deals/submit",
        headers=headers,
        json={
            "product_id": pid,
            "url": "https://www.zepto.com/pn/borosil-kettle/pvid/502",
            "platform": "Zepto",
            "price": 1299,
        },
    )
    assert s2.status_code == 201

    chat = client.post(
        "/api/v1/ai/chat",
        json={"message": "Find cheapest kettle under ₹1500 and compare"},
    )
    assert chat.status_code == 200
    data = chat.json()
    assert data["grounded_only"] is True
    assert len(data["deals"]) >= 1
    assert data["deals"][0]["platform"] == "Zepto"
    assert data["deals"][0]["effective_price"] == 1299.0
    assert data["comparison"] is not None


def test_nemotron_provider_mocked_call(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key-not-real")
    from app.core.config import get_settings

    get_settings.cache_clear()
    provider = NemotronProvider()
    assert provider.is_configured is True

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {
        "choices": [{"message": {"content": "Zepto has the cheapest verified kettle at ₹1299."}}]
    }

    with patch("httpx.Client.post", return_value=fake_resp):
        out = provider.chat_completion([{"role": "user", "content": "kettle"}])
        assert "Zepto" in out

    get_settings.cache_clear()
