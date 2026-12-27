FROM node:24-slim AS app
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/monee ./monee
RUN pip install --no-cache-dir .
COPY --from=app /app/dist ./app

RUN useradd --uid 1000 monee && install -d -o monee -g monee /datos /copias
USER monee
ENV MONEE_DATOS=/datos MONEE_COPIAS=/copias MONEE_APP=/app/app

CMD ["python", "-m", "monee.worker"]
