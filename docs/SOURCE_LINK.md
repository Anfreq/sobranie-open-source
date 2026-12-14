# "Source code" link (AGPL-3.0 §13) / Ссылка «Исходный код»

The app shows a **Source code** row in the profile screen only when it is built with the variable `SOURCE_URL`. Without it the link is hidden.

```bash
SOURCE_URL=https://github.com/Anfreq/sobranie-open-source SOB_NO_SRI=1 python3 build.py
```
Only `https://` addresses without a user name, spaces or quotes are accepted; anything else is ignored (tested by `test/source_link.py`).

## Netlify
1. Site configuration → **Environment variables** → **Add a variable** → key `SOURCE_URL`, value `https://github.com/Anfreq/sobranie-open-source`, scope **Builds** (it is not a secret).
2. Deploys → **Trigger deploy → Clear cache and deploy site**.
3. Open the app → Profile: the row «Исходный код приложения» → «Открыть» must lead to the repository.

If you host a modified copy for other people, set `SOURCE_URL` to **your** repository with your changes — that is what §13 asks for.

## По-русски
Строка «Исходный код приложения» в профиле появляется, только если сборка сделана с переменной `SOURCE_URL`; без неё ссылка скрыта. Netlify: Site configuration → Environment variables → добавить `SOURCE_URL` = адрес репозитория (область «Builds», это не секрет) → Deploys → Trigger deploy → Clear cache and deploy site. Если вы размещаете изменённую копию для других людей, укажите **свой** репозиторий с вашими изменениями.
