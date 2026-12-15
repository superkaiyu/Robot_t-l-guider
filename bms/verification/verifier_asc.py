"""Relit le .asc comme LTspice : broches des symboles, fils (y compris points au milieu d'un fil),
étiquettes. Reconstruit le netlist et le compare au netlist attendu."""
import json, os, re, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from gen_asc import PINS
# Sans argument : vérifie la version à étiquettes du schéma v3 (le schéma câblé est vérifié par gen_asc_v3_cable.py) (le netlist attendu est recalculé s'il manque)
if len(sys.argv) < 3:
    att = os.path.join(ICI, 'attendu_v3.json')
    if not os.path.exists(att):
        import gen_asc_v3
        json.dump({c[1]: c[6] for c in gen_asc_v3.C}, open(att, 'w'), indent=0)
    sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, 'schema_etiquettes.asc'), att]
def rot(px, py, r):
    return {'R0': (px, py), 'R90': (-py, px), 'R180': (-px, -py), 'R270': (py, -px),
            'M0': (-px, py), 'M90': (py, px), 'M180': (px, -py), 'M270': (-py, -px)}[r]
asc = open(sys.argv[1], encoding='ascii').read().splitlines()
attendu = json.load(open(sys.argv[2]))
wires, flags, pins = [], [], []
cur = None
for l in asc:
    m = re.match(r'WIRE (-?\d+) (-?\d+) (-?\d+) (-?\d+)$', l)
    if m: wires.append(tuple(map(int, m.groups()))); continue
    m = re.match(r'FLAG (-?\d+) (-?\d+) (\S+)$', l)
    if m: flags.append((int(m[1]), int(m[2]), m[3])); continue
    m = re.match(r'SYMBOL (\S+) (-?\d+) (-?\d+) (\S+)$', l)
    if m: cur = [m[1], int(m[2]), int(m[3]), m[4], None]; continue
    m = re.match(r'SYMATTR InstName (\S+)$', l)
    if m and cur:
        cur[4] = m[1]
        for pn, (px, py) in PINS[cur[0]].items():
            dx, dy = rot(px, py, cur[3]); pins.append((cur[1] + dx, cur[2] + dy, cur[4], pn))
parent = {}
def f(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def u(a, b): parent[f(a)] = f(b)
pts = set([(x, y) for x, y, *_ in pins] + [(x, y) for x, y, _ in flags])
for x1, y1, x2, y2 in wires: pts |= {(x1, y1), (x2, y2)}
for x1, y1, x2, y2 in wires:
    u((x1, y1), (x2, y2))
    for (x, y) in pts:  # un point posé sur le fil est connecté (comportement LTspice)
        if min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2) and (x1 == x2 == x or y1 == y2 == y):
            u((x, y), (x1, y1))
for x, y, name in flags: u((x, y), ('NET', name))
lu = {}
for x, y, inst, pn in pins:
    racine = f((x, y)); noms = sorted({k[1] for k in parent if k[0] == 'NET' and f(k) == racine})
    lu.setdefault(inst, {})[pn] = noms
erreurs = 0
for inst, nets in attendu.items():
    for pn, net in nets.items():
        trouve = lu.get(inst, {}).get(pn)
        if trouve != [net]:
            print(f'ERREUR {inst}.{pn} : attendu {net}, trouvé {trouve}'); erreurs += 1
# nets avec une seule connexion (étiquette mal orthographiée)
compte = {}
for inst, d in lu.items():
    for pn, n in d.items():
        for x in n: compte[x] = compte.get(x, 0) + 1
seuls = [n for n, k in compte.items() if k < 2 and n != '0']
print(f'{len(pins)} broches, {len(wires)} fils, {len(flags)} étiquettes ; erreurs = {erreurs} ; nets à une seule broche : {seuls}')
# noeuds utilisés dans les expressions des sources B qui doivent exister
expr = ' '.join(l for l in asc if 'SYMATTR Value' in l)
for n in sorted(set(re.findall(r'V\((\w+)\)', expr))):
    if n not in compte: print('ERREUR : expression utilise V(%s) qui n existe pas' % n); erreurs += 1
for n in sorted(set(re.findall(r'I\((\w+)\)', expr))):
    if n not in lu: print('ERREUR : expression utilise I(%s) inconnu' % n); erreurs += 1
noms = [l.split()[-1] for l in asc if l.startswith('SYMATTR InstName')]
dbl = {n for n in noms if noms.count(n) > 1}
print('noms en double :', dbl or 'aucun')
sys.exit(1 if erreurs or dbl else 0)
