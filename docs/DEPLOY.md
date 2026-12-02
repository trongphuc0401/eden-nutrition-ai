# Deploy production: Vercel (frontend) + Render (backend + Postgres)

```
Trình duyệt ──► https://<app>.vercel.app          (Next.js, Vercel)
                   └─ /api/*  ──proxy──►  https://fresh-citrus-api.onrender.com   (FastAPI, Docker)
                                              ├─ Postgres + pgvector (Render)
                                              └─ Disk /var/data/pdf (PDF report)
```

Frontend gọi backend qua `/api` trên cùng domain Vercel (cấu hình `rewrites` trong `frontend/next.config.ts`).
Cookie đăng nhập vì vậy là first-party, không bị trình duyệt chặn.

## Chạy frontend Vercel với backend local qua ngrok

Phù hợp để demo hoặc phát triển khi backend chưa được deploy. Vercel proxy `/api/*` tới URL HTTPS của ngrok, do đó frontend vẫn dùng cùng-origin `/api` và không đưa URL tunnel vào mã nguồn.

1. Chạy backend local trên cổng 8000, rồi mở tunnel: `ngrok http 8000`.
2. Sao chép URL `https://...ngrok-free.app` mà ngrok cấp.
3. Trong Vercel, đặt biến **Production** cho project (Root Directory: `frontend`):

| Biến | Giá trị |
| --- | --- |
| `BACKEND_URL` | URL HTTPS của ngrok, không có dấu `/` cuối |
| `NEXT_PUBLIC_API_URL` | `/api` |

4. Redeploy frontend sau khi đổi biến; `BACKEND_URL` được Next.js đọc khi build để tạo rewrite.

Nếu dùng Google sign-in, trong `backend/.env` đặt `FRONTEND_URL` và `GOOGLE_REDIRECT_URI` theo URL Vercel (`https://<app>.vercel.app` và `https://<app>.vercel.app/api/v1/auth/google/callback`), đồng thời thêm URL đó vào Google OAuth. Khi FastAPI chạy local nhưng được Vercel gọi qua tunnel, đặt thêm `SESSION_COOKIE_SECURE=true` để cookie đăng nhập chỉ đi qua HTTPS.

> URL ngrok miễn phí thường thay đổi khi khởi động lại. Sau mỗi lần URL đổi, cập nhật `BACKEND_URL` trên Vercel và redeploy. Không gửi `backend/.env` hay token ngrok lên Git.

## 1. Google OAuth client

Google Cloud Console → APIs & Services → Credentials → *Create OAuth client ID* (Web application):

- Authorized JavaScript origins: `https://<app>.vercel.app`, `http://localhost:3000`
- Authorized redirect URIs:
  - `https://<app>.vercel.app/api/v1/auth/google/callback`
  - `http://localhost:3000/api/v1/auth/google/callback`
- OAuth consent screen: chọn *External*, thêm scope `openid`, `email`, `profile`. Khi còn ở chế độ *Testing* chỉ test users đăng nhập được — bấm *Publish app* trước khi mở cho mọi người.

## 2. Backend trên Render

1. Push branch lên GitHub.
2. Render → *New* → *Blueprint* → chọn repo. Render đọc `render.yaml`, tạo `fresh-citrus-api` + `fresh-citrus-db`.
3. Điền các biến `sync: false`:

| Biến | Giá trị |
| --- | --- |
| `ZAI_API_KEY` | key Z.ai (key mới, đã rotate) |
| `LLM_API_KEY` | key cho endpoint smoothie cũ (có thể dùng lại key Z.ai) |
| `EMBEDDING_API_KEY` | key Gemini cho embedding/RAG |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | từ bước 1 |
| `GOOGLE_REDIRECT_URI` | `https://<app>.vercel.app/api/v1/auth/google/callback` |
| `FRONTEND_URL` | `https://<app>.vercel.app` |
| `CORS_ALLOW_ORIGINS` | `https://<app>.vercel.app` |

`SESSION_SECRET` được Render tự sinh. Mỗi lần deploy, `python scripts/migrate.py` chạy trước (tạo extension `vector`, bảng, áp `migrations/*.sql`).

4. Seed dữ liệu trái cây + embedding một lần (Render → service → *Shell*):

```bash
python scripts/import_vietnamese_fruit_data.py
```

5. Kiểm tra: `https://fresh-citrus-api.onrender.com/health` và `/system-status`.

> Nếu muốn dùng Supabase (DB đang dùng ở local) thay cho Render Postgres: xoá khối `databases` và `fromDatabase` trong `render.yaml`, đặt `DATABASE_URL` là connection string Supabase.

Backend từ chối khởi động khi `APP_ENV=production` mà thiếu `SESSION_SECRET` / Google / `ZAI_API_KEY`, hoặc còn `REPORT_RECIPE_MODE=mock`.

## 3. Frontend trên Vercel

Vercel → *Add New Project* → chọn repo → **Root Directory: `frontend`**. Environment Variables:

| Biến | Giá trị |
| --- | --- |
| `BACKEND_URL` | `https://fresh-citrus-api.onrender.com` |
| `NEXT_PUBLIC_API_URL` | `/api` |

`NEXT_PUBLIC_*` được gắn lúc build, nên sau khi đổi giá trị cần *Redeploy*.

## 4. Kiểm tra sau deploy

- Mở `https://<app>.vercel.app` → *Tiếp tục với Google* → quay lại workspace với avatar Google.
- Tạo report → theo dõi các bước → *Tải PDF 2 trang* (kiểm tra dấu tiếng Việt).
- `https://<app>.vercel.app/api/v1/auth/me` khi chưa đăng nhập → 401.
- Mở report bằng tài khoản khác → 404.
- Restart service trên Render → report cũ vẫn mở và tải PDF được.

## Ghi chú

- Build local trên Git Bash (Windows): đừng truyền `NEXT_PUBLIC_API_URL=/api` trên dòng lệnh vì MSYS đổi nó thành `C:/Program Files/Git/api`. Bỏ trống thì mặc định đã là `/api`.
- Giới hạn tạo report: `REPORT_RATE_LIMIT_PER_HOUR` (mặc định 10/người/giờ).
- Backend chạy 1 worker vì hàng đợi report nằm trong process; trạng thái job được lưu vào Postgres.

## Scaling, limits and privacy (2026-12)

**Services.** `render.yaml` now has two services built from the same image:

| Service | Command | Role |
|---|---|---|
| `fresh-citrus-api` (web) | uvicorn | API; only *queues* report jobs (`REPORT_WORKER_MODE=external`) |
| `fresh-citrus-report-worker` (worker) | `python -m app.worker` | claims jobs from `report_jobs` with `FOR UPDATE SKIP LOCKED`, runs LangGraph, uploads the PDF |

Web deploys no longer interrupt reports; a worker that dies loses only its 4-minute lease, and a job that
crashes a worker 3 times is marked failed. Local development keeps `REPORT_WORKER_MODE=inline` (thread in the web process).

**Before syncing the blueprint**

1. Create a **private** Supabase Storage bucket `report-pdfs` and set `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY`
   on both services (`PDF_STORAGE=supabase`; downloads redirect to a 5-minute signed URL).
2. Set `ZAI_API_KEY` (and the Google OAuth values) on the worker too.
3. Migration `0013_rate_limits_worker_privacy.sql` runs in the pre-deploy step: `rate_limit_hits`,
   `report_jobs.owner_id/pdf_key`, `users.privacy_consent_*`, year-round season fix.
4. The blueprint adds a `starter` worker; web (`starter`) and DB (`basic-256mb`) plans are unchanged — upgrade them in the dashboard (recommended: web `standard`, DB `basic-1gb` for backups). Without Supabase credentials the backend falls back to single-process mode and the worker idles.

**Limits** (all counted in Postgres, shared by every instance): login 5 wrong passwords per account / 20 per IP
per 15 min (`LOGIN_*`), chat 8 messages/min and 200/day per user (`CHAT_RATE_LIMIT_*`), reports 10/hour.

**Privacy.** Users must accept the policy at `/privacy` (version `PRIVACY_POLICY_VERSION`, mirrored in
`frontend/src/features/privacy/privacy-policy.tsx`) before chat, reports and profile saving work (HTTP 428 otherwise).
`DELETE /v1/auth/me` deletes the account, profile, chats, report jobs and PDFs. Bump both versions whenever the
policy text changes. Set `NEXT_PUBLIC_PRIVACY_CONTACT` on Vercel to show a contact channel. Have the policy text
reviewed by someone qualified in Vietnamese data-protection law before launch.

**Observability.** Every model call logs `llm_call {provider, model, purpose, latency_ms, tokens, ok}`. Set
`LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` to also send prompts and outputs to Langfuse.
Evals: CI runs the 90 deterministic graph cases on every push; `.github/workflows/live-evals.yml` runs them weekly
against the real model (needs the `ZAI_API_KEY` repository secret).
