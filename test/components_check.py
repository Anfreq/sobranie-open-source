"""Открытые компоненты: каждый путь из COMPONENTS.md существует, у каждой строки таблиц есть файлы, тесты и «не доказано»;
команды из раздела «How to try» ссылаются на существующие файлы. Для сторонних разработчиков: документация не должна врать."""
import os,re,sys,glob
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));res={}
def ok(k,v,d=''):res[k]=bool(v);print(('✓ ' if v else '✗ ')+k+(' '+str(d) if not v and d else ''))
cands=[os.path.join(R,'docs','COMPONENTS.md'),os.path.join(R,'docs','open-source','public','docs','COMPONENTS.md')]
f=next((c for c in cands if os.path.exists(c)),None);ok('COMPONENTS.md найден',f)
t=open(f,encoding='utf-8').read()
rows=[l for l in t.split('\n') if l.startswith('| ') and not l.startswith('| Component') and not l.startswith('|---')]
ok('в таблицах есть компоненты (не меньше 14)',len(rows)>=14,len(rows))
missing=[];empty=[]
for l in rows:
    cells=[c.strip() for c in l.strip('|').split('|')]
    if any(not c for c in cells):empty.append(l[:60])
    if "maintainers' repo" in l:continue
    for tok in re.findall(r'`([^`]+)`',l):
        tok=tok.split(' ')[0]
        if '/' not in tok or tok.startswith('http'):continue
        pat=re.sub(r'…','*',tok)
        if not glob.glob(os.path.join(R,pat)):missing.append(tok)
ok('пустых ячеек в таблицах нет',not empty,empty)
ok('все перечисленные файлы существуют',not missing,sorted(set(missing)))
cmds=re.findall(r'^(?:python3|node) (\S+)',t,flags=re.M)
bad=[c for c in cmds if not os.path.exists(os.path.join(R,c))]
ok('команды раздела «How to try» ссылаются на существующие файлы',cmds and not bad,bad)
for need in ('Not proven',"What it gives you",'Tested by'):ok('заголовок столбца «%s»'%need,need in t)
n=sum(res.values());print('ИТОГО %d / %d'%(n,len(res)));sys.exit(0 if n==len(res) else 1)
