"""Демо на вымышленных данных: собирается, входит само, показывает выдуманные встречи, НЕ обращается ни к какой базе.
Все запросы наружу перехватываются и считаются: к supabase/netlify-функциям не должно уйти ни одного."""
import os,sys,subprocess,time,re,urllib.request,json
from playwright.sync_api import sync_playwright
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res={}
def ok(k,v):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k)
subprocess.run(['python3','tools/build_demo.py'],cwd=R,check=True,stdout=subprocess.DEVNULL)
html=open(os.path.join(R,'dist/demo/index.html'),encoding='utf-8').read()
ok('в демо нет адреса настоящей базы',not re.search(r'supabase\.co',html) and 'zyxwvutsrqponmlkjihg' not in html and 'abcdefghijklmnopqrst' not in html)
ok('в демо нет ключей и service_role',not re.search(r'service_role|GROQ|ELEVEN|VAPID_PRIVATE|sk_[a-z0-9]{10}',html))
ok('демо не индексируется (robots.txt)','Disallow: /' in open(os.path.join(R,'dist/demo/robots.txt')).read())
srv=subprocess.Popen(['python3','-m','http.server','8774','--bind','127.0.0.1'],cwd=os.path.join(R,'dist','demo'),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:urllib.request.urlopen('http://127.0.0.1:8774/index.html',timeout=1);break
        except Exception:time.sleep(0.1)
    with sync_playwright() as p:
        b=p.chromium.launch();ctx=b.new_context(viewport={'width':390,'height':760},is_mobile=True,has_touch=True)
        pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        ext=[];posts=[]
        def route(r):
            u=r.request.url
            if u.startswith('http://127.0.0.1:8774/'):return r.continue_()
            ext.append(u);return r.fulfill(status=200,content_type='application/json',body='[]')
        pg.route('**/*',route)
        pg.goto('http://127.0.0.1:8774/index.html');pg.wait_for_timeout(4500)
        ok('баннер «ДЕМО» показан',pg.locator('#demoBanner').count()==1)
        txt=pg.evaluate("document.body.innerText")
        ok('вход выполнен сам (нет формы входа)',pg.evaluate("!document.getElementById('ago')||!document.getElementById('ago').offsetParent"))
        pg.evaluate("typeof show==='function'&&show('feed')");pg.wait_for_timeout(1200)
        txt=pg.evaluate("document.body.innerText")
        ok('видны вымышленные встречи',('Вечерняя молитва' in txt) or ('Разбор Евангелия' in txt) or ('Домашняя ячейка' in txt))
        ok('к базе и функциям не ушло ни одного запроса',not [u for u in ext if re.search(r'supabase|netlify|/rest/v1|/auth/v1|/storage/v1',u)])
        ok('без ошибок JS',not errs)
        if errs:print(errs[:3])
        print('внешние адреса:',sorted(set(re.sub(r'(https?://[^/]+).*',r'\1',u) for u in ext))[:6])
        b.close()
finally:
    srv.kill()
n=sum(res.values());print('ИТОГО %d / %d'%(n,len(res)));sys.exit(0 if n==len(res) else 1)
