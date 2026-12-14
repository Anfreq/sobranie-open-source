#!/usr/bin/env bash
# «Собрание»: полная резервная копия рабочей базы Supabase + проверка восстановления на этом компьютере.
#
# Что делает (рабочую базу НЕ меняет — все запросы к ней только на чтение):
#   1. Спрашивает строку подключения (Session pooler, порт 5432) скрытым вводом. Пароль нигде не сохраняется:
#      временный файл .pgpass (права 600) удаляется при выходе, в журналы строка не пишется.
#   2. Сверяет версии: pg_dump должен быть той же или новее основной версии сервера.
#   3. Считает строки во всех таблицах public + auth.users (только чтение).
#   4. Снимает две копии в формате custom: public (схема + данные + права + RLS) и auth.users (схема + данные),
#      плюс список бакетов/объектов Storage (сами файлы Storage в дамп не попадают — см. инструкцию).
#   5. Считает контрольные суммы SHA-256.
#   6. Поднимает временный PostgreSQL на этом компьютере, восстанавливает копию, сравнивает число строк и
#      включённый RLS по каждой таблице, затем удаляет временную базу.
# Итог: «ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО» и код 0 — или список расхождений и код 1.
#
# Запуск:  bash tools/backup_and_verify.sh            (папка копии: ~/sobranie-backups/<дата-время>)
# Нужны:   psql, pg_dump, pg_restore, initdb, pg_ctl той же или новее версии, что сервер (PGBIN=/usr/lib/postgresql/17/bin).
# Только для автотеста: SOB_DB_URL (строка подключения из окружения), SOB_BACKUP_DIR, SOB_KEEP_TMP=1.
set -euo pipefail
umask 077

say(){ printf '%s\n' "$*"; }
die(){ printf '✗ %s\n' "$*" >&2; exit 1; }

# --- режим и папка копии: проверяются ДО чтения строки подключения и до любого подключения
case "${SOB_MODE:-}" in
  test) ;;
  local) ;;   # только автотесты на локальном стенде (loopback): см. проверку адреса ниже
  *) die "не задан режим: укажите SOB_MODE=test (скрипт работает только с тестовым проектом sobranie-test; SOB_MODE=local — только для автотестов на 127.0.0.1)" ;;
esac
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
BK_CHECK="$(python3 - "${SOB_BACKUP_DIR:-$HOME/sobranie-backups}" "$REPO_ROOT" <<'PY'
import os, sys
d = os.path.realpath(os.path.expanduser(sys.argv[1])); root = os.path.realpath(sys.argv[2])
# облачные папки и публичные каталоги сайта: копии туда не пишем
bad = {'Dropbox','OneDrive','iCloud Drive','Mobile Documents','Google Drive','GoogleDrive','Yandex.Disk','Public','public','www','html','dist','srv'}
if d == root or d.startswith(root + os.sep): raise SystemExit(3)
if set(d.split(os.sep)) & bad: raise SystemExit(3)
print(d)
PY
)" || die "папка копии не может быть внутри репозитория, облачной или публичной папки (остановлено до подключения)"
SOB_BACKUP_DIR="$BK_CHECK"; export SOB_BACKUP_DIR

PGBIN="${PGBIN:-}"
if [ -z "$PGBIN" ]; then for v in 18 17 16 15; do [ -x "/usr/lib/postgresql/$v/bin/pg_dump" ] && { PGBIN="/usr/lib/postgresql/$v/bin"; break; }; done; fi
[ -n "$PGBIN" ] || PGBIN="$(dirname "$(command -v pg_dump || echo /usr/bin/pg_dump)")"
for t in psql pg_dump pg_restore initdb pg_ctl; do [ -x "$PGBIN/$t" ] || die "не найден $PGBIN/$t (установите postgresql-client и postgresql той же версии, что сервер)"; done
command -v python3 >/dev/null || die "нужен python3"

WORK="$(mktemp -d)"; TMPDB=""
cleanup(){ if [ -n "$TMPDB" ] && [ -z "${SOB_KEEP_TMP:-}" ]; then "$PGBIN/pg_ctl" -D "$TMPDB" stop -m immediate >/dev/null 2>&1 || true; rm -rf "$TMPDB"; fi; rm -rf "$WORK"; }
trap cleanup EXIT

# --- 1. строка подключения: скрытый ввод, пароль — только во временном .pgpass
URL="${SOB_DB_URL:-}"
if [ -z "$URL" ]; then
  say "Вставьте строку подключения Supabase (Project Settings → Database → Connection string → Session pooler)."
  say "Ввод скрыт. Строка нигде не сохраняется."
  IFS= read -rs -p "Строка подключения: " URL; echo
fi
[ -n "$URL" ] || die "пустая строка подключения"
export PGPASSFILE="$WORK/pgpass"
CONN="$(URL="$URL" PGPASSFILE="$PGPASSFILE" SOB_MODE="${SOB_MODE:-}" python3 - <<'PY'
import os, re, urllib.parse as u
# Тестовый режим (SOB_MODE=test): только проект sobranie-test. Проверка по hostname и имени пользователя,
# а не поиском подстроки во всей строке (пароль и параметры не учитываются). Ничего не печатаем.
TEST_REF = 'abcdefghijklmnopqrst'     # sobranie-test (tools/SUPABASE_TEST_SETUP.md)
WORK_REF = 'zyxwvutsrqponmlkjihg'     # рабочая база — запрещена в тестовом режиме
p = u.urlsplit(os.environ['URL'].strip())
if p.scheme not in ('postgres', 'postgresql') or not p.hostname: raise SystemExit(2)
user = u.unquote(p.username or 'postgres'); pw = u.unquote(p.password or '')
host = p.hostname; port = p.port or 5432; db = (p.path or '/postgres').lstrip('/') or 'postgres'
# Допускаются только два вида адреса sobranie-test:
#   прямой:  хост db.<ref>.supabase.co, пользователь postgres
#   pooler:  хост <имя>.pooler.supabase.com (официальный домен), пользователь postgres.<ref>
# Рабочий ref нигде в строке (даже в пароле или параметрах) не допускается.
if WORK_REF in os.environ['URL'].lower(): raise SystemExit(3)
if os.environ.get('SOB_MODE') == 'local':
    # режим автотестов: только loopback и никаких адресов Supabase
    if host not in ('127.0.0.1', 'localhost') or 'supabase' in host.lower(): raise SystemExit(3)
    esc0 = lambda s: s.replace('\\', '\\\\').replace(':', '\\:')
    with open(os.environ['PGPASSFILE'], 'w') as f: f.write(f"{esc0(host)}:{port}:{esc0(db)}:{esc0(user)}:{esc0(pw)}\n")
    os.chmod(os.environ['PGPASSFILE'], 0o600)
    print(f"host={host} port={port} dbname={db} user={user} sslmode=disable connect_timeout=15 application_name=sobranie-backup")
    raise SystemExit(0)
direct = re.fullmatch(r'db\.' + TEST_REF + r'\.supabase\.co', host) is not None and user == 'postgres'
pooler = re.fullmatch(r'[a-z0-9-]+\.pooler\.supabase\.com', host) is not None and user == 'postgres.' + TEST_REF
if not (direct or pooler): raise SystemExit(3)
esc = lambda s: s.replace('\\', '\\\\').replace(':', '\\:')
with open(os.environ['PGPASSFILE'], 'w') as f: f.write(f"{esc(host)}:{port}:{esc(db)}:{esc(user)}:{esc(pw)}\n")
os.chmod(os.environ['PGPASSFILE'], 0o600)
q = u.parse_qs(p.query); ssl = q.get('sslmode', ['require' if host not in ('localhost', '127.0.0.1') and not host.startswith('/') else 'disable'])[0]
print(f"host={host} port={port} dbname={db} user={user} sslmode={ssl} connect_timeout=15 application_name=sobranie-backup")
PY
)" || { rc=$?; if [ "$rc" = 3 ]; then die "тестовый режим: строка подключения не относится к sobranie-test (остановлено до подключения)"; fi; die "строка подключения не распознана (ожидается postgresql://user:пароль@host:5432/postgres)"; }
unset URL SOB_DB_URL
# Режим «только чтение» и таймаут задаются SQL-командами в КАЖДОМ подключении. Параметр options в строке
# подключения не используем: Session pooler Supabase его не применяет (supabase/supavisor#206), и проверка
# молча проходила бы без защиты. pg_dump сам открывает транзакции только для чтения.
# Каждый запрос идёт отдельным файлом (-f): SET и сам запрос — отдельные команды, у каждой своя транзакция.
# Так режим «только чтение» действует на запрос (проверено на PostgreSQL 16: запись в одной строке -c проходила,
# а в -f — ERROR read-only). -q убирает теги «SET», иначе они попадают в вывод и ломают числа.
q(){ local f="$WORK/q.sql"; { printf '%s\n' "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;" "SET statement_timeout = 120000;" "$1;"; } > "$f"; "$PGBIN/psql" "$CONN" -q -X -At -v ON_ERROR_STOP=1 -f "$f"; }

# --- 2. версии
SV="$(q 'show server_version_num')" || die "нет подключения к базе (проверьте строку, сеть, пароль)"
SMAJ=$((SV / 10000)); DMAJ="$("$PGBIN/pg_dump" --version | sed -E 's/.* ([0-9]+)(\.[0-9]+)?.*/\1/')"
say "Сервер PostgreSQL $SMAJ, pg_dump $DMAJ"
[ "$DMAJ" -ge "$SMAJ" ] || die "pg_dump $DMAJ старше сервера $SMAJ: установите postgresql-client-$SMAJ и запустите с PGBIN=/usr/lib/postgresql/$SMAJ/bin"
RO_NOW="$(q "SELECT current_setting('transaction_read_only')")" || die "нет подключения к базе (проверка режима)"
[ "$RO_NOW" = "on" ] || die "не удалось включить режим «только чтение» (сервер сообщил: $RO_NOW) — остановлено"

# --- 3. число строк (только чтение)
COUNT_SQL="select table_schema||'.'||table_name, (xpath('/row/c/text()', query_to_xml(format('select count(*) as c from %I.%I', table_schema, table_name), false, true, '')))[1]::text
  from information_schema.tables where table_type='BASE TABLE' and (table_schema='public' or (table_schema='auth' and table_name='users')) order by 1"
RLS_SQL="select n.nspname||'.'||c.relname, c.relrowsecurity from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind='r' order by 1"
q "$COUNT_SQL" > "$WORK/live_counts.txt"
q "$RLS_SQL" > "$WORK/live_rls.txt"
say "Таблиц: $(wc -l < "$WORK/live_counts.txt"), строк всего: $(awk -F'|' '{s+=$2} END{print s+0}' "$WORK/live_counts.txt")"

# --- 4. копии
STAMP="$(date +%Y%m%d-%H%M%S)"; OUT="${SOB_BACKUP_DIR:-$HOME/sobranie-backups}/$STAMP"; mkdir -p "$OUT"; chmod 700 "$OUT"
"$PGBIN/pg_dump" "$CONN" -Fc -Z 6 -n public -f "$OUT/public.dump"
"$PGBIN/pg_dump" "$CONN" -Fc -Z 6 -t auth.users -f "$OUT/auth_users.dump"
q "select coalesce(json_agg(b), '[]') from (select id, name, public from storage.buckets order by id) b" > "$OUT/storage_buckets.json" 2>/dev/null || echo '[]' > "$OUT/storage_buckets.json"
q "select coalesce(json_agg(o), '[]') from (select bucket_id, name, created_at from storage.objects order by bucket_id, name) o" > "$OUT/storage_objects.json" 2>/dev/null || echo '[]' > "$OUT/storage_objects.json"
q "$COUNT_SQL" > "$WORK/live_counts_after.txt"
if ! cmp -s "$WORK/live_counts.txt" "$WORK/live_counts_after.txt"; then
  die "во время копирования в базе менялись данные (кто-то пользуется приложением) — сверка была бы неточной. Повторите в тихое время (например, ночью)."
fi
cp "$WORK/live_counts.txt" "$OUT/live_counts.txt"; cp "$WORK/live_rls.txt" "$OUT/live_rls.txt"
( cd "$OUT" && sha256sum public.dump auth_users.dump storage_buckets.json storage_objects.json live_counts.txt live_rls.txt > SHA256SUMS )
say "Копия: $OUT ($(du -sh "$OUT" | cut -f1))"

# --- 5. проверка целостности файлов
( cd "$OUT" && sha256sum -c --quiet SHA256SUMS ) || die "контрольные суммы не сходятся"
"$PGBIN/pg_restore" -l "$OUT/public.dump" > /dev/null || die "public.dump не читается"
"$PGBIN/pg_restore" -l "$OUT/auth_users.dump" > /dev/null || die "auth_users.dump не читается"

# --- 6. пробное восстановление во временную базу на этом компьютере
TMPDB="$(mktemp -d)"; PORT=$((20000 + RANDOM % 20000))
"$PGBIN/initdb" -D "$TMPDB" -A trust -U postgres -E UTF8 --locale=C.UTF-8 >/dev/null
"$PGBIN/pg_ctl" -D "$TMPDB" -o "-p $PORT -k $TMPDB -c listen_addresses=''" -l "$TMPDB/log" -w start >/dev/null
# восстановление — в чистую базу из template0 (без готовой схемы public), иначе «already exists» скрывает реальные ошибки
"$PGBIN/createdb" -h "$TMPDB" -p "$PORT" -U postgres -T template0 restored
L(){ "$PGBIN/psql" -h "$TMPDB" -p "$PORT" -U postgres -d restored -X -At -v ON_ERROR_STOP=1 "$@"; }
L -q <<'SQL'
do $$ begin
  create role anon nologin; create role authenticated nologin; create role service_role nologin bypassrls;
  create role supabase_admin nologin; create role supabase_auth_admin nologin; create role supabase_storage_admin nologin;
  create role authenticator nologin; create role pgbouncer nologin; create role dashboard_user nologin;
exception when duplicate_object then null; end $$;
drop schema if exists public cascade;   -- схема public из template0 уходит: её создаёт сам дамп
create schema if not exists auth; create schema if not exists extensions; create schema if not exists storage;
create schema if not exists cron; create schema if not exists graphql_public; create schema if not exists vault;
grant usage on schema auth, extensions to anon, authenticated, service_role;
create or replace function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
create or replace function auth.jwt() returns jsonb language sql stable as $$ select coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb $$;
create or replace function auth.role() returns text language sql stable as $$ select coalesce(current_setting('request.jwt.claim.role', true), 'anon') $$;
create or replace function auth.email() returns text language sql stable as $$ select current_setting('request.jwt.claim.email', true) $$;
create table if not exists storage.buckets(id text primary key, name text, public boolean default false, owner uuid, created_at timestamptz default now(), updated_at timestamptz default now(), file_size_limit bigint, allowed_mime_types text[], avif_autodetection boolean, owner_id text);
create table if not exists storage.objects(id uuid default gen_random_uuid() primary key, bucket_id text, name text, owner uuid, owner_id text, metadata jsonb, created_at timestamptz default now(), updated_at timestamptz default now(), last_accessed_at timestamptz, path_tokens text[], version text, user_metadata jsonb);
create or replace function storage.foldername(name text) returns text[] language sql immutable as $$ select string_to_array(name, '/') $$;
create or replace function storage.filename(name text) returns text language sql immutable as $$ select (string_to_array(name, '/'))[array_length(string_to_array(name, '/'), 1)] $$;
create table if not exists cron.job(jobid bigserial primary key, jobname text, schedule text, command text);
create or replace function cron.schedule(a text, b text, c text) returns bigint language sql as $$ select 1::bigint $$;
create or replace function cron.unschedule(a text) returns boolean language sql as $$ select true $$;
SQL
R(){ "$PGBIN/pg_restore" -h "$TMPDB" -p "$PORT" -U postgres -d restored --no-owner "$@" 2>&1 | grep -E '^pg_restore: (error|warning)' || true; }
R "$OUT/auth_users.dump" > "$WORK/restore_auth.log"
R "$OUT/public.dump" > "$WORK/restore_public.log"
cat "$WORK/restore_auth.log" "$WORK/restore_public.log" > "$OUT/restore_check.log"
L -c "$COUNT_SQL" > "$WORK/rest_counts.txt"
L -c "$RLS_SQL" > "$WORK/rest_rls.txt"

bad=0
if ! diff -u "$WORK/live_counts.txt" "$WORK/rest_counts.txt" > "$WORK/diff_counts.txt"; then
  bad=1; say "✗ Число строк после восстановления отличается:"; sed -n '3,40p' "$WORK/diff_counts.txt"
fi
if ! diff -u "$WORK/live_rls.txt" "$WORK/rest_rls.txt" > "$WORK/diff_rls.txt"; then
  bad=1; say "✗ RLS после восстановления отличается:"; sed -n '3,40p' "$WORK/diff_rls.txt"
fi
nerr=$(grep -c '^pg_restore: error' "$OUT/restore_check.log" || true)
# ошибки только из-за расширений Supabase (http, pg_cron, pg_net…), которых нет на ноутбуке, не мешают данным — но показываем их
if [ "$nerr" -gt 0 ]; then
  say "Замечания при восстановлении ($nerr), полный список — $OUT/restore_check.log:"; grep '^pg_restore: error' "$OUT/restore_check.log" | sed -E 's/^pg_restore: error: //' | cut -c1-160 | head -8
  if grep '^pg_restore: error' "$OUT/restore_check.log" | grep -viqE 'extension|cron\.|http|pg_net|pgsodium|vault|graphql|supabase_|role .* does not exist'; then bad=1; say "✗ Есть ошибки восстановления, не связанные с расширениями Supabase"; fi
fi
{ echo "server=$SMAJ pg_dump=$DMAJ"; echo "tables=$(wc -l < "$WORK/live_counts.txt")"; echo "restore_errors=$nerr"; echo "result=$([ $bad = 0 ] && echo ok || echo FAIL)"; } > "$OUT/VERIFY.txt"
( cd "$OUT" && sha256sum public.dump auth_users.dump storage_buckets.json storage_objects.json live_counts.txt live_rls.txt > SHA256SUMS )
if [ $bad = 0 ]; then
  chmod 600 "$OUT"/* 2>/dev/null || true
  bad_perm=$(find "$OUT" -maxdepth 1 -type f ! -perm 600 | wc -l); dir_perm=$(stat -c %a "$OUT")
  [ "$bad_perm" = 0 ] && [ "$dir_perm" = 700 ] || { say "✗ права копии не 600/700 — остановлено"; exit 1; }
  say "✓ ВОССТАНОВЛЕНИЕ ПРОВЕРЕНО: все $(wc -l < "$WORK/live_counts.txt") таблиц, число строк и RLS совпадают."
  say "  Храните папку $OUT только у себя: в ней адреса, сообщения и данные входа пользователей."
  exit 0
fi
say "✗ ПРОВЕРКА НЕ ПРОЙДЕНА — миграции не применять. Копия сохранена: $OUT"; exit 1
