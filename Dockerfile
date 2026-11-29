# PADELBOOK PRO · demo en un solo contenedor (web + API). Panino Labs
FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend .
ENV VITE_DEMO=1
RUN npx vite build

FROM python:3.12-slim
WORKDIR /srv
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app app
COPY backend/alembic.ini .
COPY backend/migrations migrations
COPY --from=web /web/dist /srv/static
ENV DEMO_MODE=1 FRONTEND_DIST=/srv/static SUPERADMIN_EMAIL=root@demo.pro SUPERADMIN_PASSWORD=Demo1234!
CMD ["sh", "-c", "uvicorn app.server:site --host 0.0.0.0 --port ${PORT:-8000}"]
