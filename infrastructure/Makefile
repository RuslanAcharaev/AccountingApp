# Makefile

.PHONY: help up down rebuild rebuild-all test test-all test-users test-accounting test-payments test-integration

help: ## Показать справку
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-20s$(NC) %s\n", $$1, $$2}'

# ============ Docker Compose ============
# Список сервисов (без инфраструктуры)
SERVICES = users-service accounting-service documents-service reports-service payments-service integrations-service

# Запустить всё
up:
	docker compose up -d

# Остановить всё
down:
	docker compose down

# Пересобрать только сервисы
rebuild:
	docker compose up -d --build $(SERVICES)

# Пересобрать конкретный сервис
rebuild-%:
	docker compose up -d --build $*

# Пересобрать всё (включая инфраструктуру)
rebuild-all:
	docker compose up -d --build

# Рестарт сервисов (без пересборки)
restart:
	docker compose restart $(SERVICES)

# Очистка неиспользуемых образов
clean:
	docker image prune -f
	docker builder prune -f


# ============ Тестирование ============

test-users: ## Юнит-тесты users сервиса
	@echo "Running users unit tests..."
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-users
	@echo "Users tests completed!"

test-accounting: ## Юнит-тесты accounting сервиса
	@echo "Running accounting unit tests..."
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-accounting
	@echo "Accounting tests completed!"

test-payments: ## Юнит-тесты payments сервиса
	@echo "Running payments unit tests..."
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-payments
	@echo "Payments tests completed!"

test-documents: ## Юнит-тесты documents сервиса
	@echo "Running documents unit tests..."
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-documents
	@echo "Documents tests completed!"

test-reports: ## Юнит-тесты reports сервиса
	@echo "Running reports unit tests..."
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-reports
	@echo "Reports tests completed!"

test-unit: test-users test-accounting test-documents test-payments test-reports ## Все юнит-тесты
	@echo "All unit tests completed!"

# Для разработки - запуск конкретного теста
test-specific: ## make test-specific SERVICE=users TEST=test_schemas
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm \
		-e PYTHONPATH=/app/services/$(SERVICE):/app \
		test-runner pytest -v /app/tests/unit/$(SERVICE) -k "$(TEST)"

# Shell для отладки
test-shell-users: ## Shell в контексте users сервиса
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm \
		test-users /bin/bash

test-integration: ## Интеграционные тесты
	@echo "Running integration tests..."
	@echo "Make sure all services are running"
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-integration
	@echo "Integration tests completed!"

test-integration-company: ## Интеграционные тесты: компании и счета
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-integration \
		pytest -v /app/tests/integration/test_01_company_accounts.py --tb=long

test-integration-transactions: ## Интеграционные тесты: проводки и балансы
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-integration \
		pytest -v /app/tests/integration/test_02_transactions.py --tb=long

test-integration-payments: ## Интеграционные тесты: платежи
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-integration \
		pytest -v /app/tests/integration/test_03_payments.py --tb=long

test-integration-tax-declarations: ## Интеграционные тесты: налоговые декларации
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm test-integration \
		pytest -v /app/tests/integration/test_04_tax_declarations.py --tb=long

test-all: test-unit test-integration ## Все тесты (юнит + интеграционные)
	@echo "All tests completed!"
