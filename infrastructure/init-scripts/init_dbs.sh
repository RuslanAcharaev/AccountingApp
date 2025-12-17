#!/bin/bash
set -e

# Функция для создания базы данных, если она не существует
function create_db() {
    local database=$1
    echo "Creating database '$database'..."
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
        SELECT 'CREATE DATABASE $database'
        WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$database')\gexec
EOSQL
}

# Список баз данных
create_db "users_db"
create_db "accounting_db"
create_db "documents_db"
create_db "payments_db"
create_db "reports_db"
create_db "test_db"
