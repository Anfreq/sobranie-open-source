"""Импорт Синодального перевода (1876, общественное достояние) из текстового файла Антона
в src/public/bible/: index.json (книги, главы) и NN.json по книге ({"c":[[стих1, стих2, …], …]}).
Текст не меняется: только раскладывается по книгам/главам/стихам. Проверки — test/bible_data.py.
Запуск: python3 tools/bible_import.py "<путь к Библия_Синодальный_перевод.txt>"
"""
import html, json, os, re, sys
NAMES = {'genesis':'Бытие','exodus':'Исход','leviticus':'Левит','numbers':'Числа','deuteronomy':'Второзаконие','joshua':'Иисус Навин',
 'judges':'Книга Судей','ruth':'Руфь','1samuel':'1-я Царств','2samuel':'2-я Царств','1kings':'3-я Царств','2kings':'4-я Царств',
 '1chronicles':'1-я Паралипоменон','2chronicles':'2-я Паралипоменон','ezra':'Ездра','nehemiah':'Неемия','esther':'Есфирь','job':'Иов',
 'psalms':'Псалтирь','proverbs':'Притчи','ecclesiastes':'Екклесиаст','songofsolomon':'Песнь песней','isaiah':'Исаия','jeremiah':'Иеремия',
 'lamentations':'Плач Иеремии','ezekiel':'Иезекииль','daniel':'Даниил','hosea':'Осия','joel':'Иоиль','amos':'Амос','obadiah':'Авдий',
 'jonah':'Иона','micah':'Михей','nahum':'Наум','habakkuk':'Аввакум','zephaniah':'Софония','haggai':'Аггей','zechariah':'Захария',
 'malachi':'Малахия','matthew':'От Матфея','mark':'От Марка','luke':'От Луки','john':'От Иоанна','acts':'Деяния','james':'Иакова',
 '1peter':'1-е Петра','2peter':'2-е Петра','1john':'1-е Иоанна','2john':'2-е Иоанна','3john':'3-е Иоанна','jude':'Иуды','romans':'Римлянам',
 '1corinthians':'1-е Коринфянам','2corinthians':'2-е Коринфянам','galatians':'Галатам','ephesians':'Ефесянам','philippians':'Филиппийцам',
 'colossians':'Колоссянам','1thessalonians':'1-е Фессалоникийцам','2thessalonians':'2-е Фессалоникийцам','1timothy':'1-е Тимофею',
 '2timothy':'2-е Тимофею','titus':'Титу','philemon':'Филимону','hebrews':'Евреям','revelation':'Откровение'}
AB = {'genesis':'Быт','exodus':'Исх','leviticus':'Лев','numbers':'Чис','deuteronomy':'Втор','joshua':'Нав','judges':'Суд','ruth':'Руф',
 '1samuel':'1Цар','2samuel':'2Цар','1kings':'3Цар','2kings':'4Цар','1chronicles':'1Пар','2chronicles':'2Пар','ezra':'Езд','nehemiah':'Неем',
 'esther':'Есф','job':'Иов','psalms':'Пс','proverbs':'Притч','ecclesiastes':'Еккл','songofsolomon':'Песн','isaiah':'Ис','jeremiah':'Иер',
 'lamentations':'Плач','ezekiel':'Иез','daniel':'Дан','hosea':'Ос','joel':'Иоил','amos':'Ам','obadiah':'Авд','jonah':'Ион','micah':'Мих',
 'nahum':'Наум','habakkuk':'Авв','zephaniah':'Соф','haggai':'Агг','zechariah':'Зах','malachi':'Мал','matthew':'Мф','mark':'Мк','luke':'Лк',
 'john':'Ин','acts':'Деян','james':'Иак','1peter':'1Пет','2peter':'2Пет','1john':'1Ин','2john':'2Ин','3john':'3Ин','jude':'Иуд','romans':'Рим',
 '1corinthians':'1Кор','2corinthians':'2Кор','galatians':'Гал','ephesians':'Еф','philippians':'Флп','colossians':'Кол','1thessalonians':'1Фес',
 '2thessalonians':'2Фес','1timothy':'1Тим','2timothy':'2Тим','titus':'Тит','philemon':'Флм','hebrews':'Евр','revelation':'Откр'}
src = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'public', 'bible')
os.makedirs(out, exist_ok=True)
books, cur = [], None
for line in open(src, encoding='utf-8'):
    line = line.rstrip('\n')
    m = re.match(r'^===== \d+-(\w+) =====$', line)
    if m:
        cur = {'id': m.group(1), 'c': {}}; books.append(cur); continue
    m = re.match(r'^(\w+) (\d+):(\d+) (.*)$', line)
    if not m: continue
    bid, ch, vs, text = m.group(1), int(m.group(2)), int(m.group(3)), html.unescape(m.group(4).strip())   # &mdash; → —; курсив <i>…</i> (слова, добавленные переводчиками) сохраняем
    assert cur and bid == cur['id'], (bid, line[:60])
    d = cur['c'].setdefault(ch, {})
    d[vs] = (d[vs] + ' ' + text) if vs in d else text   # стих, разбитый в источнике на две строки, — склеиваем, ничего не теряя
index = []
for i, b in enumerate(books, 1):
    chs = []
    for ch in sorted(b['c']):
        vv = b['c'][ch]; n = max(vv)
        chs.append([vv.get(v, '') for v in range(1, n + 1)])   # пропущенный номер стиха (в некоторых изданиях) — пустая строка
    assert b['id'] in NAMES, b['id']
    json.dump({'c': chs}, open(os.path.join(out, f'{i:02d}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    index.append({'n': i, 'id': b['id'], 'ru': NAMES[b['id']], 'ab': AB[b['id']], 'ch': [len(c) for c in chs], 'nt': b['id'] == 'matthew' or bool(index and index[-1].get('nt', False))})
json.dump({'tr': 'Синодальный перевод (1876), общественное достояние', 'src': 'github.com/onlydotbible/rst', 'books': index},
          open(os.path.join(out, 'index.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('книг', len(index), 'стихов', sum(sum(b['ch']) for b in index))
