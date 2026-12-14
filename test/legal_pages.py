"""Публичные страницы (политика, соглашение, правила, удаление аккаунта) — требования Google Play: https-страница, не PDF, без входа,
ссылки из приложения. Проверяем: файлы собираются в dist/web, валидная разметка, lang/viewport, нет скриптов и сторонних ресурсов,
внутренние ссылки ведут на существующие страницы, в тексте названы все реальные обработчики данных и путь удаления в приложении,
в приложении есть ссылки на страницы (вход и настройки). Незаполненные поля владельца ([[...]]) сообщаются честно, но не валят сборку.
Запуск: python3 test/legal_pages.py"""
import os, re, sys
from html.parser import HTMLParser
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'src', 'public'); WEB = os.path.join(ROOT, 'dist', 'web')
PAGES = ['privacy', 'terms', 'rules', 'delete-account']
res = []
def ok(k, c, note=''):
    res.append(bool(c)); print(('✓ ' if c else '✗ ') + k + ((' — ' + str(note)[:240]) if note and not c else ''))
class P(HTMLParser):
    def __init__(s): super().__init__(); s.tags = []; s.links = []; s.attrs = {}; s.ext = []
    def handle_starttag(s, t, a):
        a = dict(a); s.tags.append(t)
        if t == 'a' and a.get('href'): s.links.append(a['href'])
        if t in ('script', 'link', 'img', 'iframe') and (a.get('src') or a.get('href')) and re.match(r'https?:', a.get('src') or a.get('href') or ''): s.ext.append(a.get('src') or a.get('href'))
        if t == 'html': s.attrs['lang'] = a.get('lang')
        if t == 'meta' and a.get('name') == 'viewport': s.attrs['vp'] = True
for n in PAGES:
    f = os.path.join(PUB, n + '.html')
    ok(f'{n}: файл есть', os.path.exists(f))
    if not os.path.exists(f): continue
    h = open(f, encoding='utf-8').read(); p = P(); p.feed(h)
    ok(f'{n}: lang=ru, viewport, h1, title', p.attrs.get('lang') == 'ru' and p.attrs.get('vp') and 'h1' in p.tags and '<title>' in h)
    ok(f'{n}: без скриптов и внешних ресурсов', 'script' not in p.tags and not p.ext, p.ext)
    bad = [l for l in p.links if l.startswith('/') and l != '/' and not os.path.exists(os.path.join(PUB, l.lstrip('/')))]
    ok(f'{n}: внутренние ссылки существуют', not bad, bad)
    ok(f'{n}: в тексте нет секретов и адресов рабочей базы', not re.search(r'eyJ[A-Za-z0-9_-]{20,}|service_role|zyxwvutsrqponmlkjihg|abcdefghijklmnopqrst|gsk_', h))
    if os.path.isdir(WEB): ok(f'{n}: попадает в сборку dist/web', os.path.exists(os.path.join(WEB, n + '.html')))
pr = open(os.path.join(PUB, 'privacy.html'), encoding='utf-8').read()
for w in ('Supabase', 'Netlify', 'Groq', 'OpenFreeMap', 'Nominatim', 'OSRM', 'Photon'):
    ok(f'privacy: назван обработчик {w}', w in pr)
ok('privacy: есть ссылка на удаление и срок/условия хранения', 'delete-account.html' in pr and 'Как долго' in pr)
da = open(os.path.join(PUB, 'delete-account.html'), encoding='utf-8').read()
app = open(os.path.join(ROOT, 'src', 'app.js'), encoding='utf-8').read()
ok('удаление: путь в тексте совпадает с приложением (Настройки → «Удалить аккаунт», слово УДАЛИТЬ)',
   'Удалить аккаунт' in da and 'УДАЛИТЬ' in da and 'id="delacc"' in app and "'УДАЛИТЬ'" in app)
ok('приложение: ссылки на страницы в настройках и при регистрации', all(x in app for x in ('href="privacy.html"', 'href="terms.html"', 'href="rules.html"', 'id="aterms"', 'id="legal"')))
ok('сервис-воркер не подменяет index.html статичными страницами', 'index.html\\/' in open(os.path.join(PUB, 'sw.js'), encoding='utf-8').read() or 'index\\.html$' in open(os.path.join(PUB, 'sw.js'), encoding='utf-8').read())
# --- возраст 16+, явное согласие на религиозные данные (отзыв), экспорт (решение владельца 14.12.2026; GDPR ст. 8, 9, 15, 20)
tm = open(os.path.join(PUB, 'terms.html'), encoding='utf-8').read()
ok('возраст: политика и соглашение — 16 лет, без прежних «13 лет»', '16 лет' in pr and '16 лет' in tm and '13 лет' not in pr and '13 лет' not in tm)
ok('согласие: политика называет религиозные убеждения, явное согласие, отдельную отметку, отзыв в любой момент', all(w in pr for w in ('религиозные убеждения', 'явного согласия', 'отдельная отметка', 'Отозвать согласие можно в любой момент')))
ok('экспорт: политика называет скачивание данных и путь в приложении', 'скачать все свои данные' in pr and 'Согласия и мои данные' in pr)
ok('приложение: на регистрации две отдельные отметки (возраст, согласие), в профиле раздел «Согласия и мои данные»',
   'id="aage"' in app and 'id="arel"' in app and 'id="privbtn"' in app and 'Согласия и мои данные' in app)
ok('регистрация: без отметки возраста не начинается (проверка в doRegister до отправки письма)', app.index("$('#aage').checked") < app.index("otpApi('signup/start'"))
ok('push: политика описывает добровольное включение, что хранится, «без текста», отзыв и выход', 'Уведомления на телефон (по желанию)' in pr and 'текста в нём нет' in pr and 'не включишь' in pr and 'выйдешь из аккаунта' in pr and 'ст. 6(1)(a)' in pr)
todo = sorted({m for n in PAGES for m in re.findall(r'class="todo">\[(.+?)\]', open(os.path.join(PUB, n + '.html'), encoding='utf-8').read())})
print(f'ℹ незаполнено владельцем: {len(todo)} — ' + '; '.join(todo) if todo else 'ℹ все поля владельца заполнены')
print(f'\nИТОГО {sum(res)} / {len(res)}'); sys.exit(0 if all(res) else 1)
