"""Sobranie Quality Gate — запуск всех автотестов одной командой.
  python3 test/run_all.py            — всё (Chromium)
  python3 test/run_all.py --webkit   — плюс мобильная проверка на движке WebKit (как Safari; НЕ замена настоящего iPhone)
  python3 test/run_all.py --quick    — без долгих наборов
Код выхода ≠ 0, если упал хоть один тест. Тесты не отключаются и не пропускаются ради «зелёного» результата."""
import subprocess, sys, os, re, time, glob, shutil
import os as _os; _os.environ['SOB_NO_SRI']='1'  # тесты подменяют библиотеки заглушками: SRI-хеш им не совпадает (продуктовая сборка — с SRI)
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(R, 'test')
args = sys.argv[1:]

def run(name, cmd, timeout=900):
    t = time.time()
    try:
        p = subprocess.run(cmd, cwd=R, capture_output=True, text=True, timeout=timeout)
        out = p.stdout + p.stderr; code = p.returncode
    except subprocess.TimeoutExpired:
        out = 'TIMEOUT'; code = 124
    m = re.findall(r'ИТОГО\s+(\d+)\s*/\s*(\d+)', re.sub(r'\x1b\[[0-9;]*m', '', out))
    ok, total = (int(m[-1][0]), int(m[-1][1])) if m else (0, 0)
    fails = [l.strip() for l in out.splitlines() if l.strip().startswith('✗')]
    crashed = not m or 'Traceback' in out or 'Error:' in out and not m
    good = bool(m) and ok == total and code == 0
    return dict(name=name, ok=ok, total=total, good=good, fails=fails, crashed=crashed and not good, sec=round(time.time() - t), tail=out[-1500:])

def _pg_ok():
    sys.path.insert(0, os.path.join(R, 'test'))
    try:
        import pgenv
        pgenv.pg_bin()
        return True
    except SystemExit:
        return False


if __name__ == '__main__':
    b = subprocess.run([sys.executable, 'build.py'], cwd=R, capture_output=True, text=True)
    print(b.stdout.strip() or b.stderr.strip())
    if b.returncode: sys.exit('Сборка не прошла')
    suites = [('синтаксис всех тестов', [sys.executable, 'test/compile_tests.py']), ('release gate', [sys.executable, 'test/release_gate.py']), ('release gate: самопроверка блокировок', [sys.executable, 'test/release_gate_selftest.py']), ('приватность профилей: чтение только открытых полей', [sys.executable, 'test/profile_read_privacy.py']), ('приватность групп: клиент не запрашивает закрытые данные групп (018)', [sys.executable, 'test/cells_privacy_client.py']), ('server: ihti', ['node', 'test/fn_ihti.test.mjs']), ('ihti eval: лимиты провайдера', ['node', 'test/ihti_eval/provider_selftest.mjs']), ('server: auth-otp (сервер кода, моки)', ['node', 'test/auth_otp.test.mjs'])]
    if shutil.which('node') is None: suites = suites[:1]
    if not _pg_ok():
        # без PostgreSQL наборы БД нельзя пропускать молча: это провал, а не «ИТОГО зелёный»
        suites.append(('db: PostgreSQL не найден (наборы БД не запущены)', [sys.executable, '-c', "print('✗ PostgreSQL не найден: установите postgresql или задайте PGBIN=/путь/к/bin. Наборы БД не запускались.'); raise SystemExit(1)"]))
    if _pg_ok():
        suites.append(('db: правила местоположения (012+013, изолированно)', [sys.executable, 'test/db_location_privacy.py']))
        suites.append(('db: миграция 012', [sys.executable, 'test/db_012_compat.py']))
        suites.append(('db: безопасность и одновременная работа', [sys.executable, 'test/db_security.py']))
        suites.append(('db: резервная копия и проверка восстановления', [sys.executable, 'test/tools_backup_restore.py']))
        suites.append(('db: ограничение чтения profiles (016, черновик, изолированно)', ['env', 'SOB_016=1', sys.executable, 'test/db_security.py']))
        suites.append(('изоляция окружений: во время работы (запросы обрываются)', [sys.executable, 'test/stage_isolation.py']))
        suites.append(('db: видимость и приглашения (017+018+021, изолированно)', ['env', 'SOB_017=1', 'SOB_018=1', 'SOB_021=1', sys.executable, 'test/db_visibility.py']))
        suites.append(('db: откат 021 возвращает политику 018 и повторное применение (изолированно)', [sys.executable, 'test/db_021_rollback.py']))
        suites.append(('безопасность: статические регрессии (eval, фото, Ихти, SRI)', [sys.executable, 'test/security_static.py']))
        suites.append(('изоляция окружений: статика (нет адреса рабочей базы)', [sys.executable, 'test/check_isolation.py']))
        suites.append(('E2E: путь двух пользователей на схеме после 012+013', ['env', 'E2E_012=1', sys.executable, 'test/stage31_e2e_journey.py']))
        suites.append(('безопасность кода входа: статика (секреты не в браузере, клиент зовёт свой сервер)', [sys.executable, 'test/check_auth_otp.py']))
        suites.append(('db: защита кода входа (022, изолированно)', [sys.executable, 'test/db_022_auth_otp.py']))
        suites.append(('db: PRO отдельно от администратора (023, изолированно)', [sys.executable, 'test/db_023_pro.py']))
        suites.append(('db: роли создателя и администратора (изолированно)', [sys.executable, 'test/db_creator_roles.py']))
        suites.append(('db: имя ведущего (020) после применения, изолированно', ['env', 'SOB_020=1', sys.executable, 'test/db_meet_host.py']))
        suites.append(('db: имя ведущего (020) после отката, изолированно', ['env', 'SOB_020=1', 'ROLLBACK=1', sys.executable, 'test/db_meet_host.py']))
        suites.append(('db: отзыв опасных прав API-ролей (024) и откат, изолированно', [sys.executable, 'test/db_024_privileges.py']))
        suites.append(('db: полный план 020–024 вместе, откаты и повторное применение (изолированно)', [sys.executable, 'test/db_plan_all.py']))
        suites.append(('db: постоянный PRO создателя (025), права и откат, изолированно', [sys.executable, 'test/db_025_creator_pro.py']))
        suites.append(('db: миграция 024 на управляемых ролях (supabase_admin), снимок, будущий риск, откат, изолированно', [sys.executable, 'test/db_024_managed_roles.py']))
        suites.append(('db: 024 останавливается на чужой таблице с опасными правами, снимок не создаётся (изолированно)', [sys.executable, 'test/db_024_owner_guard.py']))
        suites.append(('e2e: остановка кластера репетиции (регрессия e2e_backend)', [sys.executable, 'test/e2e_cluster_test.py']))
        suites.append(('сценарий плана: самопроверка применения и остановки (изолированно)', [sys.executable, 'test/apply_plan_local_test.py']))
        suites.append(('сценарий плана: адрес владельца в HTTP-прогоне, --http-only без миграций (регрессия)', [sys.executable, 'test/apply_plan_http_env_test.py']))
        suites.append(('диагностика sobranie-test: офлайн-самопроверка (RPC, риски, отчёт без секретов)', [sys.executable, 'tools/sobranie_test_check.py', '--selftest']))
        suites.append(('db: права записи и чтения API-ролей (001–024), RETURNING по колонкам, HTTP-тест и приложение (изолированно)', [sys.executable, 'test/db_write_grants.py']))
        suites.append(('HTTP-проверка RLS: офлайн-самопроверка (без обращения к сети)', [sys.executable, 'test/rls_http_test.py', '--selftest']))
        suites.append(('storage: резервная копия файлов, проверка SHA-256, восстановление в пустую папку (поддельный Storage API)', [sys.executable, 'test/storage_backup_test.py']))
        suites.append(('db: конкурентная запись на собрание с вместимостью (026, изолированно, регрессия гонки)', [sys.executable, 'test/db_concurrency_test.py']))
        suites.append(('симулятор: детерминизм, виртуальные 30 дней, поиск ошибок и нарушений', ['node', 'test/simulator.test.mjs']))
        suites.append(('симулятор OTP: 20 пользователей на настоящем обработчике, инварианты', ['node', 'test/sim_otp.test.mjs']))
        suites.append(('симулятор: мутационная проверка (внедрённая ошибка обязана обнаруживаться)', ['node', 'test/sim_mutation_check.mjs']))
        suites.append(('db: общий счётчик кодов (027): права, 60 параллельных, очистка, откат (изолированно)', [sys.executable, 'test/db_027_rate_limit.py']))
        suites.append(('db: удаление своего аккаунта delete_me (028): данные, связи, чужой аккаунт, повтор (изолированно)', [sys.executable, 'test/db_028_delete_me.py']))
        suites.append(('публичные страницы: политика, соглашение, правила, удаление аккаунта (требования Google Play)', [sys.executable, 'test/legal_pages.py']))
        suites.append(('сервис-воркер: статичные страницы не портят кэш приложения (регрессия)', ['node', 'test/sw_static_pages.test.mjs']))
        suites.append(('db: жалобы, решения модератора, журнал, ограничение, связь с удалением аккаунта (029, изолированно)', [sys.executable, 'test/db_029_moderation.py']))
        suites.append(('db: «Сообщить об ошибке» — очистка данных, лимиты, права (030, изолированно)', [sys.executable, 'test/db_030_bug_reports.py']))
        suites.append(('db: блокировки на сервере, бан по почте, очередь удаления файлов (031, изолированно)', [sys.executable, 'test/db_031_blocks_bans_purge.py']))
        suites.append(('db: возраст 16+, согласие на религиозные данные и отзыв, экспорт данных (032, изолированно)', [sys.executable, 'test/db_032_consents_export.py']))
        suites.append(('клиент: возраст 16+, согласие и отзыв, экспорт данных (моки сервера)', [sys.executable, 'test/stage_privacy.py']))
        suites.append(('db: Web Push — подписки, очередь без текста, права, лимиты (033, изолированно)', [sys.executable, 'test/db_033_push.py']))
        suites.append(('server: push-send (подпись VAPID, пустое сообщение, чужие адреса, ответы служб; моки)', ['node', 'test/fn_push_send.test.mjs']))
        suites.append(('сервис-воркер: push показывает только «Есть новости», клик открывает приложение', ['node', 'test/sw_push.test.mjs']))
        suites.append(('клиент: Web Push — добровольное включение, выключение, выход, iPhone, нет ключа (моки)', [sys.executable, 'test/stage_push.py']))
        suites.append(('ссылка «Исходный код»: скрыта без адреса, безопасна с адресом, мусор отклоняется', [sys.executable, 'test/source_link.py']))
        suites.append(('открытые компоненты: пути и команды из COMPONENTS.md существуют', [sys.executable, 'test/components_check.py']))
        suites.append(('независимый поиск секретов в публичной копии (дерево + история)', [sys.executable, 'test/secret_scan_extra_test.py']))
        suites.append(('лицензия открытой копии: LICENSE AGPL-3.0 без правок, NOTICE, уведомления сторонних, нет следов приватного репозитория', [sys.executable, 'test/license_check.py']))
        suites.append(('демо на вымышленных данных: входит само, ни одного запроса к базе, нет адресов и ключей', [sys.executable, 'test/demo_build.py']))
        suites.append(('db: цепочка миграций 026→033: порядок, откат в обратном порядке, повтор (изолированно)', [sys.executable, 'test/db_chain_026_033.py']))
        suites.append(('db: обход ограничений прямыми запросами (повышение прав, подмена автора, бан, почта, служебные функции)', [sys.executable, 'test/db_bypass_direct_api.py']))
        suites.append(('скрипт реальной проверки sobranie-test: самопроверка на поддельном сервере (охранные отказы, дырявый сервер ловится)', [sys.executable, 'test/realcheck_selftest.py']))
        suites.append(('server: purge-storage (очередь удаления файлов, моки)', ['node', 'test/fn_purge_storage.test.mjs']))
        suites.append(('клиент: удаление аккаунта и файлов — повторы, остаток, принудительное удаление (мок)', [sys.executable, 'test/stage_delete_files.py']))
        suites.append(('db: демо-данные для проверяющих Google Play — защиты и повторяемость (изолированно)', [sys.executable, 'test/db_reviewer_seed.py']))
        suites.append(('клиент: жалобы, блокировка, панель решений модератора (мок сервера)', [sys.executable, 'test/stage_report_block.py']))
        suites.append(('db: все пути подтверждения участия и вместимость (026, изолированно)', [sys.executable, 'test/db_capacity_paths_test.py']))
        suites.append(('сценарий применения одной миграции к sobranie-test: самопроверка', [sys.executable, 'test/apply_migration_test.py']))
        suites.append(('повторы собраний: часовые пояса и переход времени (5 поясов телефона)', ['node', 'test/recurrence_tz.test.mjs']))
        suites.append(('симулятор «Жизнь»: 20 жителей на настоящей схеме базы, повтор, мутация без 026', [sys.executable, 'test/sim_life_db.py']))
        suites.append(('письмо с кодом: разбор MIME (тема, кодировка, заголовки, RFC 5322)', [sys.executable, 'test/mail_mime_test.py']))
        suites.append(('карта: атрибуция стороннего источника не выполняет код (MapLibre 4.7.1, GHSA-jrc7-96c5-q579)', [sys.executable, 'test/map_attrib_xss.py']))
        suites.append(('бюджет веса скриптов (порог Lighthouse): статика', [sys.executable, 'test/bundle_budget.py']))
        suites.append(('симулятор «Жизнь»: 100 жителей, 3 виртуальных дня (только изолированная локальная база)', [sys.executable, 'test/sim_life_100.py']))
        suites.append(('интерфейс Astra: переключатель, откат, панель, шторка пальцем, размытие, тёмная тема, снимки «было / стало»', [sys.executable, 'test/ui_astra.py']))
        suites.append(('карта: 2D на MapLibre 6.20 (из vendor), маршрут, GPS, группы меток, атрибуция, тёмная тема, откат на 4.7.1', [sys.executable, 'test/map_v6_flat.py']))
    long = {'stage4.py', 'stage5.py', 'stage7.py'}
    for f in sorted(glob.glob(os.path.join(T, 'stage*.py')), key=lambda x: [int(n) if n.isdigit() else n for n in re.split(r'(\d+)', os.path.basename(x))]):
        if '--quick' in args and os.path.basename(f) in long: continue
        suites.append((os.path.basename(f)[:-3], [sys.executable, f]))
    suites.append(('mobile_qa (chromium)', [sys.executable, 'test/mobile_qa.py']))
    if '--webkit' in args:
        suites.append(('mobile_qa (webkit)', [sys.executable, 'test/mobile_qa.py', '--webkit']))
    if '--dry' in sys.argv:   # только список наборов (проверка самого запускателя, регрессия 02.12.2026)
        print('\n'.join(n for n, _ in suites)); print(f'ИТОГО наборов в списке: {len(suites)}'); sys.exit(0)
    res = []
    for name, cmd in suites:
        r = run(name, cmd); res.append(r)
        mark = '✓' if r['good'] else '✗'
        print(f"{mark} {name}: {r['ok']}/{r['total']} ({r['sec']} с)")
        for x in r['fails'][:10]: print('    ', x)
        if not r['good'] and not r['fails']: print('     ', r['tail'][-600:].replace('\n', '\n      '))
    bad = [r for r in res if not r['good']]
    print(f"\nИТОГО наборов: {len(res) - len(bad)} / {len(res)} без ошибок")
    # Quality Center: результат прогона в JSON + история, затем страница dist/quality/index.html
    try:
        import json, datetime
        qd = os.path.join(T, '.quality'); os.makedirs(qd, exist_ok=True)
        commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R, capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=R, capture_output=True, text=True).stdout.strip())
        run_rec = {'finished': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'commit': commit, 'dirty': dirty,
                   'args': args, 'webkit': '--webkit' in args,
                   'suites': [{k: r[k] for k in ('name', 'ok', 'total', 'good', 'sec')} | {'fails': r['fails'][:10]} for r in res]}
        json.dump(run_rec, open(os.path.join(qd, 'last.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        with open(os.path.join(qd, 'history.jsonl'), 'a', encoding='utf-8') as h:
            h.write(json.dumps({'finished': run_rec['finished'], 'commit': commit, 'good': len(res) - len(bad), 'total': len(res),
                                'checks_ok': sum(r['ok'] for r in res), 'checks': sum(r['total'] for r in res)}, ensure_ascii=False) + '\n')
        q = subprocess.run([sys.executable, os.path.join(R, 'tools', 'quality_center.py')], cwd=R, capture_output=True, text=True)
        print((q.stdout or q.stderr).strip().splitlines()[-1] if (q.stdout or q.stderr).strip() else 'Quality Center: нет вывода')
    except Exception as e:   # отчёт не должен менять итог прогона
        print('Quality Center не построен:', type(e).__name__, e)
    sys.exit(1 if bad else 0)
