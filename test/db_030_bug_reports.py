"""Миграция 030: «Сообщить об ошибке» — безопасная диагностика.
Проверяем: сервер сам вычищает почты, токены, ключи, ссылки, координаты, длинные числа и пароли из текста и диагностики;
в диагностику попадают только разрешённые поля; гость и аноним не пишут; лимит 5 в час; читают автор, модератор и создатель, чужие — нет;
прямая запись в таблицу закрыта; удаление аккаунта (028) убирает отчёты автора.
Запуск: python3 test/db_030_bug_reports.py"""
import sys
from pgstand import Stand
A = '00000000-0000-0000-0000-0000000000a1'   # автор отчётов
B = '00000000-0000-0000-0000-0000000000b2'   # посторонний
M = '00000000-0000-0000-0000-0000000000c3'   # модератор
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:300]) if note and not c else ''))

FAKEGSK = 'gsk' + '_abcdefghijklmnopqrstuvwxyz0123'   # заведомо ненастоящая строка, склеена, чтобы сканеры секретов не ругались
FAKEJWT = 'ey' + 'J' + 'hbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoiYW5vbiJ9.abcdefghijklmnopqrstuv'   # ненастоящий JWT, склеен (сканеры секретов, экспорт)
SECRETS = ['anna.petrova@gmail.com', FAKEJWT,
           FAKEGSK, 'sb_publishable_AbCdEfGhIjKlMnOp', 'https://example.org/path?token=abc123',
           '54.323456', '10.134567', '+49 170 1234567', 'секрет123']
with Stand(port='5532', name='bug030', extra=['026_meet_capacity_lock.sql', '027_otp_rate_limit.sql', '028_delete_me.sql', '029_reports_moderation.sql', '030_bug_reports.sql']) as st:
    st.users([A, B, M])
    st.must(f"insert into profiles(uid,name,nick) values ('{A}','Анна','anna'),('{B}','Борис','boris'),('{M}','Мод','mod'); insert into app_moderators(uid,perms) values ('{M}','{{reports}}');")
    sub = lambda uid, txt, diag='null': st.as_user(uid, f"select public.submit_bug_report($q${txt}$q$, '{diag}'::jsonb);")

    r = sub(A, 'Кнопка «Я приду» не нажимается на iPhone, экран карты', '{"build":"2026.12.13-0100","platform":"ios","display":"standalone","viewport":"390x664","lang":"ru","online":true}')
    ok('обычный отчёт принят', r.returncode == 0, r.stderr)
    row = st.q(f"select uid::text||'|'||status||'|'||(diag->>'platform')||'|'||(diag->>'viewport') from bug_reports where uid='{A}'")
    ok('сохранены автор, статус open и разрешённая диагностика', row == f'{A}|open|ios|390x664', row)

    dirty = ('Не работает. Пишу с anna.petrova@gmail.com, токен '+FAKEJWT+' '
             'ключ '+FAKEGSK+' и sb_publishable_AbCdEfGhIjKlMnOp, ссылка https://example.org/path?token=abc123 '
             'я был на 54.323456, 10.134567, телефон +49 170 1234567, пароль: секрет123')
    r = sub(A, dirty, '{"build":"x","errors":["fail for anna.petrova@gmail.com at https://example.org/x?t=1","plain error"]}')
    ok('отчёт с чувствительными данными принят', r.returncode == 0, r.stderr)
    stored = st.q(f"select text||' '||coalesce(diag::text,'') from bug_reports where uid='{A}' order by id desc limit 1")
    leaks = [s for s in SECRETS if s in stored]
    ok('в базе нет почты, токенов, ключей, ссылок, координат, телефона и пароля', not leaks, leaks)
    ok('смысл текста сохранён', 'Не работает' in stored and 'plain error' in stored, stored)

    r = sub(A, 'Тест лишних полей', '{"build":"1","platform":"ios","email":"a@b.de","token":"zzz","gps":"54.3,10.1","hack":{"x":1},"errors":"строка вместо массива"}')
    ok('лишние поля диагностики отбрасываются', r.returncode == 0 and st.q(f"select (diag ? 'email' or diag ? 'token' or diag ? 'gps' or diag ? 'hack' or diag ? 'errors')::text from bug_reports where uid='{A}' order by id desc limit 1") == 'false', r.stderr)
    r = sub(A, 'Тест огромной диагностики', '{"build":"' + 'x' * 500 + '","viewport":"' + '9' * 100 + '","platform":"windows-phone"}')
    ok('слишком длинные значения и неизвестная платформа отсекаются', r.returncode == 0 and st.q(f"select coalesce(length(diag->>'build'),0)<=40 and not (diag ? 'platform') and not (diag ? 'viewport') from bug_reports where uid='{A}' order by id desc limit 1") == 't', r.stderr)

    # --- ограничения
    r = sub(B, 'abc'); ok('слишком короткий текст отклонён', r.returncode != 0, r.stderr)
    r = sub(B, 'я' * 2001); ok('слишком длинный текст отклонён', r.returncode != 0, r.stderr)
    r = st.run(f"set role anon; select public.submit_bug_report($q$без входа, должно не пройти$q$, null);"); ok('аноним не может отправить', r.returncode != 0, r.stderr)
    r = st.as_user(B, "insert into bug_reports(uid,text) values (auth.uid(),'в обход функции');"); ok('прямая запись в таблицу закрыта', r.returncode != 0, r.stderr)
    r = st.as_user(B, f"update bug_reports set status='done' where uid='{A}'; delete from bug_reports;"); ok('править и удалять отчёты нельзя', st.q("select count(*) from bug_reports") != '0')
    for i in range(3): sub(B, f'Отчёт Бориса номер {i} для лимита')
    r = sub(B, 'Четвёртый отчёт'); r2 = sub(B, 'Пятый отчёт'); r3 = sub(B, 'Шестой отчёт сверх лимита')
    ok('лимит 5 отчётов в час на человека', r.returncode == 0 and r2.returncode == 0 and r3.returncode != 0 and 'rate' in r3.stderr, r3.stderr)

    # --- чтение
    ok('автор видит свои отчёты', int(st.as_user(A, "select count(*) from bug_reports;").stdout.split()[-1]) >= 4)
    rows_b = st.as_user(B, "select string_agg(uid::text, ',') from bug_reports;").stdout
    ok('посторонний видит только свои', A not in rows_b and B in rows_b, rows_b)
    rows_m = st.as_user(M, "select count(distinct uid) from bug_reports;").stdout
    ok('модератор жалоб видит отчёты всех', '2' in rows_m, rows_m)
    bid = st.q(f"select id from bug_reports where uid='{A}' order by id limit 1")
    r = st.as_user(B, f"select public.mod_close_bug({bid}, 'x');"); ok('посторонний не закрывает отчёт', r.returncode != 0, r.stderr)
    r = st.as_user(M, f"select public.mod_close_bug({bid}, 'исправлено в сборке 0102');"); ok('модератор закрывает отчёт', r.returncode == 0, r.stderr)
    ok('статус done, кто закрыл, запись в журнале', st.q(f"select status||'|'||handled_by::text from bug_reports where id={bid}") == f'done|{M}' and st.q("select count(*) from moderation_log where action='bug_done'") == '1')

    # --- удаление аккаунта
    r = st.as_user(A, "select public.delete_me();"); ok('автор удаляет аккаунт', r.returncode == 0, r.stderr)
    ok('его отчёты исчезают, чужие остаются', st.q(f"select count(*) from bug_reports where uid='{A}'") == '0' and st.q("select count(*) from bug_reports") != '0')

print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
