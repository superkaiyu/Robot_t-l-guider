"""Schéma LTspice du BMS v3 ENTIÈREMENT CÂBLÉ : bms/BMS_coupure_materielle_25pct.asc.
Mêmes composants et mêmes valeurs que gen_asc_v3.py (donc que la simulation circuit_v3.py),
mais chaque composant est placé à la main et relié par de vrais fils (routeur de cablage.py).
Seules la masse (symbole habituel) et les grandeurs lues par les sources comportementales
(modèle de l'ESP32, entrées REF des TL431, entrées de l'INA180) passent par un nom."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import gen_asc_v3 as v3
from gen_asc import sans_accents
from cablage import Schema, verifier, apercu_svg

# composants : mêmes valeurs que la v3 ; formules des TL431 raccourcies par une .func
TLF = {'B_TL431': 'I=tl431(V(r1),V(k1))', 'U10': 'I=tl431(V(r10),V(k10))', 'U25': 'I=tl431(V(r25),V(k25))'}
DEF = {nom: (sym, TLF.get(nom, val), spice, nets) for (sym, nom, x, y, val, spice, nets) in v3.C}
# bouton START et chargeur : sources comportementales courtes, les instants sont dans des .func
DEF['Bstart'] = ('bv', 'V=start(time)', None, DEF.pop('Vstart')[3])
DEF['Bchg'] = ('bv', 'V=chargeur(time)', None, DEF.pop('Vchg')[3])
S = Schema(DEF)
m = S.mettre
PL = 1504            # ligne de puissance : batterie -> M1 -> shunt -> M4 -> moteurs

# ======================= 1) CHARGEUR + ENTRÉE DE CHARGE + SURTENSION (en haut à gauche)
# Colonne de charge verticale (x = XC) : chg -> M2a -> chs -> M2b -> vb (descend sur la ligne batterie).
# Le chargeur est à droite de la colonne ; la commande (surtension, autorisation) est à gauche.
XC = 1040
m('M2a', 'R0', 'D', XC, 224)
m('M2b', 'M180', 'S', XC, 384)
m('Dchg', 'R90', 'A', XC + 160, 144)
m('Rchg', 'R90', '2', XC + 240, 144)
m('Bchg', 'R0', '+', XC + 400, 240)
m('R31', 'R0', '1', XC + 192, 240)
m('R32', 'R0', '1', XC + 192, 368)
m('R20', 'R0', '1', XC - 144, 352)
m('M3', 'M180', 'S', XC - 240, 352)
m('R29', 'R0', '1', XC - 368, 352)
m('R30', 'R0', '1', XC - 368, 496)
m('B_TL431', 'R0', '+', XC - 368, 624)
S.virtuelle('r1', XC - 432, 672, (-1, 0))
m('R28', 'R0', '1', 480, 448)
m('R26', 'R0', '1', 480, 704)
m('R27', 'R0', '1', 400, 640)
m('Cref', 'R0', '1', 320, 640)
m('R21', 'R0', '1', XC - 144, 528)
m('Q5', 'R0', 'C', XC - 144, 672)
m('R22', 'R0', '1', XC - 336, 832)
m('R23', 'R0', '1', XC - 208, 880)
m('Q7', 'R0', 'C', XC - 304, 976)
m('R24', 'R90', '1', XC - 416, 1024)
m('R25', 'R0', '1', XC - 400, 1104)
m('Vchgstop', 'R0', '+', XC - 576, 1056)

# ======================= 2) BATTERIE (en bas à gauche) + LIGNE DE PUISSANCE
m('Rint', 'R0', '1', 192, PL)
m('Bemf', 'R0', '+', 192, PL + 128)
m('Bsoc', 'R0', '+', 448, PL + 128)
m('Mt', 'M0', 'S', 2624, PL)          # alimente la surveillance seulement quand M1 est fermé
m('M1', 'R90', 'S', 2816, PL)
m('Rsh', 'R270', '1', 3008, PL)
m('M4', 'R90', 'S', 4160, PL)

# ======================= 3) SURVEILLANCE : pont compensé + U10 / U25 (au-dessus, à gauche de M1)
X = 1760
m('R36', 'R0', '1', X, 928)
m('U25', 'R0', '+', X, 1088)
S.virtuelle('r25', X - 64, 1136, (-1, 0))
m('R35', 'R0', '1', X + 224, 928)
m('U10', 'R0', '+', X + 224, 1088)
S.virtuelle('r10', X + 160, 1136, (-1, 0))
m('Rt', 'R0', '1', X + 448, 1040)
m('Rm', 'R0', '1', X + 448, 1200)
m('Rb', 'R0', '1', X + 448, 1328)
m('Cm', 'R0', '1', X + 368, 1216)
m('Ri', 'R90', '2', X + 512, 1168)

# ======================= 4) VERROU MOTEURS (au-dessus de la surveillance)
m('R41', 'R0', '2', X - 96, 880)
m('Cset', 'R0', '1', X - 224, 784)
m('Rset', 'R0', '1', X - 32, 784)
m('Dset', 'R180', 'A', X - 96, 720)
m('Rn', 'R0', '1', X - 96, 496)
m('Q9', 'R0', 'C', X - 160, 400)
m('R33', 'R0', '1', X - 224, 208)
m('R34', 'R0', '1', X - 320, 448)
m('Rnb', 'R0', '1', X + 32, 560)
m('Q8', 'R0', 'B', X + 112, 528)
m('Ra', 'R0', '1', X + 176, 304)
m('M5', 'M180', 'S', X + 336, 272)
m('Rfb', 'R0', '1', X + 336, 464)

# ======================= 5) INTERRUPTEUR PRINCIPAL + MAINTIEN (à gauche de la grille de M1)
m('R7', 'R0', '2', 2736, 1488)
m('R6', 'R0', '2', 2832, 1376)
m('Q2', 'M0', 'C', 2896, 1200)
m('R14', 'R0', '1', 3024, 1296)
m('R13', 'R90', '2', 3040, 1248)
m('C2', 'R0', '1', 3248, 1312)
m('R15', 'R0', '1', 3360, 1312)
m('D5', 'R0', 'K', 3248, 1184)
m('R10', 'R0', '2', 3248, 1056)
m('Bstart', 'R0', '+', 3104, 976)
m('Qk', 'R0', 'C', 3472, 1136)
m('D6', 'R90', 'A', 3568, 1264)
m('R16', 'R90', '1', 3728, 1264)
m('Bhold', 'R0', '+', 3808, 1296)

# ======================= 6) ARRÊT COMPLET (Ce = front du verrou, Ck = 10 %)
m('Ce', 'R0', '1', 2592, 560)
m('Dce', 'R180', 'A', 2592, 816)
m('Rce', 'R90', '2', 2672, 672)
m('R40', 'R90', '2', 2592, 912)
m('D10', 'R270', 'A', 2736, 912)
m('Ck', 'R0', '1', 2880, 960)
m('Rkc', 'R90', '2', 2944, 912)
m('Rkb', 'R0', '1', 3344, 1008)

# ======================= 7) MESURE DU COURANT : INA180 au-dessus du shunt
m('B_INA180', 'R0', '+', 3136, 1360)
S.virtuelle('vsh', 3072, 1408, (-1, 0))
S.virtuelle('vsw', 3072, 1440, (-1, 0))

# ======================= 8) INTERRUPTEUR MOTEURS M4 + verrou
m('Rgm', 'R0', '1', 4080, 1328)
m('R42', 'R0', '1', 4176, 1248)
m('Q10', 'R0', 'C', 4176, 1088)
m('R43', 'R0', '1', 4000, 1056)
m('R44', 'R0', '1', 4000, 1232)
m('Q11', 'R0', 'C', 3920, 1136)
m('R45', 'R0', '1', 3792, 960)
m('R46', 'R0', '1', 3792, 1152)

# ======================= 9) CHARGES : vsw (buck, ESP32, pont ADC) et vmot (moteurs)
m('Cin', 'R0', '1', 3200, PL + 96)
m('R9', 'R0', '1', 3312, PL + 96)
m('Bbuck', 'R0', '+', 3456, PL + 96)
m('R1', 'R0', '1', 3824, PL + 96)
m('R2', 'R0', '1', 3824, PL + 224)
m('Cadc', 'R0', '1', 3920, PL + 240)
m('Cmot', 'R0', '1', 4320, PL + 96)
m('Bmot', 'R0', '+', 4448, PL + 96)
m('R47', 'R0', '1', 4928, PL + 96)
m('R48', 'R0', '1', 4928, PL + 224)

# ======================= 10) MODÈLE DE L'ESP32 + SCÉNARIO (sources lues par leur nom)
m('Ben', 'R0', '+', 864, PL + 160)
m('B33', 'R0', '+', 1312, PL + 160)
m('Cout', 'R0', '1', 1184, PL + 176)
m('Besp', 'R0', '+', 1632, PL + 160)
m('Bvest', 'R0', '+', 864, PL + 448)
m('Rf', 'R90', '1', 1152, PL + 432)
m('Cf', 'R0', '1', 1200, PL + 464)
m('Bvit', 'R0', '+', 1376, PL + 448)
m('Vmot', 'R0', '+', 2048, PL + 160)
m('Vkick', 'R0', '+', 2304, PL + 160)
m('Vtx', 'R0', '+', 2048, PL + 448)

# noms des nœuds (pour tracer les courbes, et pour les formules)
ETIQ = {'vb': ('Rint', '1'), 'chgin': ('Rchg', '2'), 'chgdet': ('R32', '1'), 'k1': ('B_TL431', '+'),
        'h': ('C2', '1'), 'g1': ('M1', 'G'), 'vmot': ('M4', 'D'), 'lk': ('M5', 'D'), 'lkn': ('M5', 'G'),
        'nset': ('Cset', '1'), 'kc': ('Ck', '1'), 'k10': ('U10', '+'), 'k25': ('U25', '+'), 'ima': ('B_INA180', '+'),
        'adc': ('R2', '1'), 'msen': ('R48', '1'), 'soc': ('Bsoc', '+'), 'en': ('Ben', '+'), 'vout': ('B33', '+'),
        'vit': ('Bvit', '+'), 'vfil': ('Cf', '1'), 'imot': ('Vmot', '+'), 'ikick': ('Vkick', '+'), 'tx': ('Vtx', '+')}


T = 3   # taille des titres
TEXTES = [
    (96, -208, 4, ";BMS 3S Li-ion v3 : COUPURE MATERIELLE a 25 %, redemarrage basse consommation (electronique seule), arret total a 10 %"),
    (96, -144, 2, ";Tout est relie par des FILS (une croix sans point = deux fils qui ne se touchent pas). Les noms en couleur servent a tracer les courbes"),
    (96, -112, 2, ";et aux sources comportementales (B...) : REF des TL431 (r1, r10, r25), entrees de l INA180 (vsh, vsw), modele du programme de l ESP32."),
    (96, -64, 2, ";Capacite ACCELEREE (Qah = 0,02 Ah) pour tout voir en 300 s. Courbes conseillees : V(vb) V(vsw) V(vmot) V(soc) V(lk) I(Rint)"),
    (96, 0, T, ";1) SURTENSION + AUTORISATION DE CHARGE"),
    (1120, 0, T, ";2) CHARGEUR (Dchg : la batterie ne revient pas dans la prise)"),
    (1600, 112, T, ";3) VERROU MOTEURS (pose par U25, leve par le chargeur via Q9)"),
    (2400, 400, T, ";4) ARRET COMPLET : front du verrou (Ce, 25 %) ou U10 (Ck, 10 %) -> Qk"),
    (1600, 1440, T, ";5) SURVEILLANCE : U25 / U10 (TL431)"),
    (2944, 720, T, ";6) MARCHE / MAINTIEN (START, GPIO47 = Bhold)"),
    (3728, 720, T, ";7) INTERRUPTEUR MOTEURS M4"),
    (1250, PL + 56, T, ";LIGNE DE PUISSANCE (en haut) : batterie -> M1 -> shunt -> M4 -> moteurs"),
    (96, PL + 336, T, ";8) BATTERIE (modele)"),
    (800, PL + 112, T, ";9) MODELE DU PROGRAMME DE L ESP32 (lu par leur nom) + SCENARIO"),
    (3168, PL + 400, T, ";10) CHARGES (buck + ESP32, pont ADC -> GPIO1, moteurs, R47/R48 -> GPIO6)"),
    (96, PL + 720, T, ";SCENARIO (300 s)"),
    (96, PL + 768, 2, ";1 s START : robot complet. Batterie > 90 % -> le programme ralentit les moteurs (courant divise par 2) jusqu a ~8 s."),
    (96, PL + 800, 2, ";~29 s : la tension compensee passe sous 25 % -> 0,6 s plus tard le verrou se pose : moteurs coupes NET (M4) et robot eteint (M1)."),
    (96, PL + 832, 2, ";40 s START : redemarrage BASSE CONSOMMATION (~50 mA) : ESP32 + WiFi + IHM, mais M4 reste ouvert (verrou materiel)."),
    (96, PL + 864, 2, ";~219 s : 10 % -> U10 coupe tout. 235 s START : le robot s allume < 1 s puis se recoupe (refus materiel)."),
    (96, PL + 896, 2, ";240-268 s chargeur 12,6 V : Q9 leve le verrou. 275 s START : les moteurs repartent ; nouvelle coupure a 25 % vers 289 s."),
    (96, PL + 928, 2, ";Robot eteint et verrouille : ~40 uA pris a la batterie (verrou ~20 uA + pont surtension ~10 uA)."),
    (2560, PL + 720, T, ";DIRECTIVES SPICE (ne pas toucher)"),
]
DIRECTIVES = v3.DIRECTIVES[:2] + [
    '.func porte(t,a,b) {limit((t-a)/1m,0,1)-limit((t-b)/1m,0,1)} ; 1 entre a et b (fronts de 1 ms)',
    '.func start(t) {12*(porte(t,1,2.5)+porte(t,40,41.5)+porte(t,235,236.5)+porte(t,275,276.5))} ; appuis de 1,5 s sur START',
    '.func chargeur(t) {12.6*porte(t,240,268)} ; chargeur 12,6 V branche de 240 a 268 s',
'.func tl431(r,k) {5m/(1+exp(limit(-(r-2.495)/1m,-60,60)))*limit((k-2)/0.5,0,1)+1n*k} ; TL431 : conduit quand REF > 2,495 V'] + v3.DIRECTIVES[2:]

def placer_textes(textes):
    """Remonte chaque titre tant qu'il touche un fil ou un composant (lisibilité)."""
    boites = [S.corps(n) for n in S.place_]
    for net, pts in S.fils:
        for p0, p1 in zip(pts, pts[1:]):
            boites.append((min(p0[0], p1[0]) - 4, min(p0[1], p1[1]) - 4, max(p0[0], p1[0]) + 4, max(p0[1], p1[1]) + 4))
    out = []
    for (x, y, t, txt) in textes:
        larg, haut = {2: 9, 3: 13, 4: 17}[t] * len(txt), {2: 12, 3: 18, 4: 24}[t]
        for essai in range(80):
            yy = y + 16 * ((essai + 1) // 2) * (1 if essai % 2 else -1)
            if not any(b[0] < x + larg and x < b[2] and b[1] < yy + haut and yy - haut < b[3] for b in boites):
                break
        else:
            yy = y
        out.append((x, yy, t, txt))
        boites.append((x, yy - haut, x + larg, yy + haut))
    return out

def construire():
    # rails de puissance tracés à la main : batterie -> M1 -> shunt -> M4
    S.rail('vb', (192, PL), S.broches('M1')['S'][0])
    S.rail('vsh', S.broches('M1')['D'][0], S.broches('Rsh')['1'][0])
    S.rail('vsw', S.broches('Rsh')['2'][0], S.broches('M4')['S'][0])
    S.rail('chg', S.broches('Dchg')['K'][0], (XC, 144), S.broches('M2a')['D'][0])
    S.rail('chs', S.broches('M2a')['S'][0], (XC, 352), S.broches('M2b')['S'][0])
    S.rail('chs', (XC, 352), S.broches('R20')['1'][0], S.broches('M3')['S'][0])
    S.rail('cg', S.broches('M2a')['G'][0], S.broches('M2b')['G'][0])
    S.rail('vb', S.broches('M2b')['D'][0], (XC, PL))
    S.orienter_symetriques()
    for net, (nom, b) in ETIQ.items():
        S.etiq[net] = S.broches(nom)[b][0] if DEF[nom][3][b] == net else [pt for bb, (pt, d) in S.broches(nom).items() if DEF[nom][3][bb] == net][0]
    ordre = []
    zones = []
    echecs = S.router(ordre=ordre, bornes=(32, 48, 5200, 2400), zones_molles=zones)
    return echecs

if __name__ == '__main__':
    sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, '..', 'BMS_coupure_materielle_25pct.asc')
    echecs = construire()
    print('nets non routés :', echecs or 'aucun')
    textes = placer_textes(TEXTES)
    S.ecrire(sortie, (5300, 3000), textes, DIRECTIVES, (2560, PL + 768), sans_accents)
    attendu = {nom: d[3] for nom, d in DEF.items()}
    err, nb, nf = verifier(sortie, attendu)
    print(f'{nb} broches, {nf} fils ; erreurs : {len(err)}')
    for e in err[:40]: print('  ', e)
    print('Comparaison avec le circuit simulé (circuit_v3.py) :')
    ok = v3.comparer_avec_simulation()
    if len(sys.argv) > 2:
        apercu_svg(sortie, sys.argv[2], (5300, 2700))
    sys.exit(0 if ok and not err and not echecs else 1)
