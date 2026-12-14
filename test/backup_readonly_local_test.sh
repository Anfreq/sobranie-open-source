#!/usr/bin/env bash
# Проверка режима «только чтение» на НАСТОЯЩЕМ локальном PostgreSQL (не эмулятор).
# Берёт функцию q() прямо из tools/backup_and_verify.sh и выполняет её под set -euo pipefail, как скрипт.
# Сети и Supabase не используются. Нужен установленный PostgreSQL (initdb, pg_ctl, psql).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
SCRIPT="$ROOT/tools/backup_and_verify.sh"
PASS=0; FAIL=0; N=0
ok(){ N=$((N+1)); if [ "$1" = 1 ]; then PASS=$((PASS+1)); echo "✓ $2"; else FAIL=$((FAIL+1)); echo "✗ $2"; fi; }

PGBIN="${PGBIN:-}"
if [ -z "$PGBIN" ]; then for v in 18 17 16 15; do [ -x "/usr/lib/postgresql/$v/bin/initdb" ] && { PGBIN="/usr/lib/postgresql/$v/bin"; break; }; done; fi
[ -n "$PGBIN" ] || PGBIN="$(dirname "$(command -v initdb)")"
[ -x "$PGBIN/initdb" ] || { echo "нет PostgreSQL (initdb): тест не запущен"; exit 2; }
WORK="$(mktemp -d)"; chmod 700 "$WORK"
PORT=$((20000 + RANDOM % 20000)); DATA="$WORK/data"
run_pg(){ if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else sh -c "$*"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$WORK"
run_pg "$PGBIN/initdb -D '$DATA' -U postgres -A trust >/dev/null" || { echo "initdb не выполнен"; rm -rf "$WORK"; exit 2; }
run_pg "$PGBIN/pg_ctl -D '$DATA' -o '-p $PORT -k $WORK -c listen_addresses=\"\"' -l '$WORK/pg.log' -w start >/dev/null" || { echo "сервер не запущен"; rm -rf "$WORK"; exit 2; }
trap 'run_pg "$PGBIN/pg_ctl -D '"'"'$DATA'"'"' -m immediate stop >/dev/null 2>&1"; rm -rf "$WORK"' EXIT

# Та же функция, что в скрипте, и те же переменные
CONN="host=$WORK port=$PORT dbname=postgres user=postgres connect_timeout=15"
Q_DEF="$(grep '^q(){' "$SCRIPT")"
[ -n "$Q_DEF" ] || { echo "в скрипте не найдена функция q()"; exit 2; }
eval "$Q_DEF"

# 1. Точная ошибка из реального запуска: номер версии должен читаться под set -u без ошибок
OUT="$(set -euo pipefail; SV="$(q 'show server_version_num')" && echo $((SV / 10000)) 2>&1)"; RC=$?
ok $([ "$RC" -eq 0 ] && [ "$OUT" -ge 10 ] 2>/dev/null && echo 1 || echo 0) "1 версия сервера читается под set -u без «unbound variable» (вывод: $OUT)"
# 2. Режим «только чтение» действует на текущую сессию
RO_NOW="$(set -euo pipefail; q "SELECT current_setting('default_transaction_read_only')" 2>&1)"
ok $([ "$RO_NOW" = "on" ] && echo 1 || echo 0) "2 default_transaction_read_only = on (вывод: $RO_NOW)"
# 3. Запись запрещена: CREATE TABLE должна упасть и таблица не появиться
q "CREATE TABLE sobranie_ro_probe(x int)" >/dev/null 2>&1; WRC=$?
EXISTS="$(q "SELECT to_regclass('public.sobranie_ro_probe') IS NOT NULL" 2>/dev/null)"
ok $([ "$WRC" -ne 0 ] && [ "$EXISTS" = "f" ] && echo 1 || echo 0) "3 запись в той же сессии запрещена (код $WRC, таблица не создана: $EXISTS)"
# 4. Обычное чтение работает (счёт строк)
CNT="$(q "SELECT count(*) FROM pg_namespace" 2>&1)"
ok $([[ "$CNT" =~ ^[0-9]+$ ]] && echo 1 || echo 0) "4 чтение работает (вывод: $CNT)"
echo "ИТОГО $PASS / $N"; [ "$FAIL" -eq 0 ]
