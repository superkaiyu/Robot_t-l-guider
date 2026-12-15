"""Vérifications du BMS v4 simple (capacité réelle 2,2 Ah pour les cas de blocage moteur)."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI); sys.path.insert(0, ICI)
from sim import simulate, pulse
from circuit_v3 import pwl
from circuit_v4 import build
def essai(soc0, kick_A, duree, titre, qah=2.2, t=8):
    p = dict(soc0=soc0, Qah=qah, tx=0.1, pas_sortie=0.05, appuis=[0.5],
             imot=pwl([(0, 0), (1.5, 0), (1.51, 2)]), ikick=pulse(0, kick_A, 56 if qah < 1 else 3, 10e-3, 10e-3, duree, 1000),
             ic={'g1': 12.5, 'gm': 12.5}, dvmax=0.3)
    o, _ = simulate(p, t, dt0=5e-3, build_fn=build, sonde=['vb', 'bm', 'vsw', 'vmot', 'gp47'])
    coupe = [r['t'] for r in o if r['t'] > 2 and r['vmot'] < 5]
    print(f"{titre} : charge {soc0*100:.0f} %, I max {max(-r['irint'] for r in o):.1f} A, "
          f"moteurs {'COUPÉS à t=%.2f s' % coupe[0] if coupe else 'toujours alimentés'}")
    return o
# Blocage moteur juste au-dessus de 25 % : le robot part à 45 % (capacité 0,2 Ah pour aller vite),
# roule à 2 A jusqu'à ~28 %, puis un moteur se bloque (8 A pendant 1,5 s) : pas de fausse coupure attendue.
o = essai(0.45, 6, 1.5, 'Blocage moteur 8 A pendant 1,5 s vers 28 %', qah=0.2, t=60)
r = [x for x in o if x['t'] >= 56][0]
print(f"   (charge au début du blocage : {r['soc']*100:.1f} %)")
essai(0.35, 0, 0.1, 'Démarrage à 35 % (entre 25 et 41 %) -> moteurs verrouillés attendus')
essai(0.45, 0, 0.1, 'Démarrage à 45 % (au-dessus de 41 %) -> moteurs autorisés attendus')
