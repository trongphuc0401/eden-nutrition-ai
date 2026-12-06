from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Eden Nutrition API"
    app_env: str = "local"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/ai_nutrition"
    cors_allow_origins: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
    llm_provider: str = "gemini"
    llm_api_key: str | None = None
    llm_model: str = "gemini-2.0-flash"
    llm_base_url: str | None = None
    embedding_provider: str = "openai"
    embedding_api_key: str | None = None
    embedding_model: str = "text-embedding-3-small"
    embedding_base_url: str | None = None
    embedding_dimensionality: int = 1536
    openai_api_key: str | None = None
    openai_model: str = "gpt-6-luna"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_embedding_model: str = "text-embedding-3-small"
    zai_api_key: str | None = None
    zai_model: str = "glm-4.7-flash"
    zai_base_url: str = "https://api.z.ai/api/paas/v4"
    report_recipe_mode: str = "mock"
    report_model_timeout_seconds: int = 45
    report_model_max_retries: int = 1
    report_recipe_max_repairs: int = 2
    report_job_active_timeout_seconds: int = 180
    report_job_persistence_enabled: bool = True
    report_rate_limit_per_hour: int = 0  # 0 = no limit
    # inline: the web process runs report jobs in a thread (single instance, local dev).
    # external: web only queues jobs in Postgres; `python -m app.worker` runs them (any number of instances).
    report_worker_mode: str = "inline"
    report_worker_poll_seconds: float = 1.0
    rate_limit_backend: str = "auto"  # auto (Postgres, memory when unreachable) | db | memory
    login_max_failures: int = 5  # per account inside the lockout window
    login_max_failures_per_ip: int = 20
    login_lockout_seconds: int = 900
    chat_rate_limit_per_minute: int = 0  # 0 = no limit
    chat_rate_limit_per_day: int = 200
    # local: PDFs on disk (PDF_OUTPUT_DIR). supabase: Supabase Storage bucket, downloaded through signed URLs.
    pdf_storage: str = "local"
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "report-pdfs"
    pdf_signed_url_seconds: int = 300
    privacy_policy_version: str = "2026-12-06"
    privacy_consent_required: bool = True  # health-data endpoints refuse users without current consent
    llm_http_timeout_seconds: float = 45.0
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"
    reference_data_source: str = "auto"  # auto | db | json
    reference_min_db_ingredients: int = 20
    reference_cache_seconds: int = 300
    chat_mode: str = "template"  # template (deterministic answers from data) | zai (LLM writes the answer from tool facts)
    chat_persistence_enabled: bool = True  # store threads in Supabase; falls back to memory when the DB is unavailable
    chat_history_messages: int = 8
    pdf_output_dir: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://localhost:3000/api/v1/auth/google/callback"
    session_secret: str | None = None
    # Set this for an HTTPS proxy (for example Vercel) even if the FastAPI
    # process itself runs locally behind a tunnel.
    session_cookie_secure: bool | None = None
    frontend_url: str = "http://localhost:3000"
    storage_fallback: bool = False  # set at startup when PDF_STORAGE=supabase lacks credentials

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
    )

    def model_post_init(self, __context) -> None:
        # One source of truth for the Z.AI model: LLM_MODEL used to be set separately and drifted from ZAI_MODEL.
        # When the legacy LLM path also uses Z.AI and LLM_MODEL is not set explicitly, it follows ZAI_MODEL.
        if self.llm_provider.strip().lower() == "zai" and "llm_model" not in self.model_fields_set:
            self.llm_model = self.zai_model
        # Fail safe instead of failing to boot: without Supabase credentials there is no shared PDF storage, so
        # keep the single-process setup (PDFs on local disk, jobs in a thread of the web process).
        self.storage_fallback = False
        if self.pdf_storage.strip().lower() == "supabase" and not (self.supabase_url and self.supabase_service_role_key):
            self.pdf_storage = "local"
            self.report_worker_mode = "inline"
            self.storage_fallback = True

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def google_auth_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.session_secret)

    @property
    def session_cookie_https_only(self) -> bool:
        return self.is_production if self.session_cookie_secure is None else self.session_cookie_secure

    @property
    def pdf_dir(self) -> Path:
        if self.pdf_output_dir:
            return Path(self.pdf_output_dir)
        return Path(__file__).resolve().parents[2] / "output" / "pdf"

    def validate_production(self) -> None:
        if not self.is_production:
            return
        missing = [
            name
            for name, value in (
                ("SESSION_SECRET", self.session_secret),
                ("GOOGLE_CLIENT_ID", self.google_client_id),
                ("GOOGLE_CLIENT_SECRET", self.google_client_secret),
                ("ZAI_API_KEY", self.zai_api_key),
            )
            if not value
        ]
        if missing:
            raise RuntimeError(f"APP_ENV=production requires: {', '.join(missing)}")
        if self.report_recipe_mode.strip().lower() == "mock":
            raise RuntimeError("APP_ENV=production must not use REPORT_RECIPE_MODE=mock")
        if len(self.session_secret or "") < 32:
            raise RuntimeError("SESSION_SECRET must be at least 32 characters")
        if self.report_worker_mode.strip().lower() == "external" and self.pdf_storage.strip().lower() == "local":
            # the worker writes the PDF; a web instance on another machine could not serve it from local disk
            raise RuntimeError("REPORT_WORKER_MODE=external needs shared PDF storage (PDF_STORAGE=supabase)")


settings = Settings()
