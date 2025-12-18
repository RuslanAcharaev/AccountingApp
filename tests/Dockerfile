FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    gcc libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

RUN pip install uv

WORKDIR /app

# Только shared и зависимости тестов
COPY shared ./shared
RUN uv pip install --system -e ./shared

COPY tests/pyproject.toml ./pyproject.toml
RUN uv pip install --system -r pyproject.toml

# Тесты монтируются через volumes
WORKDIR /app/tests

ENV PYTHONUNBUFFERED=1

CMD ["pytest", "-v"]
