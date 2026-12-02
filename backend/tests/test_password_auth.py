from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.main import app
from app.models.user import User
from app.services import auth_service


@pytest.fixture()
def isolated_auth_db(monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    User.__table__.create(bind=engine)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr(auth_service, "SessionLocal", testing_session)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "google_client_id", None)
    monkeypatch.setattr(settings, "google_client_secret", None)
    yield testing_session
    engine.dispose()


def test_password_hashing_and_verification() -> None:
    hashed = auth_service.hash_password("FreshCitrus123")
    assert hashed.startswith("scrypt$")
    assert auth_service.verify_password("FreshCitrus123", hashed) is True
    assert auth_service.verify_password("WrongPassword", hashed) is False
    assert auth_service.verify_password("FreshCitrus123", "malformed") is False
    assert auth_service.verify_password("FreshCitrus123", None) is False


def test_register_login_me_update_change_password_and_logout(isolated_auth_db) -> None:
    client = TestClient(app, base_url="https://testserver")

    config_res = client.get("/v1/auth/configuration")
    assert config_res.status_code == 200
    assert config_res.json()["password_enabled"] is True

    # Unauthenticated before login
    assert client.get("/v1/auth/me").status_code == 401

    # Register with username + password
    reg_res = client.post(
        "/v1/auth/register",
        json={
            "username": "MinhAnh_01",
            "email": "MinhAnh@Example.com",
            "name": "Minh Anh",
            "password": "secret123",
        },
    )
    assert reg_res.status_code == 201, reg_res.text
    user = reg_res.json()["user"]
    assert user["username"] == "minhanh_01"
    assert user["email"] == "minhanh@example.com"
    assert user["name"] == "Minh Anh"
    assert user["has_password"] is True
    assert "password_hash" not in user

    # Session cookie keeps user logged in
    me_res = client.get("/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["user"]["id"] == user["id"]
    assert me_res.json()["password_enabled"] is True

    # Duplicate username/email rejected with 409
    dup_user = client.post("/v1/auth/register", json={"username": "minhanh_01", "password": "secret123"})
    assert dup_user.status_code == 409
    assert dup_user.json()["detail"]["code"] == "username_taken"

    dup_email = client.post("/v1/auth/register", json={"username": "other_user", "email": "minhanh@example.com", "password": "secret123"})
    assert dup_email.status_code == 409
    assert dup_email.json()["detail"]["code"] == "email_taken"

    # Update account info
    patch_res = client.patch("/v1/auth/me", json={"name": "Minh Anh Nguyen"})
    assert patch_res.status_code == 200
    assert patch_res.json()["user"]["name"] == "Minh Anh Nguyen"

    # Change password requires correct current password
    bad_pw = client.post(
        "/v1/auth/change-password",
        json={"current_password": "wrong", "new_password": "newsecret123"},
    )
    assert bad_pw.status_code == 401

    ok_pw = client.post(
        "/v1/auth/change-password",
        json={"current_password": "secret123", "new_password": "newsecret123"},
    )
    assert ok_pw.status_code == 200

    # Logout clears session
    assert client.post("/v1/auth/logout").status_code == 204
    assert client.get("/v1/auth/me").status_code == 401

    # Old password fails, new password works via username or email
    assert client.post("/v1/auth/login", json={"account": "minhanh_01", "password": "secret123"}).status_code == 401
    login_by_email = client.post(
        "/v1/auth/login",
        json={"account": "MINHANH@EXAMPLE.COM", "password": "newsecret123"},
    )
    assert login_by_email.status_code == 200
    assert login_by_email.json()["user"]["id"] == user["id"]
    assert login_by_email.json()["user"]["name"] == "Minh Anh Nguyen"


def test_register_validation_errors(isolated_auth_db) -> None:
    client = TestClient(app, base_url="https://testserver")

    missing_id = client.post("/v1/auth/register", json={"password": "secret123"})
    assert missing_id.status_code == 422
    assert missing_id.json()["detail"]["code"] == "missing_identifier"

    bad_username = client.post("/v1/auth/register", json={"username": "ab", "password": "secret123"})
    assert bad_username.status_code == 422
    assert bad_username.json()["detail"]["code"] == "invalid_username"

    weak_pw = client.post("/v1/auth/register", json={"username": "valid_user", "password": "123"})
    assert weak_pw.status_code == 422
    assert weak_pw.json()["detail"]["code"] == "weak_password"


def test_user_profile_routes_require_auth_and_save_profile(isolated_auth_db, monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(app, base_url="https://testserver")
    assert client.get("/v1/auth/profile").status_code == 401
    assert client.put("/v1/auth/profile", json={"age": 28, "gender": "Nữ", "heightCm": 160, "weightKg": 68}).status_code == 401

    reg_res = client.post("/v1/auth/register", json={"username": "profile_user", "password": "secret123"})
    assert reg_res.status_code == 201
    user_id = reg_res.json()["user"]["id"]

    stored: dict[str, object] = {}

    def fake_get(uid: str):
        return stored.get(uid)

    def fake_upsert(*, user_id: str, data: dict):
        result = {"completed": True, "profile": data}
        stored[user_id] = result
        return result

    monkeypatch.setattr("app.api.auth_routes.get_user_profile", fake_get)
    monkeypatch.setattr("app.api.auth_routes.upsert_user_profile", fake_upsert)

    initial = client.get("/v1/auth/profile")
    assert initial.status_code == 200
    assert initial.json() == {"completed": False, "profile": None}

    payload = {
        "age": 28,
        "gender": "Nữ",
        "heightCm": 160,
        "weightKg": 68,
        "hometown": "TP. Hồ Chí Minh",
        "allergies": ["Sữa"],
        "dislikes": ["Chuối"],
        "preferences": ["Ít đường"],
        "notes": "",
        "activityLevel": "light",
        "healthRestrictionStatus": "unknown",
    }
    saved = client.put("/v1/auth/profile", json=payload)
    assert saved.status_code == 200
    assert saved.json()["completed"] is True
    assert saved.json()["profile"]["hometown"] == "TP. Hồ Chí Minh"

    fetched = client.get("/v1/auth/profile")
    assert fetched.status_code == 200
    assert fetched.json()["completed"] is True
    assert fetched.json()["profile"]["age"] == 28
    assert user_id in stored

    missing_hometown = client.put("/v1/auth/profile", json={**payload, "hometown": "   "})
    assert missing_hometown.status_code == 422
