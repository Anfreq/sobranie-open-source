"""Ссылка «Исходный код» (AGPL §13): скрыта, пока адрес не задан; при SOURCE_URL показана и безопасна; чужие схемы/мусор отклоняются сборкой."""
import os,sys,subprocess,re,json
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));res={}
def ok(k,v):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k)
def build(url):
    e=dict(os.environ,SOB_NO_SRI='1');e.pop('SOURCE_URL',None)
    if url is not None:e['SOURCE_URL']=url
    subprocess.run(['python3','build.py'],cwd=R,env=e,check=True,stdout=subprocess.DEVNULL)
    return open(os.path.join(R,'dist/sobranie.html'),encoding='utf-8').read()
h=build(None);ok('без адреса: константа пуста (ссылка скрыта)','const sourceUrl="";' in h)
for bad in ('javascript:alert(1)','http://x.example/a','https://u:p@x.example/a','https://x.example/"onmouseover=1','https://x.example/a b'):
    ok('отклонён: '+bad[:30],'const sourceUrl="";' in build(bad))
h=build('https://github.com/example-owner/sobranie');ok('корректный адрес вшит','const sourceUrl="https://github.com/example-owner/sobranie";' in h)
from playwright.sync_api import sync_playwright
import subprocess as sp,time,urllib.request
srv=sp.Popen(['python3','-m','http.server','8776','--bind','127.0.0.1'],cwd=os.path.join(R,'dist'),stdout=sp.DEVNULL,stderr=sp.DEVNULL)
try:
    for _ in range(100):
        try:urllib.request.urlopen('http://127.0.0.1:8776/sobranie.html',timeout=1);break
        except Exception:time.sleep(0.1)
    def settings(pg):
        pg.goto('http://127.0.0.1:8776/sobranie.html');pg.wait_for_timeout(1500)
        pg.evaluate("typeof show==='function'&&show('profile')");pg.wait_for_timeout(900)
        return '',pg.evaluate("(()=>{const a=document.getElementById('srclink');return a?[a.href,a.target,a.rel]:null})()")
    with sync_playwright() as p:
        b=p.chromium.launch();pg=b.new_page(viewport={'width':390,'height':760})
        pg.route(lambda u:not u.startswith('http://127.0.0.1'),lambda r:r.fulfill(status=200,body='[]'))
        t,a=settings(pg)
        ok('с адресом: ссылка есть, открывается в новой вкладке с noopener',a and a[0].startswith('https://github.com/example-owner/sobranie') and a[1]=='_blank' and 'noopener' in a[2])
        b.close()
    h=build(None)
    with sync_playwright() as p:
        b=p.chromium.launch();pg=b.new_page(viewport={'width':390,'height':760})
        pg.route(lambda u:not u.startswith('http://127.0.0.1'),lambda r:r.fulfill(status=200,body='[]'))
        t,a=settings(pg);ok('без адреса: ссылки нет',a is None);b.close()
finally:srv.kill()
build(None)
n=sum(res.values());print('ИТОГО %d / %d'%(n,len(res)));sys.exit(0 if n==len(res) else 1)
