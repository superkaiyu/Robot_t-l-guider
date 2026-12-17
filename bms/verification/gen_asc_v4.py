"""Schéma LTspice ENTIÈREMENT CÂBLÉ du BMS v4 SIMPLE : bms/BMS_simple_25pct.asc.
Mêmes composants que la simulation circuit_v4.py (vérifié à chaque génération)."""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from gen_asc import sans_accents
from cablage import Schema, verifier, apercu_svg, conflits
from circuit_v4 import COMPOSANTS

def txt(v):
    if v >= 1e6: return '%gMeg' % (v / 1e6)
    if v >= 1e3: return '%gk' % (v / 1e3)
    if v >= 1e-2: return '%g' % v
    if v >= 1e-6: return '%gu' % (v * 1e6)
    return '%gn' % (v * 1e9)
SYM = {'R': 'res', 'C': 'cap', 'PM': 'pmos', 'NPN': 'npn', 'D': 'diode'}
BR = {'R': ('1', '2'), 'C': ('1', '2'), 'PM': ('D', 'G', 'S'), 'NPN': ('C', 'B', 'E'), 'D': ('A', 'K')}
DEF = {}
for nom, (k, v, nets) in COMPOSANTS.items():
    val = txt(v) if k in ('R', 'C') else ('DSK' if k == 'D' else v)
    DEF[nom] = (SYM[k], val, 'Rser=0.05' if nom in ('Cin', 'Cmot') else None, dict(zip(BR[k], nets)))
# sources comportementales (batterie, LM358, TL431, chargeur, bouton, modèle de l'ESP32, scénario)
B = lambda nom, val, p, m='0': DEF.__setitem__(nom, ('bv', val, None, {'+': p, '-': m}))
V = lambda nom, val, p: DEF.__setitem__(nom, ('voltage', val, None, {'+': p, '-': '0'}))
B('Bemf', 'V=ocv(V(soc))', 'bi', 'bm')
B('Bsoc', 'V=limit({SOC0}+idt(I(Rint))/{Qah*3600},0,1.1)', 'soc')
B('Bchg', 'I=-chargeur(time)*limit((12.6-V(vb,bm))/0.5,0,3)', 'vb', 'bm')
B('Bstart', 'V=V(vb)*appui(time)', 'st')
# sortie de U1A : « max(x, 0) » arrondi sur 2 mV (comme circuit_v4.py), sinon le calcul se bloque quand
# le courant de la batterie s'annule (extinction de l'ESP32)
B('U1A', 'V=min(2m*ln(1+exp(limit(-1e6*V(ninv),-60,60)))+max(-2000*V(ninv)-0.12,0),limit(V(vsw)-1.4,0,30))', 'va')
B('U1B', 'V=limit(V(vsw)-1.4,0,30)/(1+exp(limit(-4000*(V(s)-V(ref)),-60,60)))', 'voo')
B('U2', 'I=tl431(V(ref),V(ref))', 'ref')
B('Bhold', 'V=3.3*V(en)*(V(enb)>0.5)*(V(off)<0.5)', 'gp47')
# module buck 12 V -> 3,3 V (rendement 85 %) : Bbuck = ce qu'il prend sur vsw, B33 + Rbo = sa sortie 3,3 V (vout)
B('Bbuck', 'I=ESP*V(vout)*(0.125+0.22*V(tx))*limit(V(vout)/3.3,0,1)/0.85/limit(V(vsw),3,20)', 'vsw')
B('B33', 'V=3.3/(1+exp(limit(-3*(V(vsw)-4.5),-40,40)))', 'v33i')
DEF['Rbo'] = ('res', '0.05', None, {'1': 'v33i', '2': 'vout'})
B('Besp', 'I=ESP*(0.125+0.22*V(tx))*limit(V(vout)/3.3,0,1)', 'vout')
# l'ESP32 tourne quand son 3,3 V dépasse 3,0 V, et met ~0,2 s à démarrer (Rboot / Cboot) avant de lever GPIO47
B('Ben', 'V=1/(1+exp(limit(-20*(V(vout)-3),-40,40)))', 'en')
DEF['Rboot'] = ('res', '200k', None, {'1': 'en', '2': 'enb'})
DEF['Cboot'] = ('cap', '1u', None, {'1': 'enb', '2': '0'})
B('Bmot', 'I=MOT*(V(imot)+V(ikick))*limit(V(vmot)/11,0,1.3)*V(vit)', 'vmot')
B('Bvest', 'V=4*V(adc)+V(ia)/0.235*{RCOMP}', 'vest')
DEF['Rfil'] = ('res', '10k', None, {'1': 'vest', '2': 'vfil'})
DEF['Cfil'] = ('cap', '10u', None, {'1': 'vfil', '2': '0'})
B('Bvit', 'V=V(en)*(1-0.5/(1+exp(limit(-60*(V(vfil)-{VC90}),-60,60))))', 'vit')
B('Brun', 'V=limit(idt(100*(V(msen)>1),0,V(vout)<1),0,1)', 'run')
B('Boff', 'V=limit(idt(((V(run)>0.5)&(V(msen)<1))/3+(V(vfil)<{VC10})/3,0,V(vout)<1),0,1)', 'off')
V('Vmot', 'PWL(0 0 2 0 2.01 2)', 'imot')
V('Vkick', 'PULSE(0 4 2 10m 300m 1u 5)', 'ikick')
V('Vtx', 'PULSE(0 1 0.02 0.5m 0.5m 4m 40m)', 'tx')

S = Schema(DEF)
m = S.mettre
PL = 1104      # ligne de puissance : batterie -> M1 -> électronique ; batterie -> M4 -> moteurs

# ---- batterie (en bas à gauche) : + sur la ligne, - (bm) -> shunt Rs -> masse du robot
m('Rint', 'R0', '1', 192, PL)
m('Bemf', 'R0', '+', 192, PL + 128)
m('Rs', 'R0', '2', 192, PL + 336)
m('Bsoc', 'R0', '+', 640, PL + 448)
m('Bchg', 'R0', '+', 416, PL + 128)
# ---- interrupteurs de puissance
m('M1', 'R90', 'S', 1680, PL)
m('M4', 'R90', 'S', 3152, PL)
# ---- marche / maintien (au-dessus de M1)
m('R7', 'R0', '2', 1600, PL - 16)
m('Q2', 'R0', 'C', 1632, 784)
m('R14', 'R0', '1', 1504, 880)
m('R10', 'R0', '2', 1360, 784)
m('Bstart', 'R0', '+', 1200, 624)
m('D6', 'R270', 'A', 1072, 832)
m('R16', 'R90', '1', 1040, 832)
m('Bhold', 'R0', '+', 896, 880)
# ---- U1A : mesure du courant (shunt côté masse, ampli inverseur gain 4,7), à côté de la batterie
m('Rin', 'R90', '2', 224, 912)
m('U1A', 'R0', '+', 512, 880)
S.virtuelle('ninv', 448, 928, (-1, 0))
m('Rf', 'R90', '2', 304, 768)
m('Ria', 'R90', '2', 624, 768)
# ---- U1B : comparateur à hystérésis (seuils 25 % / 41 %) + référence TL431
m('Ri', 'R90', '2', 2224, 704)
m('Rt', 'R0', '1', 2448, 544)
m('Rb', 'R0', '1', 2448, 752)
m('Cs', 'R0', '1', 2528, 768)
m('Rh', 'R90', '2', 2512, 640)
m('Rz', 'R0', '1', 2672, 480)
m('U2', 'R0', '+', 2672, 624)
m('U1B', 'R0', '+', 2848, 640)
S.virtuelle('s', 2784, 688, (-1, 0))
S.virtuelle('ref', 2784, 720, (-1, 0))
m('Roo', 'R90', '2', 2912, 576)
m('Coo', 'R0', '1', 3040, 624)
# ---- commande de M4
m('R43', 'R90', '2', 3056, 784)
m('Q10', 'R0', 'C', 3232, 736)
m('Rgm', 'R0', '1', 3072, 912)
# ---- charges et mesures pour l'ESP32
m('Cin', 'R0', '1', 1952, PL + 112)
m('Bbuck', 'R0', '+', 2096, PL + 112)
m('R1', 'R0', '1', 2768, PL + 112)
m('R2', 'R0', '1', 2768, PL + 240)
m('Cmot', 'R0', '1', 3328, PL + 112)
m('Bmot', 'R0', '+', 3472, PL + 112)
m('R47', 'R0', '1', 3968, PL + 112)
m('R48', 'R0', '1', 3968, PL + 240)
# ---- modèle du programme de l'ESP32 + scénario
m('Ben', 'R0', '+', 960, PL + 448)
m('Rboot', 'R90', '2', 1040, PL + 432)
m('Cboot', 'R0', '1', 1184, PL + 448)
# ---- alimentation 3,3 V de l'ESP32 (module buck sur la carte)
m('B33', 'R0', '+', 2240, PL + 736)
m('Rbo', 'R90', '2', 2304, PL + 720)
m('Cout', 'R0', '1', 2448, PL + 736)
m('Besp', 'R0', '+', 2592, PL + 736)
m('Bvest', 'R0', '+', 1312, PL + 448)
m('Rfil', 'R90', '2', 1408, PL + 432)
m('Cfil', 'R0', '1', 1584, PL + 448)
m('Bvit', 'R0', '+', 1664, PL + 448)
m('Brun', 'R0', '+', 2240, PL + 448)
m('Boff', 'R0', '+', 2624, PL + 448)
m('Vmot', 'R0', '+', 960, PL + 736)
m('Vkick', 'R0', '+', 1232, PL + 736)
m('Vtx', 'R0', '+', 1504, PL + 736)

ETIQ = {'vb': ('Rint', '1'), 'bm': ('Bemf', '-'), 'b2': ('R14', '1'), 'g1': ('M1', 'G'), 'gm': ('M4', 'G'), 'vsw': ('Rt', '1'), 'vmot': ('M4', 'D'),
        'st': ('Bstart', '+'), 'gp47': ('Bhold', '+'), 'va': ('U1A', '+'), 'ia': ('Ria', '1'), 'vo': ('Coo', '1'),
        'adc': ('R2', '1'), 'msen': ('R48', '1'), 'soc': ('Bsoc', '+'), 'en': ('Ben', '+'), 'vit': ('Bvit', '+'),
        'vfil': ('Cfil', '1'), 'vout': ('Cout', '1'), 'enb': ('Cboot', '1'), 'run': ('Brun', '+'), 'off': ('Boff', '+'), 'imot': ('Vmot', '+'), 'ikick': ('Vkick', '+'), 'tx': ('Vtx', '+')}

TEXTES = [
    (96, -208, 4, ';BMS 3S SIMPLE (v4) : coupure MATERIELLE des moteurs a 25 %, redemarrage basse consommation, arret a 10 % par l ESP32'),
    (96, -144, 2, ';A souder sur une plaque a pastilles : LM358 (U1), TL431 (U2), 2 P-MOS IRF9530, 2 NPN 2N1711, shunt 0,05 ohm. Charge et protection des cellules : carte de protection 3S du commerce.'),
    (96, -112, 2, ';Tout est relie par des FILS (croix sans point = pas de contact). Noms en couleur : courbes, et entrees lues par les sources B (LM358 : ninv, s, ref ; modele de l ESP32).'),
    (96, -64, 2, ';Capacite ACCELEREE (Qah = 0,02 Ah) pour tout voir en 300 s. Courbes conseillees : V(vb,bm) V(vsw) V(vout) V(vmot) V(vo) V(soc) I(Rint)'),
    (760, 400, 3, ';1) MARCHE / MAINTIEN : START ou GPIO47 (Bhold) -> Q2 -> M1'),
    (96, 560, 3, ';2) COURANT : shunt Rs + U1A -> GPIO2'),
    (2340, 330, 3, ';3) COMPARATEUR U1B (25 % / 41 %) + TL431'),
    (3040, 400, 3, ';4) COMMANDE DE M4 (moteurs)'),
    (96, PL + 420, 3, ';5) BATTERIE 3S (modele) + chargeur'),
    (900, PL + 352, 3, ';6) MODELE DU PROGRAMME DE L ESP32 + SCENARIO'),
    (1900, PL + 352, 3, ';7) CHARGES : module buck (entree 12 V), pont -> GPIO1, moteurs, pont -> GPIO6'),
    (2100, PL + 640, 3, ';8) SORTIE 3,3 V DU MODULE BUCK -> broche 3V3 de l ESP32 (vout)'),
    (96, PL + 976, 3, ';SCENARIO (300 s)'),
    (96, PL + 1024, 2, ';1 s START : robot complet ; au-dessus de 90 % le programme ralentit (courant divise par 2).'),
    (96, PL + 1056, 2, ';~31 s : batterie a 25 % (tension + courant x 0,22 ohm) -> U1B bascule : moteurs coupes NET par M4. 3 s plus tard l ESP32 eteint tout (GPIO47).'),
    (96, PL + 1088, 2, ';40 s START : U1B reste bas (batterie sous 41 %) -> BASSE CONSOMMATION, ESP32 + WiFi + IHM seulement.'),
    (96, PL + 1120, 2, ';~208 s : 10 % -> l ESP32 eteint tout. 250-280 s : batterie rechargee (chargeur sur la batterie). 285 s START : les moteurs repartent.'),
    (96, PL + 1152, 2, ';Robot eteint : 0 uA pris par la carte (tout est apres M1). La carte de protection 3S coupe la batterie si une cellule descend sous ~2,8 V.'),
    (2000, PL + 976, 3, ';DIRECTIVES SPICE (ne pas toucher)'),
]
DIRECTIVES = [
    '.param Qah=0.02 SOC0=1 MOT=1 ESP=1 RCOMP=0.22 VC90=12.291 VC10=10.512 ; ocv(90 %) et ocv(10 %)',
    '.func ocv(s) {3*(3.61+0.1244*limit(s,0,1.1)+0.463*limit(s,0,1.1)**2-0.6086*exp(-limit(s,0,1.1)/0.0626))}',
    '.func porte(t,a,b) {limit((t-a)/1m,0,1)-limit((t-b)/1m,0,1)}',
    '.func appui(t) {porte(t,1,2.5)+porte(t,40,41.5)+porte(t,285,286.5)} ; appuis de 1,5 s sur START',
    '.func chargeur(t) {porte(t,250,280)} ; chargeur 12,6 V / 3 A branche sur la batterie de 250 a 280 s',
    '.func tl431(r,k) {5m/(1+exp(limit(-(r-2.495)/1m,-60,60)))*limit((k-2)/0.5,0,1)+1n*k}',
    '.model 2N1711 NPN(Is=1e-14 Bf=100 Br=5 Vaf=100 Cje=25p Cjc=10p Rb=10 Rc=1) ; NPN TO-39, gain pris bas par prudence',
    '.model IRF9530 PMOS(Level=1 Vto=-3 Kp=0.48 Lambda=0.01 Cgso=0.5n Cgdo=0.3n Is=1e-12) ; 0,30 ohm max a Vgs=-10 V',
    '.model DSK D(Is=1e-8 N=1.05 Rs=0.5 Cjo=10p)',
    '.ic V(b2)=0 V(vsw)=0 V(vmot)=0 V(vout)=0 V(g1)=12.5 V(gm)=12.5',
    '.options gmin=1e-10 reltol=0.003',
    '.tran 0 300 0 5m',
]

def placer_textes(textes):
    boites = [S.corps(n) for n in S.place_]
    for net, pts in S.fils:
        for p0, p1 in zip(pts, pts[1:]):
            boites.append((min(p0[0], p1[0]) - 4, min(p0[1], p1[1]) - 4, max(p0[0], p1[0]) + 4, max(p0[1], p1[1]) + 4))
    out = []
    for (x, y, t, tx) in textes:
        larg, haut = {2: 9, 3: 13, 4: 17}[t] * len(tx), {2: 12, 3: 18, 4: 24}[t]
        for essai in range(80):
            yy = y + 16 * ((essai + 1) // 2) * (1 if essai % 2 else -1)
            if not any(b[0] < x + larg and x < b[2] and b[1] < yy + haut and yy - haut < b[3] for b in boites):
                break
        else:
            yy = y
        out.append((x, yy, t, tx)); boites.append((x, yy - haut, x + larg, yy + haut))
    return out

def construire():
    S.rail('vb', (192, PL), S.broches('M1')['S'][0])
    S.rail('vsw', S.broches('M1')['D'][0], (S.broches('R1')['1'][0][0], PL))
    # +BAT -> M4 : les moteurs sont pris directement sur la batterie (passe sous le bloc des charges)
    xm4 = S.broches('M4')['S'][0][0]
    S.rail('vb', (1648, PL), (1648, PL + 384), (xm4 - 48, PL + 384), (xm4 - 48, PL), S.broches('M4')['S'][0])
    S.orienter_symetriques(fixes=('Rint',))
    for net, (nom, b) in ETIQ.items():
        S.etiq[net] = [pt for bb, (pt, d) in S.broches(nom).items() if DEF[nom][3][bb] == net][0]
    return S.router(bornes=(32, 48, 4300, 2000))

# Variante « longue durée » : même schéma, vraie batterie 2,2 Ah, roulage par cycles, ~8 h simulées.
# Mêmes réglages que longue_duree.py (simulateur Python), qui trouve : moteurs coupés à ~6180 s (25 %),
# extinction à ~27 440 s (10 %). Deux appuis sur START après la coupure (6400 et 7200 s) : si le premier
# tombe trop tôt, le second rallume quand même l'électronique seule.
LONGUE = [
    ('SYMATTR Value PWL(0 0 2 0 2.01 2)', 'SYMATTR Value PULSE(0 1.5 2.5 1m 1m 60 90)'),
    ('SYMATTR Value PULSE(0 4 2 10m 300m 1u 5)', 'SYMATTR Value PULSE(0 1.5 2.5 1m 1m 1 90)'),
    ('SYMATTR Value PULSE(0 1 0.02 0.5m 0.5m 4m 40m)', 'SYMATTR Value 0.1'),
    (';Capacite ACCELEREE (Qah = 0,02 Ah) pour tout voir en 300 s.',
     ';LONGUE DUREE : vraie batterie 2,2 Ah, ~8 h simulees (calcul : quelques minutes).'),
    (';SCENARIO (300 s)', ';SCENARIO LONGUE DUREE (8 h)'),
    (';1 s START : robot complet ; au-dessus de 90 % le programme ralentit (courant divise par 2).',
     ';1 s START. Le robot roule 60 s (1,5 A, pointe 3 A pendant 1 s) puis s arrete 30 s, en boucle. Ralenti au-dessus de 90 %.'),
    (';~31 s : batterie a 25 %', ';~6180 s (1 h 43) : batterie a 25 %'),
    (';40 s START : U1B reste bas', ';6400 s et 7200 s START : U1B reste bas'),
    (';~208 s : 10 % -> l ESP32 eteint tout. 250-280 s : batterie rechargee (chargeur sur la batterie). 285 s START : les moteurs repartent.',
     ';~27440 s (7 h 37) : 10 % -> l ESP32 eteint tout ; la batterie ne debite plus rien. Tracer I(Rint) et V(soc) sur toute la duree.'),
    ('!.param Qah=0.02 ', '!.param Qah=2.2 '),
    ('!.func appui(t) {porte(t,1,2.5)+porte(t,40,41.5)+porte(t,285,286.5)}', '!.func appui(t) {porte(t,1,2.5)+porte(t,6400,6401.5)+porte(t,7200,7201.5)}'),
    ('!.func chargeur(t) {porte(t,250,280)} ; chargeur 12,6 V / 3 A branche sur la batterie de 250 a 280 s',
     '!.func chargeur(t) {0} ; pas de recharge dans ce scenario'),
    ('!.tran 0 300 0 5m', '!.tran 0 29000 0 0.5'),
]


def variante_longue(source, cible):
    texte = open(source, encoding='latin-1', newline='').read()
    for a, b in LONGUE:
        assert texte.count(a) == 1, a
        texte = texte.replace(a, b)
    open(cible, 'w', encoding='latin-1', newline='').write(texte)


if __name__ == '__main__':
    sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, '..', 'BMS_simple_25pct.asc')
    c = conflits(S, 32)
    if c: print('composants trop proches :', c)
    echecs = construire()
    print('nets non routés :', echecs or 'aucun')
    S.ecrire(sortie, (4400, 2500), placer_textes(TEXTES), DIRECTIVES, (2000, PL + 1024), sans_accents)
    err, nb, nf = verifier(sortie, {n: d[3] for n, d in DEF.items()})
    print(f'{nb} broches, {nf} fils ; erreurs : {len(err)}')
    for e in err[:30]: print('  ', e)
    if len(sys.argv) > 2:
        apercu_svg(sortie, sys.argv[2], (4400, 2500))
    if len(sys.argv) == 1:
        longue = os.path.join(ICI, '..', 'BMS_simple_longue_duree.asc')
        variante_longue(sortie, longue)
        err2, nb2, nf2 = verifier(longue, {n: d[3] for n, d in DEF.items()})
        print(f'variante longue durée : {nb2} broches, {nf2} fils ; erreurs : {len(err2)}')
        err += err2
    sys.exit(0 if not err and not echecs and not c else 1)
