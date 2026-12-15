"""Vérifications du BMS v3 (utilise le résultat de run_v3.py, qui est lancé tout seul s'il manque)."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI); sys.path.insert(0, ICI)
import pickle, subprocess
if not os.path.exists('v3.pkl'):
    subprocess.run([sys.executable, os.path.join(ICI, 'run_v3.py')], check=True)
from sim import simulate, pulse
from circuit_v3 import build, pwl, appuis
out = pickle.load(open('v3.pkl','rb'))
x = [r for r in out if 20 < r['t'] < 30 and r['r25'] < 2.495 and r['vsw'] > 9][0]
y = [r for r in out if 20 < r['t'] < 31 and r['vmot'] > 5][-1]
print(f"seuil 25 % franchi à t={x['t']:.2f} s (SoC réelle {x['soc']:.3f}) ; moteurs coupés à t={y['t']:.2f} s (SoC {y['soc']:.3f})")
x = [r for r in out if 150 < r['t'] < 230 and r['r10'] < 2.495 and r['vsw'] > 9][0]
print(f"seuil 10 % franchi à t={x['t']:.2f} s (SoC réelle {x['soc']:.3f})")
base = dict(tx=0.1, pas_sortie=0.05, vchg=pwl([(0,0)]), ic={'g1':12.5,'lkn':12.5,'gm':0}, dvmax=0.3)
p = dict(base, soc0=0.6, Qah=0.02, vstart=pwl(appuis([1])), t_eteindre=8,
         imot=pwl([(0,0),(2,0),(2.01,2),(7.5,2),(7.51,0)]), ikick=pulse(0,4,2,10e-3,300e-3,1e-6,5))
o,_ = simulate(p,16,dt0=5e-3,build_fn=build,sonde=['vsw','lk','nset','kc'])
off=[r['t'] for r in o if r['vsw']>5][-1]
print(f"arrêt logiciel (GPIO47 relâché à 8 s) : éteint à {off:.2f} s, verrou {'POSÉ' if o[-1]['lk']>5 else 'non posé'}")
for soc0 in (0.27, 0.256):
    p = dict(base, soc0=soc0, Qah=2.2, vstart=pwl(appuis([0.5])), imot=pwl([(0,0),(1,0),(1.01,2)]), ikick=pulse(0,8,3,10e-3,10e-3,1.5,100))
    o,_ = simulate(p,8,dt0=5e-3,build_fn=build,sonde=['vb','vmot','lk'])
    print(f"SoC {soc0:.3f} (capacité réelle 2,2 Ah), blocage moteur ~10 A pendant 1,5 s : I max {max(-r['irint'] for r in o):.1f} A, "
          f"vb min {min(r['vb'] for r in o):.2f} V, verrou {'POSÉ' if o[-1]['lk']>5 else 'non posé'}")
