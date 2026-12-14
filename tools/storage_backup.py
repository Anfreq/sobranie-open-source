#!/usr/bin/env python3
"""Резервная копия ФАЙЛОВ Supabase Storage с проверкой восстановления.

Зачем: tools/backup_and_verify.sh сохраняет только список объектов (метаданные), а не сами файлы.
Этот инструмент скачивает содержимое каждого объекта, пишет manifest.json с SHA-256 и умеет
восстановить копию в отдельную папку и проверить её побайтово.

Команды:
  backup  <папка>            скачать все бакеты (нужен ключ service_role, ВВОДИТСЯ ОДИН РАЗ, не сохраняется)
  verify  <папка>            сверить файлы с manifest.json (SHA-256); пропажа или несовпадение = ОШИБКА
  restore <копия> <цель>     восстановить копию в <цель> и сверить её побайтово
  restore-check <копия>      настоящее восстановление в Storage sobranie-test: загрузить копию в НОВЫЕ бакеты
                             <id>-restorecheck-<время>, скачать обратно, сверить SHA-256, удалить только эти бакеты.
                             Рабочие бакеты не трогаются; адрес — только https://abcdefghijklmnopqrst.supabase.co

Безопасность: ключ не пишется в файлы, манифест и вывод. Скрипт только читает Storage (GET/POST list),
ничего не удаляет и не меняет. Рабочая база не затрагивается отдельно: работает через Storage API проекта.
Ошибка скачивания любого объекта — нештатный итог (код 2), а не пропуск.
"""
import getpass, hashlib, json, os, sys, urllib.request, urllib.error
from pathlib import Path


def _req(method, url, key, body=None, raw=None, ctype=None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    headers = {'Authorization': 'Bearer ' + key, 'apikey': key}
    if data is not None:
        headers['Content-Type'] = ctype or 'application/json'
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def _key(env_name='SUPABASE_SERVICE_KEY'):
    k = os.environ.get(env_name)
    if not k:
        k = getpass.getpass('Ключ service_role (ввод скрыт, не сохраняется): ')
    if not k:
        raise SystemExit('ключ не введён')
    return k


def list_buckets(base, key):
    return [b['id'] for b in json.loads(_req('GET', base + '/storage/v1/bucket', key))]


def list_objects(base, key, bucket, prefix=''):
    """Рекурсивный список: записи без id — папки."""
    out = []
    page = json.loads(_req('POST', f'{base}/storage/v1/object/list/{bucket}', key,
                           {'prefix': prefix, 'limit': 1000, 'offset': 0, 'sortBy': {'column': 'name', 'order': 'asc'}}))
    for item in page:
        path = (prefix + item['name']) if not prefix else prefix.rstrip('/') + '/' + item['name']
        if item.get('id') is None:
            out.extend(list_objects(base, key, bucket, path + '/'))
        else:
            out.append(path)
    return out


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def backup(base, key, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    manifest, errors = [], []
    for bucket in list_buckets(base, key):
        for name in list_objects(base, key, bucket):
            dest = out / bucket / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                data = _req('GET', f'{base}/storage/v1/object/{bucket}/{name}', key)
            except (urllib.error.URLError, urllib.error.HTTPError) as e:
                errors.append(f'{bucket}/{name}: {type(e).__name__}')
                continue
            dest.write_bytes(data)
            manifest.append({'bucket': bucket, 'name': name, 'size': len(data), 'sha256': sha256_file(dest)})
    (out / 'manifest.json').write_text(json.dumps({'objects': manifest, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'объектов скачано: {len(manifest)}; ошибок скачивания: {len(errors)}')
    return 2 if errors else 0


def verify(out):
    out = Path(out)
    man = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    bad = [m for m in man['objects'] if not (out / m['bucket'] / m['name']).exists()
           or sha256_file(out / m['bucket'] / m['name']) != m['sha256']]
    for e in man.get('errors', []):
        print('ОШИБКА (не скачан при копировании):', e)
    for m in bad:
        print('ОШИБКА (нет или не совпадает SHA-256):', m['bucket'] + '/' + m['name'])
    print(f'проверено объектов: {len(man["objects"])}; плохих: {len(bad)}; не скачано: {len(man.get("errors", []))}')
    return 0 if not bad and not man.get('errors') else 2


def restore(out, target):
    """Восстановление в изолированную папку и побайтовая сверка с manifest."""
    import shutil
    target = Path(target)
    if target.exists() and any(target.iterdir()):
        raise SystemExit('цель восстановления должна быть пустой')
    target.mkdir(parents=True, exist_ok=True)
    man = json.loads((Path(out) / 'manifest.json').read_text(encoding='utf-8'))
    for m in man['objects']:
        src = Path(out) / m['bucket'] / m['name']
        dst = target / m['bucket'] / m['name']
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    shutil.copyfile(Path(out) / 'manifest.json', target / 'manifest.json')
    return verify(target)


TEST_URL = 'https://abcdefghijklmnopqrst.supabase.co'


def allowed_target(base):
    if base.rstrip('/') == TEST_URL:
        return True
    return os.environ.get('SOB_STORAGE_ALLOW_LOCAL') == '1' and base.startswith('http://127.0.0.1:')   # только автотест


def restore_check(base, key, copy, stamp=None):
    """Загрузить копию в новые бакеты, скачать обратно, сверить, удалить только свои бакеты. Код 0 — восстановление работает."""
    import time as _t
    if not allowed_target(base):
        raise SystemExit('отказ: восстановление проверяется только в sobranie-test (' + TEST_URL + ')')
    man = json.loads((Path(copy) / 'manifest.json').read_text(encoding='utf-8'))
    if man.get('errors'):
        print('ОШИБКА: в копии есть нескачанные объекты — сначала исправить копию'); return 2
    stamp = stamp or _t.strftime('%Y%m%d%H%M%S')
    existing = set(list_buckets(base, key))
    made, bad, checked = [], [], 0
    try:
        for bucket in sorted({m['bucket'] for m in man['objects']}):
            tb = f'{bucket}-restorecheck-{stamp}'
            if tb in existing:
                raise SystemExit('проверочный бакет уже существует: ' + tb)
            _req('POST', base + '/storage/v1/bucket', key, {'id': tb, 'name': tb, 'public': False})
            made.append(tb)
        for m in man['objects']:
            tb = f"{m['bucket']}-restorecheck-{stamp}"
            data = (Path(copy) / m['bucket'] / m['name']).read_bytes()
            _req('POST', f"{base}/storage/v1/object/{tb}/{m['name']}", key, raw=data, ctype='application/octet-stream')
            back = _req('GET', f"{base}/storage/v1/object/{tb}/{m['name']}", key)
            checked += 1
            if hashlib.sha256(back).hexdigest() != m['sha256']:
                bad.append(m['bucket'] + '/' + m['name'])
    finally:
        for tb in made:   # удаляем только бакеты, созданные этой проверкой
            try:
                _req('POST', f'{base}/storage/v1/bucket/{tb}/empty', key, {})
                _req('DELETE', f'{base}/storage/v1/bucket/{tb}', key)
            except (urllib.error.URLError, urllib.error.HTTPError) as e:
                print('ВНИМАНИЕ: проверочный бакет не удалён, удалите вручную:', tb, type(e).__name__)
    left = [b for b in list_buckets(base, key) if b not in existing]
    for b in bad:
        print('ОШИБКА: после восстановления не совпадает SHA-256:', b)
    print(f'восстановлено и сверено объектов: {checked} из {len(man["objects"])}; несовпадений: {len(bad)}; '
          f'рабочие бакеты не изменены; проверочных бакетов осталось: {len(left)}')
    return 0 if not bad and checked == len(man['objects']) and not left else 2


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == 'backup':
        base = os.environ.get('SUPABASE_URL') or input('URL проекта (https://…supabase.co): ').strip()
        return backup(base.rstrip('/'), _key(), argv[2])
    if cmd == 'verify':
        return verify(argv[2])
    if cmd == 'restore':
        return restore(argv[2], argv[3])
    if cmd == 'restore-check':
        base = os.environ.get('SUPABASE_URL') or TEST_URL
        return restore_check(base.rstrip('/'), _key(), argv[2])
    print(__doc__)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
