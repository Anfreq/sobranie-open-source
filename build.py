"""Сборка «Собрания».
  python3 build.py  ->  dist/sobranie.html  (один файл: открыть на телефоне)
                        dist/web/           (версия для сайта/PWA: несколько файлов)
Порядок модулей: assets.js, app.js, затем src/modules/*.js по имени."""
import base64,binascii,os,glob,shutil,json,hashlib,re,time
R=os.path.dirname(os.path.abspath(__file__));S=R+'/src';D=R+'/dist'
html=open(S+'/index.html',encoding='utf-8').read();
# SRI: в продукте атрибуты integrity обязательны; тесты подменяют библиотеки заглушками и выставляют SOB_NO_SRI=1
if os.environ.get('SOB_NO_SRI')=='1': html=re.sub(r' integrity="[^"]*"','',html)
css=open(S+'/app.css',encoding='utf-8').read()
mods=['assets.js','app.js']+[os.path.relpath(p,S) for p in sorted(glob.glob(S+'/modules/*.js'))]
# app.js — блок `{ ... }`; модули вставляются ВНУТРЬ блока, чтобы видеть его переменные
app=open(S+'/app.js',encoding='utf-8').read().rstrip()
assert app.endswith('}'),'app.js должен заканчиваться закрывающей скобкой блока'
inner='\n'.join(open(S+'/'+m,encoding='utf-8').read() for m in mods[2:])
# Строки-комментарии (// …) убираем из сборки: код не меняется, первый экран легче (лимит 330 КБ gzip).
# В исходниках нет строк, начинающихся с // внутри шаблонных строк; сборка проверяется node --check и тестами.
_BLOCKCOM = re.compile(r'(?m)^[ \t]*/\*(?:(?!\*/).)*\*/[ \t]*\n', re.S)   # комментарий /* … */ занимает строки целиком
def _nocom(t):
    t = _BLOCKCOM.sub('', t)
    return '\n'.join(l for l in t.split('\n') if not l.lstrip().startswith('//'))
app=_nocom(app); inner=_nocom(inner)
BUILD=os.environ.get('APP_BUILD') or time.strftime('%Y.%m.%d-%H%M',time.gmtime())

def preview_database():
    if os.environ.get('CONTEXT') not in ('deploy-preview', 'branch-deploy'):
        return None
    url = os.environ.get('SOBRANIE_TEST_SUPABASE_URL', '').strip().rstrip('/')
    key = os.environ.get('SOBRANIE_TEST_SUPABASE_ANON_KEY', '').strip()
    project = re.fullmatch(r'https://([a-z0-9]{20})\.supabase\.co', url)
    if not project or project[1] == 'zyxwvutsrqponmlkjihg' or len(key) <= 20:
        return False
    if not re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+', key):
        if not re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', key):
            return False
        payload = key.split('.')[1]
        try:
            claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        except (ValueError, binascii.Error):
            return False
        if not isinstance(claims, dict) or claims.get('role') != 'anon' or claims.get('ref') != project[1]:
            return False
    return {'url': url, 'key': key, 'project': project[1]}

preview_db = preview_database()
def push_public_key():
    # открытый ключ VAPID (по природе открытый; закрытый — только в Netlify). Формат: 65 байт base64url = 87 символов
    k = os.environ.get('VAPID_PUBLIC_KEY', '').strip()
    return k if re.fullmatch(r'[A-Za-z0-9_-]{87}', k) else ''
def source_url():
    # адрес открытого репозитория для ссылки «Исходный код» (AGPL §13). Пусто → ссылка скрыта. Только https, без логина/пароля, без пробелов и кавычек.
    u = os.environ.get('SOURCE_URL', '').strip()
    return u if re.fullmatch(r'https://[A-Za-z0-9.-]+(/[A-Za-z0-9._~%/-]*)?', u) else ''
appfull = 'window.APP_BUILD='+json.dumps(BUILD)+';\n{\nconst previewDb='+json.dumps(preview_db)+';\nconst pushPub='+json.dumps(push_public_key())+';\nconst sourceUrl='+json.dumps(source_url())+';\n'
appfull += r"""const previewHost=/^(?:deploy-preview-\d+|test)--example-app\.netlify\.app$/.test(location.hostname);
if(previewDb===false || (previewHost && !previewDb)){
  document.getElementById('ph').hidden=true;
  document.getElementById('preview-db-error').hidden=false;
}else """
appfull += app[:-1]+'\n'+inner+'\n}\n}\n'
assets=open(S+'/assets.js',encoding='utf-8').read()
os.makedirs(D,exist_ok=True)
# однофайловая сборка (sobranie.html) открывается без папки vendor: библиотеки берём с CDN с теми же байтами и SRI
# (unpkg отдаёт файлы npm без изменений; cdnjs leaflet.min.js — другой файл, поэтому для Leaflet взят unpkg)
CDN_ONE={'vendor/maplibre-gl-4.7.1/maplibre-gl.css':'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css',
  'vendor/maplibre-gl-4.7.1/maplibre-gl.js':'https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js',
  'vendor/leaflet-1.9.4/leaflet.css':'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',
  'vendor/leaflet-1.9.4/leaflet.js':'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'}
html_one=html
for _l,_c in CDN_ONE.items(): html_one=html_one.replace(_l,_c)
one=html_one.replace('<!--CSS-->','<style>'+css+'</style>').replace('<!--JS-->','<script>\n'+assets+'\n</script>\n<script>\n'+appfull+'\n</script>')
open(D+'/sobranie.html','w',encoding='utf-8').write(one)
W=D+'/web';shutil.rmtree(W,ignore_errors=True);os.makedirs(W)
# Первый экран не ждёт тяжёлых ресурсов (02.12.2026, stage32_load: было 0,9 МБ gzip до первого экрана):
#  • фото баннеров — отдельные файлы ph/<имя>.<хеш>.jpg (кэшируются, грузятся параллельно);
#  • записанный голос Ихти (28 фраз) — ihti-voice.<хеш>.js, грузится фоном (async) и дополняет IHTI_AUDIO.
# Однофайловая сборка для тестов (sobranie.html) по-прежнему содержит всё внутри.
import re as _re,hashlib as _hl,base64 as _b64
_m=_re.search(r'var BN_PHOTO=(\{.*?\});\nvar IHTI_AUDIO=(\{.*\});\s*$',assets,_re.S)
assert _m,'assets.js: ожидается var BN_PHOTO={...};\nvar IHTI_AUDIO={...};'
_ph=json.loads(_m.group(1));_web_ph={};os.makedirs(W+'/ph',exist_ok=True)
for _k,_u in _ph.items():
    _bin=_b64.b64decode(_u.split(',',1)[1]);_n='ph/'+_k+'.'+_hl.sha256(_bin).hexdigest()[:8]+'.jpg'
    open(W+'/'+_n,'wb').write(_bin);_web_ph[_k]=_n
_voice='Object.assign(IHTI_AUDIO,'+_m.group(2)+');\n'
VOICE='ihti-voice.'+_hl.sha256(_voice.encode()).hexdigest()[:8]+'.js'
open(W+'/'+VOICE,'w',encoding='utf-8').write(_voice)
assets_web=assets[:_m.start()]+'var BN_PHOTO='+json.dumps(_web_ph)+';\nvar IHTI_AUDIO={};   // голос догружается из '+VOICE+'\n'
open(W+'/app.css','w',encoding='utf-8').write(css);open(W+'/assets.js','w',encoding='utf-8').write(assets_web);open(W+'/app.js','w',encoding='utf-8').write(appfull)
# ?v=версия: новая index.html всегда тянет новые файлы, даже если старый сервис-воркер держит прежние в кэше
# (иначе после «Обновить сейчас» загружался старый app.js и окно обновления появлялось снова и снова)
V='?v='+BUILD
open(W+'/index.html','w',encoding='utf-8').write(html.replace('<!--CSS-->','<link rel="stylesheet" href="app.css'+V+'">').replace('<!--JS-->','<script src="assets.js'+V+'"></script>\n<script src="app.js'+V+'"></script>\n<script src="'+VOICE+'" async></script>'))
# звуки нужны и однофайловой сборке для тестов (dist/sobranie.html → dist/sounds/)
if os.path.isdir(S+'/public/sounds'):
    shutil.rmtree(os.path.join(os.path.dirname(W),'sounds'),ignore_errors=True);shutil.copytree(S+'/public/sounds',os.path.join(os.path.dirname(W),'sounds'))
for extra in glob.glob(S+'/public/*'):
    (shutil.copytree(extra,W+'/'+os.path.basename(extra)) if os.path.isdir(extra) else shutil.copy(extra,W))
# части, которые грузятся по требованию (Библия, экран PRO): в dist/web/lazy и для тестовой сборки в dist/lazy
if os.path.isdir(S+'/lazy'):
    for _d in (W+'/lazy',os.path.join(os.path.dirname(W),'lazy')):
        shutil.rmtree(_d,ignore_errors=True);shutil.copytree(S+'/lazy',_d)
sw=open(W+'/sw.js',encoding='utf-8').read().replace('__BUILD__',BUILD);open(W+'/sw.js','w',encoding='utf-8').write(sw)
notes=json.load(open(S+'/CHANGELOG.json',encoding='utf-8')).get('notes',[])
json.dump({'version':BUILD,'notes':notes},open(W+'/version.json','w',encoding='utf-8'),ensure_ascii=False)
# Quality Gate: синтаксис собранного JS проверяется при каждой сборке (01.12.2026 незакрытый комментарий в модуле
# сломал всё приложение, и это обнаружилось только по упавшим тестам)
import shutil as _sh,subprocess as _sp
if _sh.which('node'):
    _chk=_sp.run(['node','-e',"const fs=require('fs');for(const f of process.argv.slice(1)){try{new Function(fs.readFileSync(f,'utf8'))}catch(e){console.error(f+': '+e.message);process.exit(1)}}",W+'/assets.js',W+'/app.js',W+'/'+VOICE,*sorted(glob.glob(W+'/lazy/*.js'))],capture_output=True,encoding='utf-8',errors='replace')
    if _chk.returncode:raise SystemExit('СБОРКА ОСТАНОВЛЕНА — синтаксическая ошибка JS: '+_chk.stderr.strip())
print('ok:',len(one)//1024,'KB одним файлом; модулей:',len(mods)-2,'; версия',BUILD)
