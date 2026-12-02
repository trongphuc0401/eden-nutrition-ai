FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000 \
    PDF_OUTPUT_DIR=/var/data/pdf

# DejaVu covers Vietnamese diacritics for the ReportLab PDFs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/app ./app
COPY backend/data ./data
COPY backend/migrations ./migrations
COPY backend/scripts ./scripts

RUN mkdir -p /var/data/pdf /output/pdf

# One worker: the report job queue runs in-process (state is persisted to Postgres).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
