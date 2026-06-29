# Stage 1: build CSS (Node.js, discarded after)
FROM node:22-alpine AS css-builder
WORKDIR /app/theme/static_src
COPY theme/static_src/package*.json ./
RUN npm ci
COPY theme/static_src/ ./
RUN npm run build

# Stage 2: final image (Python only)
FROM python:3.14-slim
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=css-builder /app/theme/static/css/styles.css ./theme/static/css/styles.css

ENV DATABASE_URL=postgresql

RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]
