#!/usr/bin/env python3
"""Собирает docs/GOOGLE_PLAY_BLOCKERS.md из docs/play_release_gate.json (единственный источник правды). Запуск: python3 tools/play_blockers_md.py"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, 'docs', 'play_release_gate.json'), encoding='utf-8'))
WHO = {'console': 'владелец (Play Console)', 'missing': 'зависит от пункта', 'partial': 'доработка + проверка', 'done': '—', 'blocked': 'внешнее'}
ICON = {'done': '✔', 'partial': '◐', 'missing': '✗', 'console': '▣', 'blocked': '⏸'}
def table(items):
    out = ['| | Пункт | Статус | Почему / что осталось |', '|---|---|---|---|']
    for i in items: out.append(f"| {ICON.get(i['status'],'?')} | {i['what']} | {i['status']} | {i.get('why','').replace('|','/')} |")
    return '\n'.join(out)
items = d['items']; bl = [i for i in items if i.get('blocker') and i['status'] != 'done']; nb = [i for i in items if not i.get('blocker') and i['status'] != 'done']; dn = [i for i in items if i['status'] == 'done']
md = f"""# Препятствия для публикации в Google Play

Собрано автоматически из `docs/play_release_gate.json` (обновлено {d['updated']}); правьте JSON и запускайте `python3 tools/play_blockers_md.py`. Мобильная сборка (Capacitor) не начата по вашему указанию; перед её началом требования Google Play и совместимость Capacitor проверяются заново.

Статусы: ✔ готово · ◐ частично · ✗ нет · ▣ делается в Play Console.

## Блокеры (без них публикация невозможна): {len(bl)}
{table(bl)}

## Не блокеры, но нужно: {len(nb)}
{table(nb)}

## Готово: {len(dn)}
{', '.join(i['what'] for i in dn) or '—'}

## Что нужно именно от вас (я не могу сделать сам)
1. Применить миграции 026–031 к sobranie-test на ноутбуке и запустить `tools/test_supabase_realcheck.py` (`docs/LAPTOP_MIGRATIONS_026_033.md`, `docs/REAL_SUPABASE_CHECK.md`).
2. Заполнить поля владельца на юридических страницах (оператор, почта, срок копий, регион).
3. Решить: возраст 16+ и отдельное согласие на религиозные данные (GDPR), оформить договоры с получателями данных.
4. Play Console: аккаунт разработчика, декларация Data safety, возрастной рейтинг, листинг, закрытый тест (≥12 тестировщиков × 14 дней).
5. Проверить на настоящих iPhone и Android (`docs/CROSS_BROWSER_CHECKS.md`, `docs/test_matrix.json`).
6. Разрешить начало мобильной сборки, когда будете готовы.
"""
open(os.path.join(ROOT, 'docs', 'GOOGLE_PLAY_BLOCKERS.md'), 'w', encoding='utf-8').write(md); print('blockers', len(bl), 'non-blockers', len(nb), 'done', len(dn))
