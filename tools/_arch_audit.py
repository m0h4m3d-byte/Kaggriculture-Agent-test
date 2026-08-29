import os, re, subprocess, sys
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass
L = []
W = L.append

def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout.strip()

W('== GIT ==')
W('LOG: ' + sh('git log --oneline -3').replace('\n',' | '))
W('AHEAD=' + (sh('git rev-list --count origin/main..HEAD') or '0'))
st = sh('git status --short')
W('STATUS: ' + (st if st else 'CLEAN'))

files = ['main.py'] + ['src/' + f for f in sorted(os.listdir('src')) if f.endswith('.py')]
W(''); W('== SIZES ==')
for f in files:
    if os.path.exists(f):
        W(f + '=' + str(sum(1 for _ in open(f, encoding='utf-8', errors='replace'))))

tot = cmt = 0
for ln in open('src/economy.py', encoding='utf-8', errors='replace'):
    s = ln.strip(); tot += 1
    if not s or s.startswith('#'): cmt += 1
W(f'economy comment+blank={cmt}/{tot}')

W(''); W('== INTERNAL IMPORTS (non-stdlib) ==')
std = {'os','re','sys','json','math','subprocess','collections','io','time','random'}
for f in files:
    if not os.path.exists(f): continue
    for i, ln in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
        m = re.match(r'\s*(?:from|import)\s+([\w.]+)', ln)
        if m and m.group(1).split('.')[0] not in std:
            W(f'{f}:{i}: {ln.strip()[:70]}')

W(''); W('== KAGG FLAGS (unique, first site) ==')
flags = {}
for f in files:
    if not os.path.exists(f): continue
    for i, ln in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
        for m in re.finditer(r'KAGG_[A-Z0-9_]+', ln):
            flags.setdefault(m.group(0), f'{f}:{i}')
for k in sorted(flags): W(k + '  <-  ' + flags[k])

W(''); W('== DAY-GATE / DUPLICATION ==')
for p in [r'day\s*[<>]=?\s*\d+', r'LAST_DAY|SELL_DAY|START_DAY|LAND_LAST', r'seed_plan|_targets']:
    W('-- /' + p + '/')
    for f in ['src/economy.py','src/strategy.py','src/planner.py']:
        for i, ln in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
            if re.search(p, ln) and not ln.strip().startswith('#'):
                W(f'{f}:{i}: {ln.strip()[:85]}')

W(''); W('== ENTRYPOINT build_orders ==')
for f in ['main.py','src/main.py']:
    for i, ln in enumerate(open(f, encoding='utf-8', errors='replace'), 1):
        if 'build_orders' in ln: W(f'{f}:{i}: {ln.strip()[:100]}')

W(''); W('== PYTEST ==')
W(sh('python -m pytest tests -q 2>&1')[-260:])

txt = '\n'.join(L)
open('tools/out/_arch_audit.txt', 'w', encoding='utf-8').write(txt)
print(txt)
