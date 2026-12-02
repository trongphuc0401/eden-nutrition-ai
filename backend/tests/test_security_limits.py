"""Login throttling, chat rate limits, account deletion guards and the data fixes shipped with them."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.api import auth_routes
from app.api.auth_routes import require_user
from app.config import settings
from app.main import app
from app.services.auth_service import AuthError
from app.services.chat.tools import allergen_tags
from app.services.report_data_service import load_ingredient_index


def _wrong_password(**_: object) -> dict:
    raise AuthError(401, "invalid_credentials", "Tài khoản hoặc mật khẩu không đúng.")


def test_login_locks_account_after_repeated_failures(monkeypatch) -> None:
    monkeypatch.setattr(settings, "login_max_failures", 3)
    monkeypatch.setattr(auth_routes, "authenticate_user", _wrong_password)
    client = TestClient(app)
    codes = [client.post("/v1/auth/login", json={"account": "victim", "password": f"guess{i}"}).status_code for i in range(4)]
    assert codes == [401, 401, 401, 429]
    locked = client.post("/v1/auth/login", json={"account": "VICTIM ", "password": "x"})
    assert locked.status_code == 429
    assert locked.json()["detail"]["code"] == "too_many_attempts"
    assert int(locked.headers["Retry-After"]) > 0
    # another account from another address is not affected
    other = client.post("/v1/auth/login", json={"account": "someone", "password": "x"}, headers={"X-Forwarded-For": "10.0.0.9"})
    assert other.status_code == 401


def test_database_outage_does_not_count_as_failed_login(monkeypatch) -> None:
    monkeypatch.setattr(settings, "login_max_failures", 1)

    def outage(**_: object) -> dict:
        raise AuthError(503, "database_unavailable", "down")

    monkeypatch.setattr(auth_routes, "authenticate_user", outage)
    client = TestClient(app)
    assert [client.post("/v1/auth/login", json={"account": "a", "password": "b"}).status_code for _ in range(3)] == [503] * 3


def test_successful_login_clears_failures(monkeypatch) -> None:
    monkeypatch.setattr(settings, "login_max_failures", 2)
    client = TestClient(app)
    monkeypatch.setattr(auth_routes, "authenticate_user", _wrong_password)
    assert client.post("/v1/auth/login", json={"account": "u", "password": "x"}).status_code == 401
    monkeypatch.setattr(auth_routes, "authenticate_user", lambda **_: {"id": "u1", "has_password": True})
    assert client.post("/v1/auth/login", json={"account": "u", "password": "ok"}).status_code == 200
    monkeypatch.setattr(auth_routes, "authenticate_user", _wrong_password)
    assert client.post("/v1/auth/login", json={"account": "u", "password": "x"}).status_code == 401


def test_chat_messages_are_rate_limited_per_user(monkeypatch) -> None:
    monkeypatch.setattr(settings, "chat_rate_limit_per_minute", 2)
    app.dependency_overrides[require_user] = lambda: {"id": "chatty"}
    client = TestClient(app)
    try:
        codes = [client.post("/v1/chat", json={"message": "dinh dưỡng của cam"}).status_code for _ in range(3)]
        assert codes == [200, 200, 429]
        app.dependency_overrides[require_user] = lambda: {"id": "quiet"}
        assert client.post("/v1/chat", json={"message": "dinh dưỡng của cam"}).status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_chat_daily_cap(monkeypatch) -> None:
    monkeypatch.setattr(settings, "chat_rate_limit_per_day", 1)
    app.dependency_overrides[require_user] = lambda: {"id": "daily"}
    client = TestClient(app)
    try:
        assert client.post("/v1/chat", json={"message": "cam"}).status_code == 200
        second = client.post("/v1/chat", json={"message": "cam"})
        assert second.status_code == 429
        assert "hôm nay" in second.json()["detail"]["message"]
    finally:
        app.dependency_overrides.clear()


def test_delete_account_requires_typed_confirmation() -> None:
    app.dependency_overrides[require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "has_password": False}
    client = TestClient(app)
    try:
        response = client.request("DELETE", "/v1/auth/me", json={"confirm": "ok"})
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "confirmation_required"
    finally:
        app.dependency_overrides.clear()


def test_consent_rejects_outdated_policy_version() -> None:
    app.dependency_overrides[require_user] = lambda: dict(auth_routes.LOCAL_DEV_USER)
    client = TestClient(app)
    try:
        stale = client.post("/v1/auth/privacy-consent", json={"version": "2000-01-01", "accepted": True})
        assert stale.status_code == 409
        current = client.post("/v1/auth/privacy-consent", json={"version": settings.privacy_policy_version, "accepted": True})
        assert current.status_code == 200 and current.json()["up_to_date"] is True
        assert client.post("/v1/auth/privacy-consent", json={"version": settings.privacy_policy_version, "accepted": False}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_bananas_are_in_season_all_year() -> None:
    index = load_ingredient_index()
    bananas = [item for key, item in index.items() if key == item["ingredient_id"] and item["ingredient_id"].startswith("chuoi")]
    assert bananas
    assert all(item["season_months"] == list(range(1, 13)) for item in bananas)


def test_unreviewed_allergen_links_show_only_for_matching_allergy() -> None:
    banana = {"condition_codes": ["latex_fruit_syndrome"], "unverified_condition_codes": ["latex_fruit_syndrome"]}
    assert allergen_tags(banana, {"allergies": []}) == []
    assert allergen_tags(banana, {"allergies": ["latex"]}) == ["Hội chứng dị ứng latex-trái cây"]
    verified = {"condition_codes": ["kiwi_allergy"], "unverified_condition_codes": []}
    assert allergen_tags(verified, {}) == ["Dị ứng kiwi"]


def test_health_data_endpoints_need_consent(monkeypatch) -> None:
    monkeypatch.setattr(settings, "privacy_consent_required", True)
    app.dependency_overrides[require_user] = lambda: {"id": "11111111-1111-1111-1111-111111111111"}
    client = TestClient(app)
    try:
        response = client.post("/v1/chat", json={"message": "cam"})
        assert response.status_code == 428
        assert response.json()["detail"]["code"] == "consent_required"
    finally:
        app.dependency_overrides.clear()


def test_missing_supabase_credentials_fall_back_to_single_process() -> None:
    from app.config import Settings

    fallback = Settings(pdf_storage="supabase", report_worker_mode="external", supabase_url=None, supabase_service_role_key=None)
    assert (fallback.pdf_storage, fallback.report_worker_mode, fallback.storage_fallback) == ("local", "inline", True)
    configured = Settings(pdf_storage="supabase", report_worker_mode="external", supabase_url="https://x.supabase.co", supabase_service_role_key="k")
    assert (configured.pdf_storage, configured.report_worker_mode, configured.storage_fallback) == ("supabase", "external", False)
