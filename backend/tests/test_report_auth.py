from pathlib import Path
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.api.auth_routes import require_user
from app.api.report_routes import _pdf_download_filename
from app.config import settings
from app.main import app
from app.services.pdf_storage import pdf_storage
from app.services.report_job_service import report_job_service


REQUEST = {
    "profile": {"age": 30, "gender": "female", "height_cm": 160, "weight_kg": 72, "goal": "overweight_obesity_weight_management"},
    "ingredientIds": ["cam"],
    "servings": 1,
    "locale": "vi",
}


def _as(user_id: str) -> None:
    app.dependency_overrides[require_user] = lambda: {"id": user_id, "email": None, "name": None, "avatar_url": None}


def test_report_routes_require_login(monkeypatch):
    app.dependency_overrides.clear()
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(app)
    assert client.post("/v1/reports", json=REQUEST).status_code == 401
    assert client.get("/v1/reports/rpt_missing").status_code == 401
    assert client.get("/v1/auth/me").status_code == 401


def test_other_users_report_is_hidden():
    client = TestClient(app)
    _as("user-a")
    created = client.post("/v1/reports", json=REQUEST)
    assert created.status_code == 202, created.text
    report_id = created.json()["report_id"]
    assert client.get(f"/v1/reports/{report_id}").status_code == 200

    _as("user-b")
    assert client.get(f"/v1/reports/{report_id}").status_code == 404
    assert client.get(f"/v1/reports/{report_id}/pdf").status_code == 404
    app.dependency_overrides.clear()


def test_rate_limit_per_user(monkeypatch):
    monkeypatch.setattr(settings, "report_rate_limit_per_hour", 1)
    client = TestClient(app)
    _as("user-rate-limited")
    assert client.post("/v1/reports", json=REQUEST).status_code == 202
    limited = client.post("/v1/reports", json=REQUEST)
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "rate_limited"
    app.dependency_overrides.clear()


def test_local_dev_user_when_oauth_not_configured(monkeypatch):
    app.dependency_overrides.clear()
    monkeypatch.setattr(settings, "app_env", "local")
    monkeypatch.setattr(settings, "google_client_id", None)
    client = TestClient(app)
    response = client.get("/v1/auth/me")
    assert response.status_code == 200
    assert response.json()["user"]["id"] == auth_routes.LOCAL_DEV_USER["id"]


def test_pdf_download_filename_is_readable():
    assert (
        _pdf_download_filename(
            {"report": {"title": "Sinh tố Ổi Xanh & Đu Đủ", "created_at": "2026-12-05T18:30:00Z"}},
            "rpt_a0518e2c8b3a",
        )
        == "Sinh-to-Oi-Xanh-Du-Du-2026-12-06.pdf"
    )
    assert (
        _pdf_download_filename({"report": {}, "updated_at": "2026-12-06T05:00:00Z"}, "rpt_a0518e2c8b3a")
        == "Eden-Nutrition-rpt_a0518e2c8b3a-2026-12-06.pdf"
    )


def test_download_pdf_returns_readable_filename(tmp_path: Path, monkeypatch):
    pdf_file = tmp_path / "rpt_test123.pdf"
    pdf_file.write_bytes(b"%PDF-1.4\n%test\n")
    fake_job = {
        "report_id": "rpt_test123",
        "owner_id": "user-pdf",
        "status": "completed",
        "pdf_path": str(pdf_file),
        "updated_at": "2026-12-06T05:00:00Z",
        "report": {"title": "Sinh tố Cam Tươi & Yến Mạch", "created_at": "2026-12-06T05:00:00Z"},
    }
    monkeypatch.setattr(report_job_service, "exists", lambda rid: rid == "rpt_test123")
    monkeypatch.setattr(report_job_service, "owner_id", lambda rid: "user-pdf")
    monkeypatch.setattr(report_job_service, "snapshot", lambda rid: fake_job)

    client = TestClient(app)
    _as("user-pdf")
    try:
        local_resp = client.get("/v1/reports/rpt_test123/pdf")
        assert local_resp.status_code == 200
        assert 'filename="Sinh-to-Cam-Tuoi-Yen-Mach-2026-12-06.pdf"' in local_resp.headers.get("content-disposition", "")

        fake_job["pdf_path"] = "supabase://report-pdfs/reports/rpt_test123.pdf"
        captured: dict[str, str] = {}

        def fake_signed_url(key: str, download_name: str) -> str:
            captured["key"] = key
            captured["download_name"] = download_name
            return "https://example.supabase.co/signed.pdf"

        monkeypatch.setattr(pdf_storage, "signed_url", fake_signed_url)
        remote_resp = client.get("/v1/reports/rpt_test123/pdf", follow_redirects=False)
        assert remote_resp.status_code == 307
        assert captured["download_name"] == "Sinh-to-Cam-Tuoi-Yen-Mach-2026-12-06.pdf"
    finally:
        app.dependency_overrides.clear()
