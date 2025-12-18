# Makefile

.PHONY: help up down rebuild rebuild-all k8s-start k8s-stop k8s-build k8s-url k8s-status k8s-logs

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
.PHONY: test test-all test-users test-accounting test-payments test-integration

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

# ==================== Kubernetes ====================

.PHONY: k8s-start k8s-stop k8s-build k8s-url k8s-status k8s-logs

# Запуск Minikube
k8s-start:
	minikube start --driver=docker --memory=6144 --cpus=4
	minikube addons enable ingress

# Остановка
k8s-stop:
	minikube stop

# Удаление кластера
k8s-delete:
	minikube delete

# Сборка образов
k8s-build:
	@echo "Switching to Minikube Docker..."
	@eval $$(minikube docker-env)
	docker build -t accounting/users-service:latest -f ../services/users/Dockerfile ..
	docker build -t accounting/accounting-service:latest -f ../services/accounting/Dockerfile ..
	docker build -t accounting/payments-service:latest -f ../services/payments/Dockerfile ..
	docker build -t accounting/reports-service:latest -f ../services/reports/Dockerfile ..
	docker build -t accounting/documents-service:latest -f ../services/documents/Dockerfile ..
	docker build -t accounting/integrations-service:latest -f ../services/integrations/Dockerfile ..
	docker build -t accounting/api-gateway:latest -f ../api_gateway/Dockerfile ..

# Деплой
k8s-deploy:
	kubectl apply -k k8s/

# Удаление деплоя
k8s-undeploy:
	kubectl delete -k k8s/

# Статус
k8s-status:
	kubectl get all -n accounting

# Логи всех сервисов
k8s-logs:
	kubectl logs -n accounting -l app.kubernetes.io/part-of=accounting-system --all-containers -f

# Получить url для тестирования API
k8s-url:
	minikube service api-gateway -n accounting --url
