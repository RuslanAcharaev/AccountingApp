# Makefile

.PHONY: up down rebuild rebuild-all logs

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

# Логи всех сервисов
logs:
	docker compose logs -f $(SERVICES)

# Логи конкретного сервиса
logs-%:
	docker compose logs -f $*

# Рестарт сервисов (без пересборки)
restart:
	docker compose restart $(SERVICES)

# Очистка неиспользуемых образов
clean:
	docker image prune -f
	docker builder prune -f
