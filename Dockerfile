FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir sqlalchemy "psycopg[binary]" httpx requests beautifulsoup4 lxml pandas openpyxl python-dotenv dnspython rapidfuzz pydantic tenacity curl_cffi python-jobspy pytest

COPY . .

ENV PYTHONPATH=/app/src
CMD ["python", "run.py", "run-all"]
