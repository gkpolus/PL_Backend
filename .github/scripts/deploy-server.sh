#!/usr/bin/env bash
# Локальная выкладка бэка на сервере заказчика.
set -euo pipefail

MODE="${MODE:-recreate}"

case "$MODE" in
  full|recreate|migrate-recreate|migrate|pull) ;;
  *)
    echo "Неизвестный режим ${MODE}" >&2
    exit 1
    ;;
esac

cd /opt/django_drf_shop_2024
git fetch origin
echo "server before: $(git rev-parse --short HEAD) tree $(git rev-parse 'HEAD^{tree}')"
echo "server origin: $(git rev-parse --short origin/main) tree $(git rev-parse 'origin/main^{tree}')"
git checkout -f -B main origin/main
echo "server after: $(git rev-parse --short HEAD) tree $(git rev-parse 'HEAD^{tree}')"

wait_backend() {
  local ok=0
  local i
  for i in $(seq 40); do
    if curl -fsS -o /dev/null http://127.0.0.1:5049/api/pages/home_slides/; then
      ok=1
      break
    fi
    sleep 3
  done
  if [[ "$ok" -ne 1 ]]; then
    docker logs --tail 80 gk_polus_django || true
    echo "Бэк не ответил после выкладки" >&2
    exit 1
  fi
}

run_migrate() {
  docker exec gk_polus_django python manage.py migrate --noinput
}

recreate_backend() {
  docker compose up -d --no-build --force-recreate django
  wait_backend
}

case "$MODE" in
  full)
    docker compose build django
    recreate_backend
    run_migrate
    wait_backend
    ;;
  recreate)
    recreate_backend
    ;;
  migrate-recreate)
    run_migrate
    recreate_backend
    ;;
  migrate)
    run_migrate
    wait_backend
    ;;
  pull)
    echo "Код бэка обновлён на сервере"
    ;;
esac

docker ps --filter name=gk_polus_django --format '{{.Names}} | {{.Status}}'
echo "Бэк обновлён: $MODE"
