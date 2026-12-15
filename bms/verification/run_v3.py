"""Scénario de 300 s du BMS v3. Se lance de n'importe où (bouton ▷ de VS Code ou "py run_v3.py").
Arguments facultatifs : durée, instants des appuis START, début,fin du chargeur, capacité (Ah)."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI); sys.path.insert(0, ICI)
import time, pickle
from sim import simulate, pulse
from circuit_v3 import build, pwl, appuis
tstop = float(sys.argv[1]) if len(sys.argv) > 1 else 300
starts = [float(x) for x in sys.argv[2].split(',')] if len(sys.argv) > 2 else [1, 40, 235, 275]
tchg = [float(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else [240, 268]
qah = float(sys.argv[4]) if len(sys.argv) > 4 else 0.02
vchg_pts = [(0, 0)] + ([(tchg[0], 0), (tchg[0] + 1e-3, 12.6), (tchg[1], 12.6), (tchg[1] + 1e-3, 0)] if tchg else [])
p = dict(soc0=1.0, Qah=qah, tx=0.1, pas_sortie=0.1,
         vstart=pwl(appuis(starts)), vchg=pwl(vchg_pts),
         imot=pwl([(0, 0), (2, 0), (2.01, 2)]), ikick=pulse(0, 4, 2, 10e-3, 300e-3, 1e-6, 5),
         ic={'g1': 12.5, 'lkn': 12.5, 'gm': 0}, dvmax=0.3)
print(f'Simulation de {tstop:.0f} s du BMS v3 (environ 1 minute de calcul)...', flush=True)
t0 = time.time()
out, p = simulate(p, tstop, dt0=5e-3, build_fn=build,
                  sonde=['vb', 'vsw', 'vmot', 'h', 'lk', 'nset', 'k25', 'k10', 'kc', 'kb', 'vtop', 'r10', 'r25', 'ima', 'vit', 'en', 'chg', 'vfil', 'msen', 'lkn', 'nb', 'ns2', 'ke', 'b9', 'chgin', 'b11', 'gm'])
print(f'durée calcul {time.time()-t0:.0f} s')
pickle.dump(out, open('v3.pkl', 'wb'))
prev = None
for r in out:
    etat = (r['vsw'] > 5, r['vmot'] > 5, r['lk'] > 5, r['vit'] < 0.75 and r['en'] > 0.5)
    if etat != prev:
        print(f"t={r['t']:7.2f} soc={r['soc']:.3f} vb={r['vb']:.3f} vsw={r['vsw']:.2f} vmot={r['vmot']:.2f} lk={r['lk']:.2f} I={r['irint']:.2f} "
              f"r10={r['r10']:.3f} r25={r['r25']:.3f} k25={r['k25']:.2f} k10={r['k10']:.2f} ralenti={etat[3]}")
        prev = etat
r = out[-1]
print(f"fin t={r['t']:.1f} soc={r['soc']:.3f} vb={r['vb']:.3f} I={r['irint']*1e6:.1f} uA lk={r['lk']:.2f}")
