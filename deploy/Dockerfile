FROM node:22-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run typecheck && npm run build
WORKDIR /voice
COPY poc/package*.json ./
RUN npm ci --omit=dev && node -e "require('@discordjs/voice');require('@snazzah/davey');require('node:sqlite')"

FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 DSI_STATE_DIR=/data DSI_AUTO_CHANNEL=1 DSI_CLOUD_HOST=1
WORKDIR /app
COPY --from=web /usr/local/bin/node /usr/local/bin/node
COPY --from=web /voice/node_modules poc/node_modules
COPY backend/requirements.lock backend/
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 ca-certificates && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r backend/requirements.lock 'numpy>=2,<3'
COPY backend/ backend/
COPY poc/ poc/
COPY frontend/rules.json frontend/login.html frontend/
COPY --from=web /build/dist frontend/dist/
RUN mkdir /data && chown 10001:10001 /data && node -e "require('./poc/node_modules/@snazzah/davey')" && python -c "import backend.playtest"
USER 10001:10001
CMD ["sh","-c","exec python -m uvicorn backend.playtest:build --factory --host 0.0.0.0 --port ${PORT:-8766} --workers 1 --no-access-log --no-proxy-headers --ws-max-size 4096 --log-level critical"]
