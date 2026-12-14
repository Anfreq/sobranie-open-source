"""Публичное демо «Собрания» на ВЫМЫШЛЕННЫХ данных: dist/demo/index.html (+ ресурсы).
Берёт собранное приложение (SOB_NO_SRI=1 python3 build.py → dist/web) и вставляет демо-слой ПЕРЕД скриптами приложения.
Адрес рабочей базы в сборке отсутствует (заглушка), запросы к серверу отвечает сам слой. Публикация — только с разрешения владельца."""
import os,re,shutil,sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src=os.path.join(R,'dist','web'); out=sys.argv[1] if len(sys.argv)>1 else os.path.join(R,'dist','demo')
if not os.path.isdir(src): sys.exit('нет dist/web: сначала python3 build.py')
if os.path.isdir(out): shutil.rmtree(out)
shutil.copytree(src,out,ignore=shutil.ignore_patterns('ihti-voice*','sw.js'))
layer=open(os.path.join(R,'tools','demo','demo_layer.js'),encoding='utf-8').read()
p=os.path.join(out,'index.html'); h=open(p,encoding='utf-8').read()
h2=re.sub(r'<script\b',lambda m:'<script>'+layer+'</script>\n<script',h,count=1)
assert h2!=h,'не найден тег <script>'
h2=re.sub(r'<link[^>]*rel="manifest"[^>]*>','',h2); h2=re.sub(r'<script[^>]*ihti-voice[^>]*></script>','',h2)
open(p,'w',encoding='utf-8').write(h2)
open(os.path.join(out,'robots.txt'),'w').write('User-agent: *\nDisallow: /\n')   # демо не индексируем без решения владельца
bad=[m for m in re.findall(r'[a-z0-9]{20}\.supabase\.co',h2)]
assert not bad,'в демо найден адрес базы: '+str(bad)
print('демо готово:',out)
