"""BMS v4 SIMPLE (composants traversants, plaque à pastilles) pour sim.py.

- Coupure MATÉRIELLE des moteurs à 25 % : LM358 (U1B) en comparateur à hystérésis.
  Les moteurs ne sont réautorisés que si la batterie dépasse ~41 % (donc après une recharge).
- Courant mesuré par un shunt 0,05 ohm côté masse + LM358 (U1A) : sert à l'ESP32 (GPIO2)
  ET à corriger le seuil (tension + courant x 0,22 ohm = tension « à vide »).
- Marche / arrêt : bouton START ou GPIO47 de l'ESP32 -> Q2 -> M1 (l'ESP32 tient GPIO47 dès son démarrage).
- Le programme éteint tout 3 s après la coupure des moteurs, et à 10 % en basse consommation.
- La charge et la protection des cellules sont faites par une carte de protection 3S du commerce.
Mêmes noms de composants que le schéma LTspice (gen_asc_v4.py)."""
import math
from sim import Circuit

def sp(x, w=2e-3):
    # « max(x, 0) » arrondi sur 2 mV : la sortie de l'ampli touche 0 V sans angle vif,
    # sinon le calcul n'arrive plus à converger quand le courant de la batterie s'annule
    return w * math.log1p(math.exp(min(x / w, 60))) if x < 60 * w else x


def sig(x):
    return 1 / (1 + math.exp(min(max(-x, -60), 60)))

def porte(t, a, b):
    return min(max((t - a) / 1e-3, 0), 1) - min(max((t - b) / 1e-3, 0), 1)

# modèles simplifiés des composants réels
#  IRF9530 : P-MOS 100 V 12 A, Rds(on) 0,30 ohm max à Vgs = -10 V, seuil -2 à -4 V -> Kp = 1/(0,30 x 7) = 0,48
#  2N1711  : NPN TO-39, 50 V 0,5 A ; gain pris bas (100) par prudence, il est très largement suffisant ici
MODELES = {'IRF9530': (0.48, 3.0), '2N1711': (100,)}

COMPOSANTS = {   # nom : (type, valeur, {broche: net})  -- utilisé aussi pour dessiner le schéma et la plaque
    'Rint': ('R', 0.15, ('vb', 'bi')), 'Rs': ('R', 0.05, ('0', 'bm')),
    # marche / maintien : START ou GPIO47 -> base de Q2 -> Q2 tire la grille de M1 à la masse
    'R7': ('R', 100e3, ('vb', 'g1')), 'R14': ('R', 100e3, ('b2', '0')),
    'R10': ('R', 22e3, ('st', 'b2')), 'R16': ('R', 4.7e3, ('gp47', 'hg')),
    # mesure du courant : U1A, ampli inverseur gain 4,7
    'Rin': ('R', 10e3, ('bm', 'ninv')), 'Rf': ('R', 47e3, ('ninv', 'va')), 'Ria': ('R', 1e3, ('va', 'ia')),
    # comparateur U1B + référence TL431
    'Rz': ('R', 4.7e3, ('vsw', 'ref')), 'Rt': ('R', 25.3e3, ('vsw', 's')), 'Rb': ('R', 10e3, ('s', '0')),
    'Ri': ('R', 27e3, ('va', 's')), 'Rh': ('R', 1e6, ('vo', 's')), 'Cs': ('C', 47e-6, ('s', '0')),
    # commande de M4
    'R43': ('R', 10e3, ('vo', 'b10')), 'Rgm': ('R', 100e3, ('vb', 'gm')),
    # mesures pour l'ESP32
    'R47': ('R', 100e3, ('vmot', 'msen')), 'R48': ('R', 22e3, ('msen', '0')),
    'R1': ('R', 30e3, ('vsw', 'adc')), 'R2': ('R', 10e3, ('adc', '0')),
    'Cin': ('C', 470e-6, ('vsw', '0')), 'Cmot': ('C', 220e-6, ('vmot', '0')), 'Cout': ('C', 100e-6, ('vout', '0')),
    # M1 n'alimente que l'électronique ; M4 prend les moteurs directement sur +BAT (vb) :
    # le courant des moteurs ne traverse qu'un seul IRF9530 (0,3 ohm)
    'M1': ('PM', 'IRF9530', ('vsw', 'g1', 'vb')), 'M4': ('PM', 'IRF9530', ('vmot', 'gm', 'vb')),
    'Q2': ('NPN', '2N1711', ('g1', 'b2', '0')), 'Q10': ('NPN', '2N1711', ('gm', 'b10', '0')),
    'D6': ('D', '1N5819', ('hg', 'b2')),
    # modèle de la sortie du LM358 (pas sur la carte)
    'Roo': ('R', 100, ('voo', 'vo')), 'Coo': ('C', 10e-9, ('vo', '0')),
}

def build(p):
    c = Circuit()
    st = {'soc': p['soc0']}
    def ocv(s):
        s = min(max(s, 0), 1.1)
        return 3 * (3.61 + 0.1244 * s + 0.463 * s * s - 0.6086 * math.exp(-s / 0.0626))
    p['ocv'] = ocv
    R = lambda a, b, v: c.add('R', c.n(a), c.n(b), v)
    C = lambda a, b, v: c.add('C', c.n(a), c.n(b), v)
    for nom, (k, v, n) in COMPOSANTS.items():
        if k == 'R': R(n[0], n[1], v)
        elif k == 'C': C(n[0], n[1], v)
        elif k == 'PM': c.add('PM', c.n(n[0]), c.n(n[1]), c.n(n[2]), *MODELES[v])
        elif k == 'NPN': c.add('NPN', c.n(n[0]), c.n(n[1]), -1 if n[2] == '0' else c.n(n[2]), *MODELES[v])
        elif k == 'D': c.add('D', c.n(n[0]), c.n(n[1]), 1e-8, 1.05)
    # batterie : f.é.m. entre bi et la borne - (bm) ; le shunt Rs relie bm à la masse du robot
    c.add('BV', c.n('bi'), c.n('bm'), lambda V, t: ocv(st['soc']), [])
    # chargeur 3S (12,6 V, 3 A max) branché sur la batterie, robot éteint : pousse le courant de bm vers vb
    c.add('BI', c.n('bm'), c.n('vb'), lambda V, t: porte(t, *p['charge']) * min(max((12.6 - (V('vb') - V('bm'))) / 0.5, 0), 3) if p.get('charge') else 0, ['vb', 'bm'])
    # bouton START : relie la batterie à R10 pendant l'appui
    c.add('BV', c.n('st'), -1, lambda V, t: V('vb') if any(a <= t < a + 1.5 for a in p['appuis']) else 0.0, ['vb'])
    C('adc', '0', 1e-9); C('ia', '0', 1e-9)
    # U1A (LM358) : amplificateur inverseur du shunt, gain 4,7
    alim = lambda V: max(V('vsw') - 1.4, 0)
    c.add('BV', c.n('va'), -1, lambda V, t: min(sp(-2000 * V('ninv')), alim(V)), ['ninv', 'vsw'])
    # TL431 en référence 2,495 V (REF relié à la cathode)
    c.add('BI', c.n('ref'), -1, lambda V, t: 5e-3 * sig((V('ref') - 2.495) / 0.001) * min(max((V('ref') - 2) / 0.5, 0), 1) + 1e-9 * V('ref'), ['ref'])
    # U1B (LM358) : comparateur, sortie haute = moteurs autorisés
    c.add('BV', c.n('voo'), -1, lambda V, t: alim(V) * sig(4000 * (V('s') - V('ref'))), ['s', 'ref', 'vsw'])
    # charges
    imot, ikick = p['imot'], p['ikick']
    c.add('BI', c.n('vmot'), -1, lambda V, t: (imot(t) + ikick(t)) * min(max(V('vmot') / 11, 0), 1.3) * V('vit'), ['vmot', 'vit'])
    # convertisseur 12 V -> 3,3 V (module buck, rendement ~85 %) : sortie vout = 3V3 de l'ESP32
    c.add('BV', c.n('v33i'), -1, lambda V, t: 3.3 * sig(3 * (V('vsw') - 4.5)), ['vsw'])
    R('v33i', 'vout', 0.05)
    c.add('BI', c.n('vout'), -1, lambda V, t: (0.125 + 0.22 * p['tx']) * min(max(V('vout') / 3.3, 0), 1), ['vout'])   # ESP32 + GPS
    c.add('BI', c.n('vsw'), -1, lambda V, t: V('vout') * (0.125 + 0.22 * p['tx']) * min(max(V('vout') / 3.3, 0), 1) / 0.85
          / min(max(V('vsw'), 3), 20), ['vsw', 'vout'])                                                            # ce que le buck prend sur vsw
    # l'ESP32 tourne quand son 3,3 V dépasse 3,0 V ; il met ~0,2 s à démarrer avant de lever GPIO47
    c.add('BV', c.n('en'), -1, lambda V, t: sig(20 * (V('vout') - 3.0)), ['vout'])
    R('en', 'enb', 200e3); C('enb', '0', 1e-6)
    # modèle du programme : estimation (tension + courant x 0,22 ohm), ralentissement >= 90 %, GPIO47
    vc90, vc10 = ocv(0.90), ocv(0.10)
    p['vc90'], p['vc10'] = vc90, vc10
    c.add('BV', c.n('vest'), -1, lambda V, t: 4 * V('adc') + V('ia') / 0.235 * 0.22, ['adc', 'ia'])
    R('vest', 'vfil', 10e3); C('vfil', '0', 10e-6)
    c.add('BV', c.n('vit'), -1, lambda V, t: V('en') * (1 - 0.5 * sig(60 * (V('vfil') - vc90))), ['en', 'vfil'])
    prog = {'run': False, 'tcut': 0.0, 't10': 0.0, 'off': False}
    p['prog'] = prog
    def apres_pas(V, t, h):
        if V('vout') < 1.0:   # ESP32 vraiment éteint (3,3 V retombé) : il repartira de zéro au prochain START
            prog.update(run=False, tcut=0.0, t10=0.0, off=False); return
        if V('en') < 0.5: return
        if t < prog.get('t_boot', 0): return
        moteurs = V('msen') > 1.0
        if moteurs: prog['run'] = True
        prog['tcut'] = prog['tcut'] + h if (prog['run'] and not moteurs) else 0.0
        prog['t10'] = prog['t10'] + h if V('vfil') < vc10 else 0.0
        if prog['tcut'] > 3 or prog['t10'] > 3: prog['off'] = True
    p['apres_pas'] = apres_pas
    c.add('BV', c.n('gp47'), -1, lambda V, t: 0.0 if prog['off'] else 3.3 * V('en') * sig(20 * (V('enb') - 0.5)), ['en', 'enb'])
    for nd in ['g1', 'b2', 'hg', 'st', 'ninv', 'va', 'ref', 's', 'b10', 'c10', 'gm', 'msen', 'bm', 'gp47', 'voo']:
        C(nd, '0', 100e-12)
    C('g1', 'vb', 2e-9); C('gm', 'vb', 2e-9)   # capacités grille-source des deux MOSFET (source = +BAT)
    return c, st
