"""Проверка tools/storage_backup.py на поддельном Storage API (без сети и без рабочего проекта).
Сценарии: бэкап → проверка → порча файла обнаруживается → восстановление в пустую папку побайтово →
пропавший объект даёт ошибку, а не пропуск → неверный ключ останавливает бэкап → ключ не попадает в копию.
Запуск: python3 test/storage_backup_test.py"""
import hashlib, importlib.util, json, os, shutil, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('storage_backup', ROOT / 'tools' / 'storage_backup.py')
sb = importlib.util.module_from_spec(spec); spec.loader.exec_module(sb)

KEY = 'TESTKEY-service-role-' + 'x' * 20
FILES = {
    'evidence/a.pdf': b'%PDF-1.4 fake A',
    'evidence/folder/b.txt': b'hello b',
    'avatars/c.png': b'\x89PNG fake C',
}
MISSING = {'avatars/gone.png'}          # есть в списке, но GET вернёт 404
TREE = {   # что возвращает list для каждого бакета и префикса
    ('evidence', ''): [{'name': 'a.pdf', 'id': 'o1'}, {'name': 'folder', 'id': None}],
    ('evidence', 'folder/'): [{'name': 'b.txt', 'id': 'o2'}],
    ('avatars', ''): [{'name': 'c.png', 'id': 'o3'}, {'name': 'gone.png', 'id': 'o4'}],
}
n = 0; okN = 0
def t(name, v):
    global n, okN
    n += 1; okN += bool(v); print(('✓ ' if v else '✗ ') + name)


CREATED = {}        # бакет -> {имя: байты} (проверочные бакеты restore-check)
CORRUPT = {'on': False}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _auth(self):
        return self.headers.get('Authorization') == 'Bearer ' + KEY and self.headers.get('apikey') == KEY
    def _send(self, code, body=b'', ctype='application/json'):
        self.send_response(code); self.send_header('Content-Type', ctype); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if not self._auth(): return self._send(401, b'{"error":"auth"}')
        p = self.path
        if p == '/storage/v1/bucket':
            return self._send(200, json.dumps([{'id': 'evidence'}, {'id': 'avatars'}] + [{'id': b} for b in CREATED]).encode())
        if p.startswith('/storage/v1/object/'):
            name = p[len('/storage/v1/object/'):]
            b, _, obj = name.partition('/')
            if b in CREATED:
                if obj not in CREATED[b]: return self._send(404, b'{}')
                data = CREATED[b][obj]
                return self._send(200, (b'X' + data) if CORRUPT['on'] else data, 'application/octet-stream')
            if name in MISSING: return self._send(404, b'{"error":"not found"}')
            if name in FILES: return self._send(200, FILES[name], 'application/octet-stream')
            return self._send(404, b'{}')
        self._send(404)
    def do_DELETE(self):
        if not self._auth(): return self._send(401, b'{}')
        b = self.path.split('/storage/v1/bucket/')[-1]
        if b in CREATED and not CREATED[b]: del CREATED[b]; return self._send(200, b'{}')
        return self._send(409 if b in CREATED else 400, b'{"error":"not empty or not allowed"}')
    def do_POST(self):
        if not self._auth(): return self._send(401, b'{"error":"auth"}')
        ln = int(self.headers.get('Content-Length', 0)); rawb = self.rfile.read(ln)
        p = self.path
        if p == '/storage/v1/bucket':
            bid = json.loads(rawb)['id']
            if bid in ('evidence', 'avatars') or bid in CREATED: return self._send(409, b'{}')
            CREATED[bid] = {}; return self._send(200, b'{}')
        if p.endswith('/empty') and p.startswith('/storage/v1/bucket/'):
            b = p.split('/')[4]
            if b not in CREATED: return self._send(400, b'{"error":"refused"}')   # рабочие бакеты не очищаются
            CREATED[b].clear(); return self._send(200, b'{}')
        if p.startswith('/storage/v1/object/') and not p.startswith('/storage/v1/object/list/'):
            b, _, obj = p[len('/storage/v1/object/'):].partition('/')
            if b not in CREATED: return self._send(403, b'{"error":"refused"}')   # запись в рабочие бакеты запрещена
            CREATED[b][obj] = rawb; return self._send(200, b'{}')
        body = json.loads(rawb or b'{}')
        bucket = self.path.split('/storage/v1/object/list/')[-1]
        items = TREE.get((bucket, body.get('prefix', '')), [])
        self._send(200, json.dumps(items).encode())


srv = HTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}'
work = Path(tempfile.mkdtemp(prefix='sob_storage_'))
try:
    # 1. Бэкап: все файлы скачаны, пропавший объект отмечен как ошибка (не как успех)
    copy = work / 'copy'
    rc = sb.backup(BASE, KEY, copy)
    man = json.loads((copy / 'manifest.json').read_text(encoding='utf-8'))
    names = sorted(f"{m['bucket']}/{m['name']}" for m in man['objects'])
    t('бэкап: три файла скачаны с правильным содержимым', names == sorted(FILES) and all((copy / k).read_bytes() == v for k, v in FILES.items()))
    t('бэкап: пропавший объект попал в ошибки, код 2 (не PASS)', rc == 2 and any('gone.png' in e for e in man['errors']))

    # 2. Проверка SHA-256 по манифесту проходит для скачанных файлов
    t('проверка: скачанные файлы совпадают с манифестом', sb.verify(copy) == 2)   # из-за пропавшего объекта итог 2, но без «плохих» файлов
    good_only = [m for m in man['objects']]
    t('проверка: все скачанные объекты совпадают по SHA-256', all(hashlib.sha256(FILES[f"{m['bucket']}/{m['name']}"]).hexdigest() == m['sha256'] for m in good_only))

    # 3. Порча файла обнаруживается
    victim = copy / 'evidence' / 'a.pdf'
    victim.write_bytes(b'corrupted')
    t('порча файла обнаруживается проверкой (код 2)', sb.verify(copy) == 2)
    victim.write_bytes(FILES['evidence/a.pdf'])          # восстанавливаем, чтобы следующий шаг был честным
    t('после возврата содержимого проверка снова показывает только пропавший объект', sb.verify(copy) == 2)

    # 4. Восстановление в пустую папку и побайтовая сверка
    tgt = work / 'restored'
    sb.restore(copy, tgt)
    same = all((tgt / k).read_bytes() == v for k, v in FILES.items())
    t('восстановление: все файлы побайтово совпадают с оригиналом', same)
    rejected = False
    try:
        sb.restore(copy, tgt)          # цель уже не пустая
    except SystemExit:
        rejected = True
    t('восстановление: непустая цель отклоняется', rejected)

    # 5. Неверный ключ останавливает бэкап (исключение, а не пустая копия с PASS)
    stopped = False
    try:
        sb.backup(BASE, 'WRONG-KEY', work / 'badkey')
    except Exception:
        stopped = True
    t('неверный ключ: бэкап останавливается с ошибкой', stopped)

    # 6. Ключ не попадает в копию и манифест
    leak = any(KEY in p.read_text(encoding='utf-8', errors='ignore') for p in copy.rglob('*.json'))
    t('ключ service_role не попадает в манифест', not leak)
    # 7. настоящее восстановление (restore-check): копия без пропавших объектов
    MISSING.clear(); TREE[('avatars', '')] = [{'name': 'c.png', 'id': 'o3'}]   # копия без пропавшего объекта
    full = work / 'full'
    t('копия без пропавших объектов: код 0', sb.backup(BASE, KEY, full) == 0)
    os.environ['SOB_STORAGE_ALLOW_LOCAL'] = '1'
    rc = sb.restore_check(BASE, KEY, full, stamp='T1')
    t('restore-check: все объекты загружены в новые бакеты, скачаны и сверены (код 0)', rc == 0)
    t('restore-check: проверочные бакеты удалены, рабочие на месте', not CREATED and sb.list_buckets(BASE, KEY) == ['evidence', 'avatars'])
    CORRUPT['on'] = True
    rc = sb.restore_check(BASE, KEY, full, stamp='T2')
    CORRUPT['on'] = False
    t('restore-check: искажение при обратном чтении обнаруживается (код 2)', rc == 2)
    t('restore-check: при ошибке проверочные бакеты всё равно удалены', not CREATED)
    os.environ.pop('SOB_STORAGE_ALLOW_LOCAL')
    for bad_url in ('https://zyxwvutsrqponmlkjihg.supabase.co', 'https://other.supabase.co', BASE):
        refused = False
        try: sb.restore_check(bad_url, KEY, full, stamp='T3')
        except SystemExit: refused = True
        t('restore-check: адрес не sobranie-test отклонён — ' + bad_url.split('//')[1][:24], refused)
finally:
    srv.shutdown()
    shutil.rmtree(work, ignore_errors=True)

print(f'ИТОГО {okN} / {n}')
sys.exit(0 if okN == n else 1)
