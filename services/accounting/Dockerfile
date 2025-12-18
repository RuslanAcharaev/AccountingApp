FROM python:3.12-slim

# Устанавливаем зависимости для компиляции
RUN apt-get update && apt-get install -y \
    libpq-dev gcc && \
    rm -rf /var/lib/apt/lists/*

# Устанавливаем uv
RUN pip install uv

WORKDIR /app

# Копирование shared библиотеки (нужно установить первой)
COPY shared ./shared

# Установка shared как локального пакета
RUN uv pip install --system -e ./shared

# Копирование pyproject.toml для установки зависимостей
COPY services/accounting/pyproject.toml ./pyproject.toml

# Установка зависимостей из pyproject.toml
RUN uv pip install --system -r pyproject.toml

# Копирование кода приложения
COPY services/accounting/app ./app

COPY services/accounting/alembic.ini ./alembic.ini
COPY services/accounting/migrations ./migrations

# Переменные окружения
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Запуск приложения
CMD sh -c "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"
