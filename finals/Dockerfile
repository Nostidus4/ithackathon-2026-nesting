# Build:  docker build -t cutting-plan finals/        (context = this folder; works for linux/amd64 and linux/arm64)
# Run:    docker run -p 8700:8700 -v cutplan-data:/data cutting-plan        then open http://localhost:8700
# Optional environment: GEMINI_API_KEY (assistant), CUTPLAN_CORES, CUTPLAN_MAX_QUEUED, ... (see server/settings.py)

# ---- 1. Rust engine
FROM rust:1-bookworm AS engine
WORKDIR /src
COPY engine/ ./
RUN cargo build --release --locked -p marker

# ---- 2. Web app
FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- 3. Runtime: Python + the two build products. Layout mirrors the repository so server/settings.py finds data/ and web/dist.
FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server/ server/
COPY data/ data/
COPY --from=web /web/dist web/dist
COPY --from=engine /src/target/release/marker /app/engine/marker
RUN useradd --system --create-home --uid 10001 app && mkdir /data && chown app /data
USER app
ENV ENGINE_BIN=/app/engine/marker CUTPLAN_DATA_DIR=/data CUTPLAN_HOST=0.0.0.0 CUTPLAN_PORT=8700 PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8700
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8700/api/health', timeout=4)"]
CMD ["python", "-m", "server"]
