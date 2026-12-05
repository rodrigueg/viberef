# VibeRef: small image, built as is on a Raspberry Pi (arm64) or a PC (amd64).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    VIBEREF_DATA_DIR=/data \
    VIBEREF_REFERENCES_DIR=/references \
    HOME=/tmp

WORKDIR /app

COPY app/requirements.txt .
RUN pip install -r requirements.txt

COPY app/biblio ./biblio
COPY app/static ./static

# default user; docker-compose.yml can run the app as another uid:gid (PUID / PGID)
RUN useradd --uid 1000 --no-create-home --home-dir /tmp --shell /usr/sbin/nologin viberef
USER 1000:1000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)" || exit 1

# a single process: SQLite and the login throttle stay consistent
CMD ["uvicorn", "biblio.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
