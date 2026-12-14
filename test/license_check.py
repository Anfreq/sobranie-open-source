"""Лицензия открытой копии (AGPL-3.0): LICENSE — неизменённый текст, NOTICE и уведомления сторонних компонентов на месте, нет упоминаний приватного репозитория.
В приватном репозитории (есть .claude/) проверка пропускается: там LICENSE нет намеренно."""
import os,sys,hashlib,re,glob
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));res={}
def ok(k,v,d=''):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k+(' '+str(d) if not v and d else ''))
if os.path.isdir(os.path.join(R,'.claude')):
    print('приватный репозиторий: пропущено');print('ИТОГО 1 / 1');sys.exit(0)
L=os.path.join(R,'LICENSE');ok('LICENSE есть',os.path.exists(L))
b=open(L,'rb').read() if os.path.exists(L) else b''
ok('LICENSE — GNU AGPL v3 без правок (SHA-256 текста SPDX AGPL-3.0-only)',hashlib.sha256(b).hexdigest()=='d8a6cc31abc16b6748c7a21f21611f5a1ec33f67d22ca23d7da1c19b95496bee')
ok('в LICENSE есть §13 «Remote Network Interaction»',b'13. Remote Network Interaction' in b)
n=open(os.path.join(R,'NOTICE'),encoding='utf-8').read() if os.path.exists(os.path.join(R,'NOTICE')) else ''
ok('NOTICE: правообладатель, AGPL, §13, бренд не лицензируется','Copyright (C) 2026' in n and 'Affero' in n and 'section 13' in n and 'not covered' in n.lower())
rd=open(os.path.join(R,'README.md'),encoding='utf-8').read()
ok('README: AGPL-3.0-only, ссылка на LICENSE/NOTICE и адрес репозитория','AGPL-3.0-only' in rd and '(LICENSE)' in rd and 'github.com/Anfreq/sobranie-open-source' in rd)
ok('docs/SOURCE_LINK.md есть и описывает Netlify',os.path.exists(os.path.join(R,'docs','SOURCE_LINK.md')) and 'Netlify' in open(os.path.join(R,'docs','SOURCE_LINK.md'),encoding='utf-8').read())
miss=[d for d in glob.glob(os.path.join(R,'src/public/vendor/*')) if os.path.isdir(d) and not os.path.exists(os.path.join(d,'LICENSE.txt'))]
ok('у каждой стороннем библиотеки в vendor/ есть LICENSE.txt',not miss,miss)
tp=open(os.path.join(R,'THIRD_PARTY_LICENSES.md'),encoding='utf-8').read()
ok('THIRD_PARTY_LICENSES: MapLibre, Leaflet, Mapbox/Wallace, ODbL',all(x in tp for x in ('MapLibre GL JS 6.20.0','Leaflet','Mapbox','Evan Wallace','ODbL')))
bad=[]
for d,ds,fs in os.walk(R):
    ds[:]=[x for x in ds if x not in ('.git','node_modules','dist','vendor')]
    for f in fs:
        if os.path.splitext(f)[1] in ('.md','.py','.js','.mjs','.json','.html','.yml','.toml','.sh','.sql'):
            t=open(os.path.join(d,f),encoding='utf-8',errors='replace').read()
            if re.search(r'Anfreq/'+'sobranie(?!-open-source)|sobranie'+'-app',t):bad.append(os.path.relpath(os.path.join(d,f),R))
ok('нет упоминаний приватного репозитория и Netlify-сайта',not bad,bad[:5])
x=sum(res.values());print('ИТОГО %d / %d'%(x,len(res)));sys.exit(0 if x==len(res) else 1)
