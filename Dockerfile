FROM python:3.12.8-slim@sha256:2199a62885a12290dc9c5be3ca0681d367576ab7bf037da120e564723292a2f0

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.lock ./
COPY src ./src
COPY policies ./policies
COPY scripts ./scripts
COPY sample_data ./sample_data
RUN pip install --no-cache-dir --upgrade pip==24.3.1 \
    && pip install --no-cache-dir --require-hashes -r requirements.lock

RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
