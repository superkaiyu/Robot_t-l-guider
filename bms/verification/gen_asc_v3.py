"""Liste des composants du BMS v3 (utilisée par gen_asc_v3_cable.py, qui dessine le schéma câblé
bms/BMS_coupure_materielle_25pct.asc) + version de contrôle à étiquettes et comparaison avec la simulation.
Coupure MATÉRIELLE à 25 % (verrou moteurs + arrêt complet), redémarrage basse consommation par
START (électronique seule), arrêt total matériel à 10 %, ralentissement logiciel au-dessus de 90 %.
Connexions par étiquettes de net (FLAG) au bout d'un petit fil, comme gen_asc.py."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import json
from gen_asc import PINS, STUB, sans_accents

C = []
LARG = {'res': 144, 'cap': 144, 'diode': 144, 'npn': 208, 'pmos': 208, 'voltage': 208, 'bv': 288}
_pos = {'x': 0, 'y': 0}
def ligne(x, y):
    _pos['x'], _pos['y'] = x, y
def comp(sym, name, value, nets, spice=None, large=None):
    x, y = _pos['x'], _pos['y']
    dy = 16 if sym in ('cap', 'diode') else 0
    C.append((sym, name, x, y + dy, value, spice, nets))
    _pos['x'] += large or LARG[sym]

TL = 'I=5e-3/(1+exp(limit(-(V({r})-2.495)/0.001,-60,60)))*limit((V({k})-2)/0.5,0,1)+1e-9*V({k})'

# ---------------- 1) BATTERIE + CHARGEUR
ligne(96, 200)
comp('res', 'Rint', '0.15', {'1': 'vb', '2': 'bi'})
comp('bv', 'Bemf', 'V=ocv(V(soc))', {'+': 'bi', '-': '0'})
comp('bv', 'Bsoc', 'V=limit({SOC0}+idt(I(Rint))/{Qah*3600},0,1.1)', {'+': 'soc', '-': '0'}, large=480)
comp('voltage', 'Vchg', 'PWL(0 0 240 0 240.001 12.6 268 12.6 268.001 0)', {'+': 'vc', '-': '0'}, large=400)
comp('res', 'Rchg', '0.5', {'1': 'vc', '2': 'chgin'})
comp('diode', 'Dchg', 'DPW', {'A': 'chgin', 'K': 'chg'})
# ---------------- 2) ENTRÉE DE CHARGE (P-MOS dos à dos) + arrêt de charge par l'ESP32
ligne(96, 560)
comp('pmos', 'M2a', 'PM1', {'D': 'chg', 'G': 'cg', 'S': 'chs'})
comp('pmos', 'M2b', 'PM1', {'D': 'vb', 'G': 'cg', 'S': 'chs'})
comp('res', 'R20', '100k', {'1': 'chs', '2': 'cg'})
comp('res', 'R21', '47k', {'1': 'cg', '2': 'c5'})
comp('npn', 'Q5', 'BC547', {'C': 'c5', 'B': 'b5', 'E': '0'})
comp('res', 'R22', '47k', {'1': 'chgin', '2': 'b5'})
comp('res', 'R23', '100k', {'1': 'b5', '2': '0'})
comp('npn', 'Q7', 'BC547', {'C': 'b5', 'B': 'b7', 'E': '0'})
comp('res', 'R24', '10k', {'1': 'gchg', '2': 'b7'})
comp('res', 'R25', '100k', {'1': 'b7', '2': '0'})
comp('voltage', 'Vchgstop', '0', {'+': 'gchg', '-': '0'})
comp('res', 'R31', '100k', {'1': 'chgin', '2': 'chgdet'})
comp('res', 'R32', '22k', {'1': 'chgdet', '2': '0'})
# ---------------- 3) SURTENSION MATÉRIELLE (TL431 + M3)
ligne(96, 920)
comp('res', 'R26', '1.05Meg', {'1': 'vb', '2': 'r1'})
comp('res', 'R27', '100k', {'1': 'r1', '2': '0'})
comp('res', 'R28', '680k', {'1': 'chgin', '2': 'r1'})
comp('cap', 'Cref', '10n', {'1': 'r1', '2': '0'})
comp('bv', 'B_TL431', TL.format(r='r1', k='k1'), {'+': 'k1', '-': '0'}, large=560)
comp('res', 'R30', '10k', {'1': 'g3', '2': 'k1'})
comp('res', 'R29', '10k', {'1': 'chs', '2': 'g3'})
comp('pmos', 'M3', 'PM2', {'D': 'cg', 'G': 'g3', 'S': 'chs'})
# ---------------- 4) INTERRUPTEUR PRINCIPAL + MAINTIEN + MESURE DU COURANT
ligne(96, 1280)
comp('pmos', 'M1', 'PM1', {'D': 'vsh', 'G': 'g1', 'S': 'vb'})
comp('res', 'R7', '100k', {'1': 'vb', '2': 'g1'})
comp('res', 'R6', '4.7k', {'1': 'g1', '2': 'c2'})
comp('npn', 'Q2', 'BC547', {'C': 'c2', 'B': 'b2', 'E': '0'})
comp('res', 'R13', '47k', {'1': 'h', '2': 'b2'})
comp('res', 'R14', '100k', {'1': 'b2', '2': '0'})
comp('cap', 'C2', '22u', {'1': 'h', '2': '0'})
comp('res', 'R15', '100k', {'1': 'h', '2': '0'})
comp('voltage', 'Vstart', 'PWL(0 0 1 0 1.001 12 2.5 12 2.501 0 40 0 40.001 12 41.5 12 41.501 0 235 0 235.001 12 236.5 12 236.501 0 275 0 275.001 12 276.5 12 276.501 0)', {'+': 'st0', '-': '0'}, large=400)
comp('res', 'R10', '22k', {'1': 'st0', '2': 'st'})
comp('diode', 'D5', 'DSK', {'A': 'st', 'K': 'h'})
comp('bv', 'Bhold', 'V=3.3*V(en)', {'+': 'hg0', '-': '0'})
comp('res', 'R16', '1k', {'1': 'hg0', '2': 'hg'})
comp('diode', 'D6', 'DSK', {'A': 'hg', 'K': 'h'})
comp('res', 'Rsh', '0.01', {'1': 'vsh', '2': 'vsw'})
comp('bv', 'B_INA180', 'V=limit(20*(V(vsh)-V(vsw)),0,3.3)*V(en)', {'+': 'ima', '-': '0'}, large=400)
# ---------------- 5) SURVEILLANCE MATÉRIELLE (alimentée par Mt seulement quand M1 est fermé)
ligne(96, 1640)
comp('pmos', 'Mt', 'PM2', {'D': 'vtop', 'G': 'g1', 'S': 'vb'})
comp('res', 'Rt', '12.1k', {'1': 'vtop', '2': 'r10'})
comp('res', 'Rm', '210', {'1': 'r10', '2': 'r25'})
comp('res', 'Rb', '4.7k', {'1': 'r25', '2': '0'})
comp('res', 'Ri', '16.2k', {'1': 'ima', '2': 'r10'})
comp('cap', 'Cm', '100n', {'1': 'r10', '2': '0'})
comp('res', 'R35', '10k', {'1': 'vtop', '2': 'k10'})
comp('bv', 'U10', TL.format(r='r10', k='k10'), {'+': 'k10', '-': '0'}, large=560)
comp('res', 'R36', '10k', {'1': 'vtop', '2': 'k25'})
comp('bv', 'U25', TL.format(r='r25', k='k25'), {'+': 'k25', '-': '0'}, large=560)
# ---------------- 6) VERROU MOTEURS 25 % (alimenté par la batterie, ~20 uA quand il est posé)
ligne(96, 2000)
comp('res', 'R41', '470k', {'1': 'k25', '2': 'nset'})
comp('cap', 'Cset', '4.7u', {'1': 'nset', '2': '0'})
comp('res', 'Rset', '220k', {'1': 'nset', '2': '0'})
comp('diode', 'Dset', 'DI', {'A': 'nset', 'K': 'ns2'})
comp('res', 'Rn', '100k', {'1': 'ns2', '2': 'nb'})
comp('res', 'Rnb', '100k', {'1': 'nb', '2': '0'})
comp('npn', 'Q8', 'BC547', {'C': 'lkn', 'B': 'nb', 'E': '0'})
comp('res', 'Ra', '1Meg', {'1': 'vb', '2': 'lkn'})
comp('pmos', 'M5', 'PM2', {'D': 'lk', 'G': 'lkn', 'S': 'vb'})
comp('res', 'Rfb', '1Meg', {'1': 'lk', '2': 'nb'})
comp('res', 'R33', '100k', {'1': 'chgin', '2': 'b9'})
comp('res', 'R34', '47k', {'1': 'b9', '2': '0'})
comp('npn', 'Q9', 'BC547', {'C': 'nb', 'B': 'b9', 'E': '0'})
# ---------------- 7) ARRÊT COMPLET : front du verrou (25 %) ou U10 (10 %) -> Qk vide le maintien
ligne(96, 2360)
comp('cap', 'Ce', '4.7u', {'1': 'lk', '2': 'ke'})
comp('diode', 'Dce', 'DSK', {'A': '0', 'K': 'ke'})
comp('res', 'Rce', '100k', {'1': 'ke', '2': 'kb'})
comp('res', 'R40', '4.7k', {'1': 'k10', '2': 'd10'})
comp('diode', 'D10', 'DSK', {'A': 'd10', 'K': 'kc'})
comp('cap', 'Ck', '47u', {'1': 'kc', '2': '0'})
comp('res', 'Rkc', '100k', {'1': 'kc', '2': 'kb'})
comp('res', 'Rkb', '22k', {'1': 'kb', '2': '0'})
comp('npn', 'Qk', 'BC547', {'C': 'h', 'B': 'kb', 'E': '0'})
# ---------------- 8) INTERRUPTEUR DES MOTEURS M4 (ouvert tant que le verrou est posé)
ligne(96, 2720)
comp('pmos', 'M4', 'PM1', {'D': 'vmot', 'G': 'gm', 'S': 'vsw'})
comp('res', 'Rgm', '100k', {'1': 'vsw', '2': 'gm'})
comp('res', 'R42', '4.7k', {'1': 'gm', '2': 'c10'})
comp('npn', 'Q10', 'BC547', {'C': 'c10', 'B': 'b10', 'E': '0'})
comp('res', 'R43', '100k', {'1': 'vsw', '2': 'b10'})
comp('res', 'R44', '100k', {'1': 'b10', '2': '0'})
comp('npn', 'Q11', 'BC547', {'C': 'b10', 'B': 'b11', 'E': '0'})
comp('res', 'R45', '1Meg', {'1': 'lk', '2': 'b11'})
comp('res', 'R46', '1Meg', {'1': 'b11', '2': '0'})
comp('cap', 'Cmot', '220u', {'1': 'vmot', '2': '0'}, spice='Rser=0.05')
comp('res', 'R47', '100k', {'1': 'vmot', '2': 'msen'})
comp('res', 'R48', '22k', {'1': 'msen', '2': '0'})
# ---------------- 9) CHARGES (moteurs sur vmot ; buck 3,3 V + ESP32 + GPS sur vsw)
ligne(96, 3080)
comp('cap', 'Cin', '470u', {'1': 'vsw', '2': '0'}, spice='Rser=0.05')
comp('res', 'R9', '10k', {'1': 'vsw', '2': '0'})
comp('bv', 'Bmot', 'I=MOT*(V(imot)+V(ikick))*limit(V(vmot)/11,0,1.3)*V(vit)', {'+': 'vmot', '-': '0'}, large=480)
comp('bv', 'Bbuck', 'I=ESP*(0.469+0.825*V(tx))*V(en)/limit(V(vsw),3,20)', {'+': 'vsw', '-': '0'}, large=448)
comp('bv', 'Ben', 'V=1/(1+exp(limit(-3*(V(vsw)-4.5),-40,40)))', {'+': 'en', '-': '0'}, large=400)
comp('bv', 'B33', 'V=3.3*V(en)-0.08*ESP*(0.125+0.22*V(tx))', {'+': 'vout', '-': '0'}, large=400)
comp('cap', 'Cout', '100u', {'1': 'vout', '2': '0'}, spice='Rser=0.05')
comp('bv', 'Besp', 'I=ESP*(0.125+0.22*V(tx))*limit(V(vout)/3.3,0,1)', {'+': 'vout', '-': '0'}, large=448)
comp('res', 'R1', '30k', {'1': 'vsw', '2': 'adc'})
comp('res', 'R2', '10k', {'1': 'adc', '2': '0'})
comp('cap', 'Cadc', '100n', {'1': 'adc', '2': '0'})
# ---------------- 10) MODÈLE DU PROGRAMME (robot.ino) + SCÉNARIO
ligne(96, 3440)
comp('bv', 'Bvest', 'V=4*V(adc)+5*V(ima)*{RCOMP}', {'+': 'vest', '-': '0'})
comp('res', 'Rf', '10k', {'1': 'vest', '2': 'vfil'})
comp('cap', 'Cf', '10u', {'1': 'vfil', '2': '0'})
comp('bv', 'Bvit', 'V=V(en)*(1-0.5/(1+exp(limit(-60*(V(vfil)-{VC90}),-60,60))))', {'+': 'vit', '-': '0'}, large=560)
comp('voltage', 'Vmot', 'PWL(0 0 2 0 2.01 2)', {'+': 'imot', '-': '0'}, large=288)
comp('voltage', 'Vkick', 'PULSE(0 4 2 10m 300m 1u 5)', {'+': 'ikick', '-': '0'}, large=288)
comp('voltage', 'Vtx', 'PULSE(0 1 0.02 0.5m 0.5m 4m 40m)', {'+': 'tx', '-': '0'}, large=288)

TEXTS = [
    (96, 16, 3, ";BMS 3S Li-ion v3 : COUPURE MATÉRIELLE à 25 %, redémarrage basse consommation (électronique seule), arrêt total à 10 %"),
    (96, 56, 2, ";Capacité ACCÉLÉRÉE (Qah = 0,02 Ah) pour tout voir en 300 s. Courbes conseillées : V(vb) V(vsw) V(vmot) V(soc) V(lk) I(Rint)"),
    (96, 128, 3, ';1) BATTERIE + CHARGEUR (Dchg : la batterie ne peut pas revenir dans la prise)'),
    (96, 488, 3, ";2) ENTRÉE DE CHARGE : Q5 ferme M2a/M2b si un chargeur est branché ; l'ESP32 peut arrêter la charge (Vchgstop = GPIO40) ; chargeur présent -> R31/R32 -> GPIO7"),
    (96, 848, 3, ';3) PROTECTION SURTENSION MATÉRIELLE : coupe la charge au-dessus de 12,75 V (4,25 V/cellule)'),
    (96, 1208, 3, ";4) INTERRUPTEUR PRINCIPAL M1 : START (bouton) puis maintien par l'ESP32 (Bhold = GPIO47). Courant : shunt 10 mohm + INA180A1 (0,2 V/A -> GPIO2)"),
    (96, 1568, 3, ';5) SURVEILLANCE MATÉRIELLE : U25 et U10 (TL431) comparent la tension batterie COMPENSÉE (V + 0,15 ohm x I, via Ri) à 25 % et 10 %. Mt ne les alimente que robot allumé (0 uA éteint)'),
    (96, 1928, 3, ';6) VERROU MOTEURS : posé par U25 (après 0,6 s), tenu par la batterie, levé seulement quand on branche le chargeur (Q9)'),
    (96, 2288, 3, ';7) ARRÊT COMPLET : le front montant du verrou (25 %, une seule fois) ou U10 (10 %, à chaque démarrage) allume Qk, qui vide le maintien h'),
    (96, 2648, 3, ';8) INTERRUPTEUR MOTEURS M4 : ouvert dès que le verrou est posé ; V(msen) -> GPIO6 dit à l ESP32 si les moteurs sont alimentés'),
    (96, 3008, 3, ';9) CHARGES : moteurs (sur vmot), buck 3,3 V + ESP32 + GPS (sur vsw) ; pont R1/R2 -> GPIO1'),
    (96, 3368, 3, ';10) MODÈLE DU PROGRAMME (ralentit à 50 % au-dessus de 90 %) + SCÉNARIO'),
    (96, 3700, 3, ';SCÉNARIO (300 s)'),
    (96, 3740, 2, ';1 s START : robot complet. Batterie > 90 % -> le programme ralentit les moteurs (courant divisé par 2) jusqu à ~8 s.'),
    (96, 3772, 2, ';~29 s : la tension compensée passe sous 25 % -> 0,6 s plus tard le verrou se pose : moteurs coupés NET (M4) et robot éteint (M1).'),
    (96, 3804, 2, ';40 s START : redémarrage BASSE CONSOMMATION (~50 mA) : ESP32 + WiFi + IHM, mais M4 reste ouvert (verrou matériel).'),
    (96, 3836, 2, ';~219 s : 10 % -> U10 coupe tout. 235 s START : le robot s allume < 1 s puis se recoupe (refus matériel).'),
    (96, 3868, 2, ';240-268 s chargeur 12,6 V : Q9 lève le verrou. 275 s START : les moteurs repartent ; nouvelle coupure à 25 % vers 289 s.'),
    (96, 3900, 2, ';Robot éteint et verrouillé : ~40 uA pris à la batterie (verrou ~20 uA + pont surtension ~10 uA).'),
    (96, 3956, 3, ';DIRECTIVES SPICE (ne pas toucher)'),
]
DIRECTIVES = [
    '.param Qah=0.02 SOC0=1 MOT=1 ESP=1 RCOMP=0.18 VC90=12.291 ; VC90 = ocv(90 %)',
    '.func ocv(s) {3*(3.61+0.1244*limit(s,0,1.1)+0.463*limit(s,0,1.1)**2-0.6086*exp(-limit(s,0,1.1)/0.0626))}',
    '.model BC547 NPN(Is=1e-14 Bf=250 Br=5 Vaf=100 Cje=10p Cjc=5p Rb=10 Rc=1)',
    '.model PM1 PMOS(Level=1 Vto=-3 Kp=8 Lambda=0.01 Cgso=2n Cgdo=1n Is=1e-12)',
    '.model PM2 PMOS(Level=1 Vto=-1.7 Kp=0.2 Cgso=50p Cgdo=20p Is=1e-14)',
    '.model DSK D(Is=1e-8 N=1.05 Rs=0.5 Cjo=10p)',
    '.model DPW D(Is=5e-6 N=1.1 Rs=0.02 Cjo=200p)',
    '.model DI D(Is=1e-14 N=1)',
    '.ic V(h)=0 V(vsw)=0 V(vmot)=0 V(g1)=12.5 V(lkn)=12.5 V(lk)=0 V(kc)=0 V(nset)=0',
    '.options gmin=1e-10 reltol=0.003',
    '.tran 0 300 0 5m',
]

def generer(chemin):
    lignes = ['Version 4', 'SHEET 1 4200 4400']
    wires, flags, syms = [], [], []
    for sym, name, x, y, value, spice, nets in C:
        for pin, net in nets.items():
            px, py = PINS[sym][pin]; dx, dy = STUB[sym][pin]
            ax, ay = x + px, y + py; bx, by = ax + dx, ay + dy
            wires.append(f'WIRE {ax} {ay} {bx} {by}')
            flags.append(f'FLAG {bx} {by} {net}')
        s = [f'SYMBOL {sym} {x} {y} R0', f'SYMATTR InstName {name}', f'SYMATTR Value {value}']
        if sym in ('res', 'cap'):
            s[1:1] = ['WINDOW 0 36 40 Left 2', 'WINDOW 3 36 76 Left 2']
        if sym in ('bv', 'voltage') and len(value) > 30:
            s[1:1] = ['WINDOW 0 24 40 Left 2', 'WINDOW 3 24 120 Left 2']
        if spice:
            s.append(f'SYMATTR SpiceLine {spice}')
        syms += s
    lignes += wires + flags + syms
    for (x, y, taille, txt) in TEXTS:
        lignes.append(f'TEXT {x} {y} Left {taille} {txt}')
    y = 3996
    for d in DIRECTIVES:
        lignes.append(f'TEXT 96 {y} Left 2 !{d}'); y += 32
    contenu = '\n'.join(lignes) + '\n'
    open(chemin, 'w', encoding='ascii', errors='strict', newline='\r\n').write(sans_accents(contenu))

def valeur(v):
    m = {'Meg': 1e6, 'k': 1e3, 'u': 1e-6, 'n': 1e-9, 'p': 1e-12, 'm': 1e-3}
    for s, f in m.items():
        if v.endswith(s):
            return float(v[:-len(s)]) * f
    return float(v)

def comparer_avec_simulation():
    """Le schéma doit être EXACTEMENT le circuit simulé par circuit_v3.py (hors capacités parasites)."""
    from circuit_v3 import build
    from sim import pulse
    c, _ = build(dict(soc0=1, vchg=lambda t: 0, vstart=lambda t: 0, imot=lambda t: 0, ikick=lambda t: 0, tx=0.1))
    nom = {v: k for k, v in c.nodes.items()}; nom[-1] = '0'
    sim = []
    for e in c.el:
        k = e[0]
        if k == 'R': sim.append(('R', frozenset((nom[e[1]], nom[e[2]])), round(e[3], 6)))
        elif k == 'C' and e[3] >= 1e-9 and not (e[3] in (2e-9, 4e-9)): sim.append(('C', frozenset((nom[e[1]], nom[e[2]])), round(e[3], 12)))
        elif k == 'D': sim.append(('D', (nom[e[1]], nom[e[2]])))
        elif k == 'NPN': sim.append(('Q', (nom[e[1]], nom[e[2]], nom[e[3]])))
        elif k == 'PM': sim.append(('M', (nom[e[1]], nom[e[2]], nom[e[3]]), 'PM2' if len(e) > 4 else 'PM1'))
    sch = []
    for sym, name, x, y, value, spice, n in C:
        if sym == 'res': sch.append(('R', frozenset((n['1'], n['2'])), round(valeur(value), 6)))
        elif sym == 'cap' and 'vout' not in n.values(): sch.append(('C', frozenset((n['1'], n['2'])), round(valeur(value), 12)))
        elif sym == 'diode': sch.append(('D', (n['A'], n['K'])))
        elif sym == 'npn': sch.append(('Q', (n['C'], n['B'], n['E'])))
        elif sym == 'pmos': sch.append(('M', (n['D'], n['G'], n['S']), value))
    # Cout (sortie 3,3 V) n'est pas dans la simulation Python : le buck y est modélisé par sa puissance sur vsw
    from collections import Counter
    a, b = Counter(sim), Counter(sch)
    manque, enplus = a - b, b - a
    print('composants simulés absents du schéma :', dict(manque) or 'aucun')
    print('composants du schéma absents de la simulation :', dict(enplus) or 'aucun')
    return not manque and not enplus

if __name__ == '__main__':
    # Sans argument : écrit schema_etiquettes.asc (version à étiquettes) et attendu_v3.json à côté de ce script.
    # Le schéma officiel, entièrement câblé, est écrit par gen_asc_v3_cable.py.
    asc = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ICI, 'schema_etiquettes.asc')   # version à étiquettes (contrôle)
    att = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(ICI, 'attendu_v3.json')
    os.chdir(ICI)
    generer(asc)
    json.dump({name: nets for (sym, name, x, y, value, spice, nets) in C}, open(att, 'w'), indent=0)
    print(f'{len(C)} composants écrits dans {os.path.normpath(asc)}')
    ok = comparer_avec_simulation()
    sys.exit(0 if ok else 1)
