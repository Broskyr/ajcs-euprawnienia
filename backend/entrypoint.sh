#!/bin/sh
set -e

echo "[eUprawnienia] Oczekiwanie na bazę danych..."
python - <<'EOF'
import os, time, sys
import psycopg

host = os.environ.get("POSTGRES_HOST", "db")
port = os.environ.get("POSTGRES_PORT", "5432")
dbname = os.environ.get("POSTGRES_DB", "euprawnienia")
user = os.environ.get("POSTGRES_USER", "euprawnienia")
password = os.environ.get("POSTGRES_PASSWORD", "euprawnienia_dev_password")

for i in range(30):
    try:
        with psycopg.connect(host=host, port=port, dbname=dbname, user=user, password=password, connect_timeout=3):
            print("[eUprawnienia] Połączenie z PostgreSQL nawiązane.")
            sys.exit(0)
    except Exception as exc:
        print(f"[eUprawnienia] Próba {i+1}/30 nieudana: {exc}")
        time.sleep(1)

print("[eUprawnienia] Nie udało się połączyć z bazą danych.")
sys.exit(1)
EOF

echo "[eUprawnienia] Generowanie brakujących migracji (jeśli istnieją)..."
python manage.py makemigrations core audit organization accounts systems requests_workflow entitlements documents integrations lifecycle --noinput

echo "[eUprawnienia] Wykonywanie migracji bazy danych..."
python manage.py migrate --noinput

echo "[eUprawnienia] Zbieranie plików statycznych..."
python manage.py collectstatic --noinput

if [ "${DEMO_MODE:-false}" = "true" ] && [ "${ENVIRONMENT:-development}" = "development" ]; then
    echo "[eUprawnienia] Tryb demonstracyjny aktywny – inicjalizacja danych demo..."
    python manage.py seed_demo_data
fi

if [ "${INIT_EMERGENCY_ADMIN:-true}" = "true" ]; then
    python manage.py init_emergency_admin
fi

echo "[eUprawnienia] Uruchamianie serwera Gunicorn..."
exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
