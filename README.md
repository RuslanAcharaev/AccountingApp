# AccountingApp - проект онлайн-бухгалтерии

Микросервисная архитектура для сервиса онлайн-бухгалтерии.

## Архитектура

- **API Gateway** - единая точка входа, аутентификация, маршрутизация
- **Микросервисы**:
  - Users Service - управление пользователями
  - Accounting Service - основная бизнес-логика
  - Reports Service - генерация отчетов
  - Documents Service - управление документами
  - Payments Service - платежи и транзакции
  - Integration Service - координация внешних интеграций
- **Инфраструктура**:
  - PostgreSQL - основная БД
  - Redis - кеш и сессии
  - Kafka - события и асинхронная обработка
- **Заглушки** внешних сервисов (ФНС, ПФР, Банк, ЭДО)

## Технологии

- Python 3.12
- FastAPI
- PostgreSQL
- Redis
- Kafka
- Docker Compose
- Kubernetes (на финальном этапе)
- uv - управление зависимостями

## Быстрый старт

### Запуск инфраструктуры

```bash
cd infrastructure
docker-compose up -d --build
```

### Запуск сервисов

Каждый сервис можно запустить локально или через Docker Compose.

## Структура проекта

```
accountingapp/
├── api_gateway/          # API Gateway
├── services/             # Микросервисы
├── shared/               # Общие библиотеки
├── mocks/                # Заглушки внешних сервисов
└── infrastructure/       # Docker Compose, K8s манифесты
```
