# syntax=docker/dockerfile:1
# Base images are pinned to exact release tags. To pin by digest as well, run
#   docker buildx imagetools inspect node:22.12.0-bookworm-slim
# and append @sha256:<digest> (not done here: it needs registry access).

FROM node:22.12.0-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12.8-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src \
    VOICEGUARD_HOST=0.0.0.0 VOICEGUARD_PORT=8000
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY src ./src
COPY data ./data
COPY --from=frontend /build/dist ./frontend/dist
RUN useradd --system --create-home voiceguard && mkdir -p /app/var && chown voiceguard /app/var
USER voiceguard
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "voiceguard", "serve"]
