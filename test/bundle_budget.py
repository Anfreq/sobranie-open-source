"""Бюджет веса скриптов (тот же порог, что у Lighthouse в lighthouserc.json): без сети и без Lighthouse.
Считает все .js в корне dist/web и скрипты из vendor, которые подключает index.html. Сборку делает run_all (build.py).
Запуск: python3 build.py && python3 test/bundle_budget.py"""
import glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.join(ROOT, 'dist', 'web')
limit = json.load(open(os.path.join(ROOT, 'lighthouserc.json'), encoding='utf-8'))['ci']['assert']['assertions']['resource-summary:script:size'][1]['maxNumericValue']
idx = open(os.path.join(W, 'index.html'), encoding='utf-8').read()
files = {os.path.basename(f): os.path.getsize(f) for f in glob.glob(os.path.join(W, '*.js')) if os.path.basename(f) != 'sw.js'}
for src in re.findall(r'src="(vendor/[^"]+\.js)"', idx):
    files[src] = os.path.getsize(os.path.join(W, src))
total = sum(files.values())
ok = total <= limit
print(('✓ ' if ok else '✗ ') + f'вес скриптов {total:,} байт ≤ порога {limit:,} ({100 * total / limit:.0f}%)'.replace(',', ' '))
for k, v in sorted(files.items(), key=lambda x: -x[1])[:6]: print(f'    {k}: {v:,}'.replace(',', ' '))
print(f'ИТОГО {int(ok)} / 1'); sys.exit(0 if ok else 1)
