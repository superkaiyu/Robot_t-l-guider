"""Génère le schéma LTspice du BMS hybride (bms/BMS_hybride_25pct.asc) et le netlist attendu.
Les connexions passent par des étiquettes de net (FLAG) au bout d'un petit fil, pour éviter
toute connexion involontaire entre fils."""
import json, sys

# Broches des symboles LTspice standard, en orientation R0 (relevées sur le fichier d'origine)
PINS = {
    'res':     {'1': (16, 16), '2': (16, 96)},
    'cap':     {'1': (16, 0), '2': (16, 64)},
    'voltage': {'+': (0, 16), '-': (0, 96)},
    'bv':      {'+': (0, 16), '-': (0, 96)},
    'diode':   {'A': (16, 0), 'K': (16, 64)},
    'npn':     {'C': (64, 0), 'B': (0, 48), 'E': (64, 96)},
    'pmos':    {'D': (48, 0), 'G': (0, 80), 'S': (48, 96)},
}
# Direction du petit fil de sortie de chaque broche (dx, dy)
STUB = {
    'res': {'1': (0, -16), '2': (0, 16)}, 'cap': {'1': (0, -16), '2': (0, 16)},
    'voltage': {'+': (0, -16), '-': (0, 16)}, 'bv': {'+': (0, -16), '-': (0, 16)},
    'diode': {'A': (0, -16), 'K': (0, 16)},
    'npn': {'C': (0, -16), 'B': (-32, 0), 'E': (0, 16)},
    'pmos': {'D': (0, -16), 'G': (-32, 0), 'S': (0, 16)},
}

C = []  # (symbole, nom, x, y, valeur, spiceline, {broche: net})
def comp(sym, name, x, y, value, nets, spice=None):
    C.append((sym, name, x, y, value, spice, nets))

# ---------------- 1) BATTERIE (modèle de l'utilisateur, charge accélérée)
comp('res', 'Rint', 160, 200, '0.15', {'1': 'vb', '2': 'bi'})
comp('bv', 'Bemf', 176, 400, 'V=ocv(V(soc))', {'+': 'bi', '-': '0'})
comp('bv', 'Bsoc', 400, 400, 'V=limit({SOC0}+idt(I(Rint))/{Qah*3600},0,1.1)', {'+': 'soc', '-': '0'})
# ---------------- 2) CHARGEUR (défectueux pour le test : 12,6 V qui dérive jusqu'à 14 V)
comp('voltage', 'Vchg', 640, 400, 'PWL(0 12.6 20 14 25 14 25.001 0)', {'+': 'vc', '-': '0'})
comp('res', 'Rchg', 784, 200, '0.5', {'1': 'vc', '2': 'chg'})
# ---------------- 3) ENTRÉE DE CHARGE : 2 P-MOS dos à dos (sources communes) + autorisation
comp('pmos', 'M2a', 1040, 192, 'PM1', {'D': 'chg', 'G': 'cg', 'S': 'chs'})
comp('pmos', 'M2b', 1232, 192, 'PM1', {'D': 'vb', 'G': 'cg', 'S': 'chs'})
comp('res', 'R20', 1408, 176, '100k', {'1': 'chs', '2': 'cg'})
comp('res', 'R21', 1552, 176, '47k', {'1': 'cg', '2': 'c5'})
comp('npn', 'Q5', 1712, 176, 'BC547', {'C': 'c5', 'B': 'b5', 'E': '0'})
comp('res', 'R22', 1904, 176, '47k', {'1': 'chg', '2': 'b5'})
comp('res', 'R23', 2048, 176, '100k', {'1': 'b5', '2': '0'})
comp('npn', 'Q7', 2208, 176, 'BC547', {'C': 'b5', 'B': 'b7', 'E': '0'})
comp('res', 'R24', 2400, 176, '10k', {'1': 'gchg', '2': 'b7'})
comp('res', 'R25', 2544, 176, '100k', {'1': 'b7', '2': '0'})
comp('voltage', 'Vchgstop', 2688, 176, '0', {'+': 'gchg', '-': '0'})
# chargeur présent ? pont 100k / 22k -> GPIO7 (ADC) : 12,6 V donne 2,27 V
comp('res', 'R31', 2400, 528, '100k', {'1': 'chg', '2': 'chgdet'})
comp('res', 'R32', 2544, 528, '22k', {'1': 'chgdet', '2': '0'})
# ---------------- 4) PROTECTION SURTENSION MATÉRIELLE : TL431 + petit P-MOS M3
comp('res', 'R26', 1040, 528, '1.05Meg', {'1': 'vb', '2': 'r1'})
comp('res', 'R27', 1184, 528, '100k', {'1': 'r1', '2': '0'})
comp('res', 'R28', 1328, 528, '680k', {'1': 'chg', '2': 'r1'})
comp('cap', 'Cref', 1472, 544, '10n', {'1': 'r1', '2': '0'})
comp('bv', 'B_TL431', 1648, 528, 'I=5e-3/(1+exp(limit(-(V(r1)-2.495)/0.001,-60,60)))*limit((V(k1)-2)/0.5,0,1)+1e-9*V(k1)', {'+': 'k1', '-': '0'})
comp('res', 'R30', 1824, 528, '10k', {'1': 'g3', '2': 'k1'})
comp('res', 'R29', 1968, 528, '10k', {'1': 'chs', '2': 'g3'})
comp('pmos', 'M3', 2160, 528, 'PM2', {'D': 'cg', 'G': 'g3', 'S': 'chs'})
# ---------------- 5) INTERRUPTEUR PRINCIPAL + MAINTIEN (START ou ESP32)
comp('pmos', 'M1', 208, 880, 'PM1', {'D': 'vsh', 'G': 'g1', 'S': 'vb'})
comp('res', 'R7', 384, 864, '100k', {'1': 'vb', '2': 'g1'})
comp('res', 'R6', 528, 864, '4.7k', {'1': 'g1', '2': 'c2'})
comp('npn', 'Q2', 688, 864, 'BC547', {'C': 'c2', 'B': 'b2', 'E': '0'})
comp('res', 'R13', 880, 864, '47k', {'1': 'h', '2': 'b2'})
comp('res', 'R14', 1024, 864, '100k', {'1': 'b2', '2': '0'})
comp('cap', 'C2', 1168, 880, '22u', {'1': 'h', '2': '0'})
comp('res', 'R15', 1312, 864, '100k', {'1': 'h', '2': '0'})
comp('voltage', 'Vstart', 1456, 864, 'PULSE(0 12 27 1m 1m 1.5 103)', {'+': 'st0', '-': '0'})
comp('res', 'R10', 1600, 864, '4.7k', {'1': 'st0', '2': 'st'})
comp('diode', 'D5', 1744, 880, 'DSK', {'A': 'st', 'K': 'h'})
comp('bv', 'Bhold', 1888, 864, 'V=3.3*V(en)/(1+exp(limit(-20*(V(okd)-1.3),-60,60)))', {'+': 'hg0', '-': '0'})
comp('res', 'R16', 2112, 864, '1k', {'1': 'hg0', '2': 'hg'})
comp('diode', 'D6', 2256, 880, 'DSK', {'A': 'hg', 'K': 'h'})
# ---------------- 6) MESURE DU COURANT (shunt 10 mohm + INA180A2, gain 50)
comp('res', 'Rsh', 2448, 864, '0.01', {'1': 'vsh', '2': 'vsw'})
comp('bv', 'B_INA180', 2592, 864, 'V=limit(50*(V(vsh)-V(vsw)),0,3.3)', {'+': 'ima', '-': '0'})
# ---------------- 7) CHARGES SUR vsw (moteurs, buck 3,3 V, ESP32/GPS)
comp('cap', 'Cin', 160, 1232, '470u', {'1': 'vsw', '2': '0'}, spice='Rser=0.05')
comp('res', 'R9', 304, 1216, '10k', {'1': 'vsw', '2': '0'})
comp('bv', 'Bmot', 448, 1216, 'I=MOT*(V(imot)+V(ikick)+V(istall))*limit(V(vsw)/11,0,1.3)*V(ok)', {'+': 'vsw', '-': '0'})
comp('bv', 'Bbuck', 768, 1216, 'I=ESP*(0.469+0.825*V(tx))*V(en)/limit(V(vsw),3,20)', {'+': 'vsw', '-': '0'})
comp('bv', 'Ben', 1088, 1216, 'V=1/(1+exp(limit(-3*(V(vsw)-4.5),-40,40)))', {'+': 'en', '-': '0'})
comp('bv', 'B33', 1408, 1216, 'V=3.3*V(en)-0.08*ESP*(0.125+0.22*V(tx))', {'+': 'vout', '-': '0'})
comp('cap', 'Cout', 1632, 1232, '100u', {'1': 'vout', '2': '0'}, spice='Rser=0.05')
comp('bv', 'Besp', 1776, 1216, 'I=ESP*(0.125+0.22*V(tx))*limit(V(vout)/3.3,0,1)', {'+': 'vout', '-': '0'})
# ---------------- 8) MESURE DE TENSION POUR L'ESP32 (pont sur vsw : rien ne consomme robot éteint)
comp('res', 'R1', 2096, 1216, '30k', {'1': 'vsw', '2': 'adc'})
comp('res', 'R2', 2240, 1216, '10k', {'1': 'adc', '2': '0'})
comp('cap', 'Cadc', 2384, 1232, '100n', {'1': 'adc', '2': '0'})
# ---------------- 9) MODÈLE DU PROGRAMME DE L'ESP32 (ce que fait robot.ino)
comp('bv', 'Bvest', 176, 1568, 'V=4*V(adc)+2*V(ima)*{RCOMP}', {'+': 'vest', '-': '0'})
comp('res', 'Rf', 400, 1552, '10k', {'1': 'vest', '2': 'vfil'})
comp('cap', 'Cf', 544, 1568, '30u', {'1': 'vfil', '2': '0'})
comp('bv', 'Bok', 688, 1568, 'V=V(en)/(1+exp(limit(-60*(V(vfil)-({VC25}+(1-V(okf))*({VC30}-{VC25}))),-60,60)))', {'+': 'ok', '-': '0'})
comp('res', 'Rokf', 1008, 1552, '1k', {'1': 'ok', '2': 'okf'})
comp('cap', 'Cokf', 1152, 1568, '10u', {'1': 'okf', '2': '0'})
comp('bv', 'Bod', 1296, 1568, 'V=3.3*V(ok)', {'+': 'od0', '-': '0'})
comp('diode', 'Ddel', 1488, 1584, 'DI', {'A': 'od0', 'K': 'okd'})
comp('cap', 'Cdel', 1632, 1568, '100u', {'1': 'okd', '2': '0'})
comp('res', 'Rdel', 1776, 1552, '50k', {'1': 'okd', '2': '0'})
# ---------------- 10) SCÉNARIO DE TEST
comp('voltage', 'Vmot', 2032, 1552, 'PULSE(0 2 30 10m 10m 12 20)', {'+': 'imot', '-': '0'})
comp('voltage', 'Vkick', 2224, 1552, 'PULSE(0 4 30 10m 300m 1u 20)', {'+': 'ikick', '-': '0'})
comp('voltage', 'Vstall', 2416, 1552, 'PULSE(0 4 70 10m 10m 1.5 1000)', {'+': 'istall', '-': '0'})
comp('voltage', 'Vtx', 2608, 1552, 'PULSE(0 1 0.02 0.5m 0.5m 4m 40m)', {'+': 'tx', '-': '0'})

TEXTS = [
    (96, 16, 3, ';BMS hybride 3S Li-ion : surtension coupée par des composants (TL431), sous-tension et marche/arrêt commandés par l\'ESP32'),
    (96, 56, 2, ';Batterie utilisable de 100 % a 25 %. Capacité ACCÉLÉRÉE (Qah = 0,05 Ah) pour tout voir en 150 s. Courbes : V(vb) V(vsw) V(soc) V(chg) V(h) V(ok) I(Rint)'),
    (96, 128, 3, ';1) BATTERIE'), (608, 128, 3, ';2) CHARGEUR'), (992, 112, 3, ';3) ENTRÉE DE CHARGE (P-MOS dos à dos) + ARRÊT DE CHARGE PAR L\'ESP32 (Vchgstop)'),
    (992, 464, 3, ';4) PROTECTION SURTENSION MATÉRIELLE : coupe la charge à 12,75 V (4,25 V/cellule)'), (2336, 464, 3, ';CHARGEUR PRÉSENT -> GPIO7'),
    (96, 784, 3, ';5) INTERRUPTEUR PRINCIPAL : bouton START, puis maintien par l\'ESP32 (Bhold = broche GPIO47)'),
    (2400, 784, 3, ';6) MESURE DU COURANT'),
    (96, 1136, 3, ';7) CHARGES : moteurs, buck 3,3 V, ESP32 + GPS'), (2048, 1136, 3, ';8) MESURE TENSION -> GPIO1'),
    (96, 1488, 3, ';9) MODÈLE DU PROGRAMME ESP32 : coupe à 25 %, refuse de redémarrer sous 30 %'),
    (1984, 1488, 3, ';10) SCÉNARIO'),
    (96, 1760, 3, ';COMMENT ÇA MARCHE'),
    (96, 1800, 2, ';1. Charge : Q5 voit le chargeur et ferme M2a/M2b. Le TL431 surveille la batterie (R26/R27) : au-dessus de 12,75 V il allume M3, qui bloque M2a/M2b.'),
    (96, 1832, 2, ';2. R28 (depuis le chargeur) maintient la coupure tant que le mauvais chargeur reste branché ; elle se lève quand on le débranche. Un bon chargeur (12,6 V) ne la déclenche jamais.'),
    (96, 1864, 2, ';3. L\'ESP32 peut aussi arrêter la charge (Vchgstop -> Q7 = GPIO40), mais ne peut PAS annuler la protection matérielle.'),
    (96, 1896, 2, ';4. Marche : START charge C2 -> Q2 conduit -> M1 ferme -> l\'ESP32 démarre et tient C2 par D6 (GPIO47). C2 garde le robot allumé pendant un reset de l\'ESP32.'),
    (96, 1928, 2, ';5. L\'ESP32 mesure la tension (R1/R2 -> GPIO1) et le courant (shunt + INA180 -> GPIO2) : charge estimée = table(tension + courant x 0,18 ohm).'),
    (96, 1960, 2, ';6. A 25 % : moteurs bloqués, puis GPIO47 relâché -> C2 se vide -> M1 s\'ouvre -> tout s\'éteint. START sous 30 % : l\'ESP32 refuse et se recoupe.'),
    (96, 1992, 2, ';7. Robot éteint : la carte ne prend que ~10 µA à la batterie (pont R26/R27).'),
    (96, 2048, 3, ';DIRECTIVES SPICE (ne pas toucher)'),
]
DIRECTIVES = [
    '.param Qah=0.05 SOC0=0.97 MOT=1 ESP=1 RCOMP=0.18',
    '.param VC25=10.976 VC30=11.052 ; ocv(25 %) et ocv(30 %) de la fonction ci-dessous',
    '.func ocv(s) {3*(3.61+0.1244*limit(s,0,1.1)+0.463*limit(s,0,1.1)**2-0.6086*exp(-limit(s,0,1.1)/0.0626))}',
    '.model BC547 NPN(Is=1e-14 Bf=250 Br=5 Vaf=100 Cje=10p Cjc=5p Rb=10 Rc=1)',
    '.model PM1 PMOS(Level=1 Vto=-3 Kp=8 Lambda=0.01 Cgso=2n Cgdo=1n Is=1e-12)',
    '.model PM2 PMOS(Level=1 Vto=-1.7 Kp=0.2 Cgso=50p Cgdo=20p Is=1e-14)',
    '.model DSK D(Is=1e-8 N=1.05 Rs=0.5 Cjo=10p)',
    '.model DI D(Is=1e-14 N=1)',
    '.ic V(h)=0 V(vsw)=0 V(g1)=12.5',
    '.options gmin=1e-10 reltol=0.003 method=gear',
    '.tran 0 150 0 2m',
]

def generer(chemin):
    lignes = ['Version 4', 'SHEET 1 2900 2500']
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
    y = 2088
    for d in DIRECTIVES:
        lignes.append(f'TEXT 96 {y} Left 2 !{d}'); y += 32
    # LTspice lit les fichiers en UTF-8 ou en ANSI ; on évite les accents dans le fichier pour être sûr
    contenu = '\n'.join(lignes) + '\n'
    open(chemin, 'w', encoding='ascii', errors='strict', newline='\r\n').write(sans_accents(contenu))

def sans_accents(t):
    import unicodedata
    t = t.replace('µ', 'u').replace('Ω', 'ohm').replace('’', "'")
    return ''.join(ch for ch in unicodedata.normalize('NFKD', t) if not unicodedata.combining(ch))

if __name__ == '__main__':
    generer(sys.argv[1])
    attendu = {name: nets for (sym, name, x, y, value, spice, nets) in C}
    json.dump(attendu, open(sys.argv[2], 'w'), indent=0)
    print(f'{len(C)} composants écrits dans {sys.argv[1]}')
