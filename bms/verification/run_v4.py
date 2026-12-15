"""Scénario de 300 s du BMS v4 simple. Se lance de n'importe où (bouton ▷ de VS Code ou "py run_v4.py")."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI); sys.path.insert(0, ICI)
import time, pickle
from sim import simulate, pulse
from circuit_v3 import pwl
from circuit_v4 import build
p = dict(soc0=1.0, Qah=0.02, tx=0.1, pas_sortie=0.1, appuis=[1, 40, 285], charge=(250, 280),
         imot=pwl([(0, 0), (2, 0), (2.01, 2)]), ikick=pulse(0, 4, 2, 10e-3, 300e-3, 1e-6, 5),
         ic={'g1': 12.5, 'gm': 12.5}, dvmax=0.3)
print('Simulation de 300 s du BMS v4 (environ 1 minute de calcul)...', flush=True)
t0 = time.time()
out, p = simulate(p, 300, dt0=5e-3, build_fn=build,
                  sonde=['vb', 'bm', 'vsw', 'vout', 'vmot', 'b2', 's', 'ref', 'vo', 'va', 'ia', 'msen', 'vit', 'en', 'vfil', 'gp47'])
print(f'durée calcul {time.time()-t0:.0f} s')
pickle.dump(out, open('v4.pkl', 'wb'))
prev = None
for r in out:
    etat = (r['vsw'] > 5, r['vmot'] > 5, r['vit'] < 0.75 and r['en'] > 0.5, r['gp47'] > 1)
    if etat != prev:
        print(f"t={r['t']:7.2f} charge={r['soc']*100:5.1f} % vb={r['vb']-r['bm']:.3f} vsw={r['vsw']:.2f} vmot={r['vmot']:.2f} "
              f"I={-r['irint']:.2f} A s={r['s']:.3f} ref={r['ref']:.3f} vo={r['vo']:.2f} ralenti={etat[2]} GPIO47={etat[3]}")
        prev = etat
r = out[-1]
print(f"fin t={r['t']:.1f} charge={r['soc']*100:.1f} % courant batterie {-r['irint']*1e6:.1f} uA")
