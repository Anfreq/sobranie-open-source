"""Независимый поиск секретов (tools/secret_scan_extra.py) по публичной копии: рабочее дерево и история. В приватном репозитории пропускается
(там по истории известны публичный ключ anon и поддельные ключи самопроверок — их разбирает gitleaks с узким исключением)."""
import os,sys,subprocess
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.isdir(os.path.join(R,'.claude')):
    print('приватный репозиторий: пропущено (проверяется в публичной копии)');print('ИТОГО 1 / 1');sys.exit(0)
p=subprocess.run([sys.executable,os.path.join(R,'tools','secret_scan_extra.py'),R],capture_output=True,text=True)
print(p.stdout[-1500:])
ok=p.returncode==0;print(('✓ ' if ok else '✗ ')+'секретов не найдено (шаблоны ключей + случайные строки, дерево и история)')
print('ИТОГО %d / 1'%ok);sys.exit(0 if ok else 1)
