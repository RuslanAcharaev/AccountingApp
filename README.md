# Распределенная система онлайн-бухгалтерии

Проект представляет собой микросервисную систему для автоматизации бухгалтерского учета. Реализован на Python (FastAPI) с использованием асинхронного взаимодействия через Kafka.

Архитектура включает сервисы управления пользователями, счетами, платежами, документооборотом, отчетностью и интеграциями с внешними системами (Банк, ФНС).

Стек технологий:
- Язык: Python 3.12
- Фреймворк: FastAPI
- Базы данных: PostgreSQL, Redis
- Брокер сообщений: Apache Kafka
- Система очередей: Celery
- Оркестрация: Docker Compose, Kubernetes

### Сервисы

| Сервис | Порт | Назначение |
|--------|------|------------|
| api-gateway | 8080 | Единая точка входа, маршрутизация |
| users | 8001 | Пользователи, компании, аутентификация |
| accounting | 8002 | План счетов, проводки |
| documents | 8003 | Документооборот |
| reports | 8004 | Отчёты, налоговые декларации |
| payments | 8005 | Платежи |
| integrations | 8006 | Интеграции (банк, ФНС) |

---

## Установка и запуск

### Требования

- Docker и Docker Compose
- Python 3.12+ (для локальной разработки)
- Make (опционально)

### Запуск через Docker Compose

```bash
cd infrastructure

# Запуск всех сервисов
docker-compose up -d

# Проверка статуса
docker-compose ps

# Просмотр логов
docker-compose logs -f api-gateway
```

API доступен по адресу: http://localhost:8080

### Запуск в Kubernetes (Minikube)

```bash
# Запуск кластера
minikube start --driver=docker --memory=6144 --cpus=4
minikube addons enable ingress

# Сборка образов
minikube docker-env | Invoke-Expression  # Windows
eval $(minikube docker-env)              # Linux/macOS

docker build -t accounting/users-service:latest -f services/users/Dockerfile .
docker build -t accounting/api-gateway:latest -f api_gateway/Dockerfile .
# ... остальные сервисы

# Применение манифестов
kubectl apply -f infrastructure/k8s/namespace.yaml
kubectl apply -f infrastructure/k8s/configmaps/
kubectl apply -f infrastructure/k8s/secrets/
kubectl apply -f infrastructure/k8s/infrastructure/
kubectl apply -f infrastructure/k8s/services/

# Получение URL
minikube service api-gateway -n accounting --url
```
### Make
В директории `infrastructure` расположен Makefile для удобного управления проектом.

----

## Документация API

После запуска доступна интерактивная документация:

Swagger UI: http://localhost:8080/docs

---

## Тестирование

### Юнит-тесты
```bash
cd infrastructure

# Все юнит-тесты
docker-compose -f docker-compose.test.yml run --rm test-users
docker-compose -f docker-compose.test.yml run --rm test-accounting
docker-compose -f docker-compose.test.yml run --rm test-payments
# и т.д. для остальных сервисов
```

### Интеграционные тесты
```bash
# Запуск инфраструктуры
docker-compose up -d

# Запуск тестов
docker-compose -f docker-compose.test.yml run --rm test-integration
```

Тесты находятся в директории tests/:

- tests/unit/ — юнит-тесты для каждого сервиса
- tests/integration/ — интеграционные тесты через API Gateway

---

## Структура проекта

```text
AccountingApp/
├── api_gateway/                 # API Gateway
│   └── app/
├── services/
│   ├── users/                   # Сервис пользователей
│   │   ├── app/
│   │   │   ├── api/v1/
│   │   │   ├── models/
│   │   │   ├── repositories/
│   │   │   ├── schemas/
│   │   │   └── services/
│   │   └── migrations/
│   ├── accounting/              # Сервис бухгалтерии
│   ├── payments/                # Сервис платежей
│   ├── reports/                 # Сервис отчётов
│   ├── documents/               # Сервис документов
│   └── integrations/            # Сервис интеграций
├── shared/                      # Общий код
│   ├── clients/                 # HTTP клиенты
│   ├── database/                # Подключение к БД
│   ├── models/                  # Общие модели
│   └── utils/                   # Утилиты (Kafka, Redis, логирование)
├── infrastructure/
│   ├── docker-compose.yml       # Локальный запуск
│   ├── docker-compose.test.yml  # Тестовое окружение
│   └── k8s/                     # Kubernetes манифесты
└── tests/
    ├── unit/                    # Юнит-тесты
    └── integration/             # Интеграционные тесты
```
