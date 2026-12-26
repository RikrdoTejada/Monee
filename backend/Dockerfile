FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY monee ./monee
RUN pip install --no-cache-dir .

RUN useradd --uid 1000 monee && install -d -o monee -g monee /datos /copias
USER monee
ENV MONEE_DATOS=/datos MONEE_COPIAS=/copias

CMD ["python", "-m", "monee.worker"]
