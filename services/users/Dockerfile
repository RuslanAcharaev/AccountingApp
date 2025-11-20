FROM python:3.12-slim

# Устанавливаем зависимости для компиляции
RUN apt-get update && apt-get install -y \
    libpq-dev gcc && \
    rm -rf /var/lib/apt/lists/*

# Устанавливаем uv
RUN pip install uv

WORKDIR /app

# Копирование pyproject.toml для установки зависимостей
COPY pyproject.toml ./

# Установка зависимостей из pyproject.toml
RUN uv pip install --system -r pyproject.toml

# Копирование кода приложения
COPY app ./app

# Переменные окружения
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Запуск приложения
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
