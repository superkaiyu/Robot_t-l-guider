"""Décharge complète du robot avec la vraie batterie (2,2 Ah) : consommation au cours du temps.

Se lance de n'importe où (bouton ▷ de VS Code ou "py longue_duree.py"). Calcul : quelques minutes.

Scénario :
  1. batterie pleine, appui sur START : le robot roule par cycles (PROFIL ci-dessous) ;
  2. à 25 % la carte coupe les moteurs, 3 s plus tard l'ESP32 éteint tout ;
  3. une minute après, on rappuie sur START : électronique seule (moteurs bloqués), mode économie ;
  4. à 10 % l'ESP32 éteint tout ; la batterie ne débite plus rien.

Résultats : longue_duree.csv (une ligne par seconde) et ../BMS_simple_consommation.svg (courbes).
Le profil de roulage et la consommation de l'ESP32 + GPS sont des ESTIMATIONS : à remplacer par
les valeurs mesurées sur le robot (courant affiché dans l'IHM).
"""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
os.chdir(ICI); sys.path.insert(0, ICI)
import csv, time
from sim import simulate
from circuit_v4 import build

CAPACITE_AH = 2.2            # pack 3S du robot (lire l'étiquette)
PROFIL = dict(               # un cycle de roulage (deux moteurs ensemble)
    roule_s=60,              # le robot roule 60 s...
    arret_s=30,              # ...puis s'arrête 30 s
    courant_a=1.5,           # courant des moteurs en roulant (estimation)
    demarrage_a=3.0,         # pointe au démarrage, pendant 1 s (estimation)
)
ATTENTE_RAPPUI_S = 60        # temps avant de rappuyer sur START après la coupure à 25 %
TX = 0.1                     # part du temps où le WiFi émet


def courant_moteurs(t):
    # les moteurs démarrent 1,5 s après l'appui sur START (le demi-pas évite que la pointe de 1 s
    # tombe entre deux points enregistrés, qui sont pris toutes les secondes)
    if t < 2.5:
        return 0.0
    c = PROFIL['roule_s'] + PROFIL['arret_s']
    u = (t - 2.5) % c
    if u >= PROFIL['roule_s']:
        return 0.0
    return PROFIL['courant_a'] + (PROFIL['demarrage_a'] - PROFIL['courant_a'] if u < 1 else 0.0)


p = dict(soc0=1.0, Qah=CAPACITE_AH, tx=TX, pas_sortie=1.0, appuis=[1],
         imot=courant_moteurs, ikick=lambda t: 0.0, ic={'g1': 12.5, 'gm': 12.5}, dvmax=0.3)

# suivi des événements : extinctions de l'ESP32, nouvel appui sur START, fin du calcul
ev = {'allume': False, 'extinctions': [], 'moteurs_coupes': None, 'fin': None}
build0 = build


def build_scenario(p):
    c, st = build0(p)
    prog_esp = p['apres_pas']

    def apres(V, t, h):
        prog_esp(V, t, h)
        allume = V('vout') > 3.0
        if ev['moteurs_coupes'] is None and t > 5 and V('vb') - V('gm') < 1 and allume:   # M4 ouvert par la carte
            ev['moteurs_coupes'] = (t, st['soc'])
        if ev['allume'] and not allume:
            ev['extinctions'].append((t, st['soc']))
            print(f"  extinction de l'ESP32 à {t/3600:.2f} h (charge {st['soc']*100:.1f} %)", flush=True)
            if len(ev['extinctions']) == 1:
                p['appuis'].append(t + ATTENTE_RAPPUI_S)
            else:
                ev['fin'] = t + 600          # encore 10 min pour montrer que plus rien ne consomme
        ev['allume'] = allume
        if ev['fin'] and t > ev['fin']:
            p['fin'] = True
    p['apres_pas'] = apres
    return c, st


print(f'Décharge complète, batterie {CAPACITE_AH} Ah (quelques minutes de calcul)...', flush=True)
t0 = time.time()
out, p = simulate(p, 14 * 3600, dt0=0.2, build_fn=build_scenario,
                  sonde=['vb', 'bm', 'vsw', 'vout', 'vmot', 'vit'])
print(f'durée calcul {time.time()-t0:.0f} s')

# grandeurs utiles : courant / puissance de la batterie, part des moteurs, énergie cumulée
lignes, e_wh, t_prec = [], 0.0, 0.0
for r in out:
    ubat = r['vb'] - r['bm']
    ibat = -r['irint']                                   # > 0 quand la batterie se décharge
    imot = courant_moteurs(r['t']) * min(max(r['vmot'] / 11, 0), 1.3) * r['vit'] if r['vmot'] > 1 else 0.0
    pbat = ubat * ibat
    e_wh += pbat * (r['t'] - t_prec) / 3600; t_prec = r['t']
    lignes.append(dict(t_h=r['t'] / 3600, charge_pct=r['soc'] * 100, u_batterie=ubat, u_12v_elec=r['vsw'],
                       u_moteurs=r['vmot'], u_3v3=r['vout'], i_batterie=ibat, i_moteurs=imot,
                       p_batterie=pbat, energie_wh=e_wh))
with open('longue_duree.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(lignes[0]), delimiter=';')
    w.writeheader()
    for L in lignes:
        w.writerow({k: f'{v:.4f}'.replace('.', ',') for k, v in L.items()})   # virgule : s'ouvre tel quel dans Excel FR

tm, sm = ev['moteurs_coupes'] or (0, 0)
print(f"moteurs coupés par la carte à {tm/3600:.2f} h (charge {sm*100:.1f} %)")
fin_roulage = [L for L in lignes if L['t_h'] <= tm / 3600]
if fin_roulage:
    L = fin_roulage[-1]
    print(f"en roulant : {L['energie_wh']:.1f} Wh consommés, courant moyen {L['energie_wh']/max(L['t_h'],1e-9)/11.5:.2f} A")
for k, (te, se) in enumerate(ev['extinctions']):
    print(f"extinction {k+1} : {te/3600:.2f} h, charge {se*100:.1f} %")
print(f"énergie totale tirée de la batterie : {e_wh:.1f} Wh ; courant à la fin : {lignes[-1]['i_batterie']*1e6:.1f} uA")

import pickle
pickle.dump((lignes, ev), open('longue_duree.pkl', 'wb'))   # pour redessiner sans recalculer
import courbes_conso
courbes_conso.dessiner(lignes, ev, os.path.join(ICI, '..', 'BMS_simple_consommation.svg'))
print('courbes : bms/BMS_simple_consommation.svg ; données : bms/verification/longue_duree.csv')
