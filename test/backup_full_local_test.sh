#!/usr/bin/env bash
# Полный сценарий резервной копии на НАСТОЯЩЕМ локальном PostgreSQL: дамп, SHA-256, пробное восстановление,
# сверка строк и RLS. Адрес Supabase здесь не проверяется: во временной копии скрипта убрана одна строка проверки
# адреса (только для этого теста), сам tools/backup_and_verify.sh не меняется. Supabase не затрагивается.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
PGBIN="${PGBIN:-}"
if [ -z "$PGBIN" ]; then for v in 18 17 16 15; do [ -x "/usr/lib/postgresql/$v/bin/initdb" ] && { PGBIN="/usr/lib/postgresql/$v/bin"; break; }; done; fi
[ -n "$PGBIN" ] && [ -x "$PGBIN/initdb" ] || { echo "нет PostgreSQL: тест не запущен"; exit 2; }
PASS=0; FAIL=0; N=0
ok(){ N=$((N+1)); if [ "$1" = 1 ]; then PASS=$((PASS+1)); echo "✓ $2"; else FAIL=$((FAIL+1)); echo "✗ $2"; fi; }
W="$(mktemp -d)"; chmod 700 "$W"; PORT=$((20000 + RANDOM % 20000)); DATA="$W/src"
run_pg(){ if [ "$(id -u)" = 0 ]; then su postgres -c "$*"; else sh -c "$*"; fi; }
[ "$(id -u)" = 0 ] && chown postgres "$W"
run_pg "$PGBIN/initdb -D '$DATA' -U postgres -A trust >/dev/null" || { echo "initdb не выполнен"; exit 2; }
run_pg "$PGBIN/pg_ctl -D '$DATA' -o '-p $PORT -k $W -c listen_addresses=localhost' -l '$W/src.log' -w start >/dev/null" || { echo "сервер не запущен"; exit 2; }
trap 'run_pg "$PGBIN/pg_ctl -D '"'"'$DATA'"'"' -m immediate stop >/dev/null 2>&1"; rm -rf "$W" "${BKROOT:-}"' EXIT
P="$PGBIN/psql -X -At -h localhost -p $PORT -U postgres -d postgres -v ON_ERROR_STOP=1"
$P -q <<'SQL'
create schema auth; create table auth.users(id uuid primary key, email text, created_at timestamptz default now());
insert into auth.users(id,email) values ('11111111-1111-1111-1111-111111111111','a@example.test'),('22222222-2222-2222-2222-222222222222','b@example.test');
create table public.notes(id serial primary key, owner uuid, body text);
alter table public.notes enable row level security;
create policy notes_own on public.notes using (owner = '11111111-1111-1111-1111-111111111111');
insert into public.notes(owner, body) select '11111111-1111-1111-1111-111111111111', 'заметка '||g from generate_series(1,25) g;
create table public.profiles(id uuid primary key, name text);
insert into public.profiles values ('11111111-1111-1111-1111-111111111111','Тест');
SQL
# временная копия скрипта: только строка проверки адреса Supabase убрана
S="$W/tools/backup_and_verify.sh"; mkdir -p "$W/tools" && cp "$ROOT/tools/backup_and_verify.sh" "$S"
grep -q "if not (direct or pooler): raise SystemExit(3)" "$S" || { echo "строка проверки адреса не найдена — тест остановлен"; exit 2; }
sed -i 's/^if not (direct or pooler): raise SystemExit(3)$/pass  # тест: адрес Supabase здесь не проверяем/' "$S"
BKROOT="$(mktemp -d)"; chmod 700 "$BKROOT"; BK="$BKROOT/bk"   # вне временной копии скрипта: иначе сработает защита «внутри репозитория»
OUT_LOG="$W/run.log"
# initdb не запускается от root: в песочнице скрипт идёт от пользователя postgres (на ноутбуке — от обычного пользователя)
if [ "$(id -u)" = 0 ]; then
  chown -R postgres "$W" "$BKROOT"
  su postgres -c "env -i PATH='$PATH' HOME='$W' SOB_MODE=local PGBIN='$PGBIN' SOB_BACKUP_DIR='$BK' SOB_DB_URL='postgresql://postgres@localhost:$PORT/postgres' bash '$S'" > "$OUT_LOG" 2>&1; RC=$?
else
  env -i PATH="$PATH" HOME="$W" SOB_MODE=local PGBIN="$PGBIN" SOB_BACKUP_DIR="$BK" SOB_DB_URL="postgresql://postgres@localhost:$PORT/postgres" bash "$S" > "$OUT_LOG" 2>&1; RC=$?
fi
ok $([ "$RC" -eq 0 ] && echo 1 || echo 0) "1 полный прогон завершён с кодом 0 (код $RC)"
[ "$RC" -ne 0 ] && { echo "--- журнал прогона:"; cat "$OUT_LOG"; echo "---"; }
ok $(grep -q "ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО" "$OUT_LOG" && echo 1 || echo 0) "2 итог «ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО»"
D="$(ls -d "$BK"/*/ 2>/dev/null | head -1)"
ok $([ -n "$D" ] && echo 1 || echo 0) "3 папка копии создана"
ok $(grep -q "^result=ok$" "$D/VERIFY.txt" 2>/dev/null && echo 1 || echo 0) "4 VERIFY.txt: result=ok"
ok $(cd "$D" && sha256sum -c --quiet SHA256SUMS >/dev/null 2>&1 && echo 1 || echo 0) "5 контрольные суммы SHA-256 совпадают"
ok $([ "$(stat -c %a "$D")" = 700 ] && [ -z "$(find "$D" -maxdepth 1 -type f ! -perm 600)" ] && echo 1 || echo 0) "6 права: папка 700, все файлы 600"
ok $(grep -qE "$(printf '%s' 'postgres://|password|SECRET')" "$OUT_LOG" && echo 0 || echo 1) "7 в выводе нет строки подключения и пароля"
ok $(grep -q "tables=" "$D/VERIFY.txt" && echo 1 || echo 0) "8 таблиц в сверке: $(grep tables= "$D/VERIFY.txt" 2>/dev/null)"
ok $(grep -q "^public.notes|25$" "$D/live_counts.txt" && echo 1 || echo 0) "9 в копии: public.notes = 25 строк"
ok $(grep -q "^public.notes|t$" "$D/live_rls.txt" && echo 1 || echo 0) "10 в копии: RLS на public.notes включён"
echo "ИТОГО $PASS / $N"; [ "$FAIL" -eq 0 ]
