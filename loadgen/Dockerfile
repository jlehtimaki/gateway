FROM python:3.12-slim AS builder

WORKDIR /app
COPY pyproject.toml .
COPY src/ ./src/
RUN pip install --no-cache-dir .

FROM python:3.12-slim

WORKDIR /app
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY src/ ./src/

ENV PYTHONPATH=/app/src
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

ENTRYPOINT ["python", "-m", "loadgen"]
