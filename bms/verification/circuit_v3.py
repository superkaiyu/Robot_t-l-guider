"""BMS v3 : coupure MATÉRIELLE à 25 % (moteurs verrouillés + arrêt complet), redémarrage basse
consommation par START (électronique seule), coupure totale matérielle à 10 %.
Même description que le schéma LTspice généré par gen_asc_v3.py."""
import math
from sim import Circuit, pulse

def pwl(points):
    def f(t):
        if t <= points[0][0]:
            return points[0][1]
        for (t0, v0), (t1, v1) in zip(points, points[1:]):
            if t <= t1:
                return v0 + (v1 - v0) * (t - t0) / (t1 - t0) if t1 > t0 else v1
        return points[-1][1]
    return f

def appuis(instants, duree=1.5, v=12.0):
    pts = [(0, 0)]
    for t in instants:
        pts += [(t, 0), (t + 1e-3, v), (t + duree, v), (t + duree + 1e-3, 0)]
    return pts

def sig(x):
    return 1 / (1 + math.exp(min(max(-x, -60), 60)))

def build(p):
    c = Circuit()
    st = {'soc': p['soc0']}
    def ocv(s):
        s = min(max(s, 0), 1.1)
        return 3 * (3.61 + 0.1244 * s + 0.463 * s * s - 0.6086 * math.exp(-s / 0.0626))
    p['ocv'] = ocv
    R = lambda a, b, v: c.add('R', c.n(a), c.n(b), v)
    C = lambda a, b, v: c.add('C', c.n(a), c.n(b), v)
    def TL431(k, ref):
        c.add('BI', c.n(k), -1, lambda V, t: 5e-3 * sig((V(ref) - 2.495) / 0.001) * min(max((V(k) - 2) / 0.5, 0), 1) + 1e-9 * V(k), [ref, k])
    # 1) batterie
    R('vb', 'bi', 0.15)
    c.add('BV', c.n('bi'), -1, lambda V, t: ocv(st['soc']), [])
    # 2) chargeur
    c.add('V', c.n('vc'), -1, p['vchg'])
    R('vc', 'chgin', 0.5)                                      # chargeur + câble
    c.add('D', c.n('chgin'), c.n('chg'), 5e-6, 1.1)            # Dchg (Schottky 5 A) : pas de retour batterie -> prise
    # 3) entrée de charge (inchangée depuis la v2)
    c.add('PM', c.n('chg'), c.n('cg'), c.n('chs'))
    c.add('PM', c.n('vb'), c.n('cg'), c.n('chs'))
    R('chs', 'cg', 100e3); R('cg', 'c5', 47e3)
    c.add('NPN', c.n('c5'), c.n('b5'), -1)
    R('chgin', 'b5', 47e3); R('b5', '0', 100e3)
    c.add('NPN', c.n('b5'), c.n('b7'), -1)
    c.add('V', c.n('gchg'), -1, lambda t: 0.0)
    R('gchg', 'b7', 10e3); R('b7', '0', 100e3)
    R('chgin', 'chgdet', 100e3); R('chgdet', '0', 22e3)
    # 4) surtension (inchangée)
    R('vb', 'r1', 1.05e6); R('r1', '0', 100e3); R('chgin', 'r1', 680e3); C('r1', '0', 10e-9)
    TL431('k1', 'r1')
    c.add('PM', c.n('cg'), c.n('g3'), c.n('chs'), 0.2, 1.7)
    R('chs', 'g3', 10e3); R('g3', 'k1', 10e3)
    # 5) interrupteur principal + maintien
    c.add('PM', c.n('vsh'), c.n('g1'), c.n('vb'))            # M1
    R('vb', 'g1', 100e3); R('g1', 'c2', 4.7e3)
    c.add('NPN', c.n('c2'), c.n('b2'), -1)                   # Q2
    R('h', 'b2', 47e3); R('b2', '0', 100e3)
    C('h', '0', 22e-6); R('h', '0', 100e3)
    c.add('V', c.n('st0'), -1, p['vstart'])
    R('st0', 'st', 22e3); c.add('D', c.n('st'), c.n('h'), 1e-8, 1.05)
    c.add('BV', c.n('hg0'), -1, lambda V, t: 3.3 * V('en') * (0.0 if p.get('t_eteindre') and t >= p['t_eteindre'] else 1.0), ['en'])
    R('hg0', 'hg', 1e3); c.add('D', c.n('hg'), c.n('h'), 1e-8, 1.05)
    # 6) courant : shunt + INA180A1 (gain 20 -> 0,2 V/A)
    R('vsh', 'vsw', 0.01)
    c.add('BV', c.n('ima'), -1, lambda V, t: min(max(20 * (V('vsh') - V('vsw')), 0), 3.3) * V('en'), ['vsh', 'vsw', 'en'])
    # 7) SURVEILLANCE MATÉRIELLE (alimentée seulement robot allumé, par Mt qui partage la grille de M1)
    c.add('PM', c.n('vtop'), c.n('g1'), c.n('vb'), 0.2, 1.7)  # Mt (BSS84)
    R('vtop', 'r10', 12.1e3); R('r10', 'r25', 210); R('r25', '0', 4.7e3)   # Rt, Rm, Rb
    R('ima', 'r10', 16.2e3)                                   # Ri : compensation I x 0,15 ohm
    C('r10', '0', 100e-9)
    R('vtop', 'k10', 10e3); TL431('k10', 'r10')               # U10
    R('vtop', 'k25', 10e3); TL431('k25', 'r25')               # U25
    # 10 % : arrêt total (étire l'impulsion avec Ck)
    R('k10', 'd10', 4.7e3); c.add('D', c.n('d10'), c.n('kc'), 1e-8, 1.05)
    C('kc', '0', 47e-6); R('kc', 'kb', 100e3); R('kb', '0', 22e3)
    c.add('NPN', c.n('h'), c.n('kb'), -1)                     # Qk : vide le noeud de maintien
    # 25 % : verrou moteurs (anti-rebond Cset ~0,5 s)
    R('k25', 'nset', 470e3); C('nset', '0', 4.7e-6); R('nset', '0', 220e3)
    c.add('D', c.n('nset'), c.n('ns2'), 1e-14, 1.0)            # Dset : seuil, rien ne passe en marche normale
    R('ns2', 'nb', 100e3); R('nb', '0', 100e3)
    c.add('NPN', c.n('lkn'), c.n('nb'), -1)                   # Q8
    R('vb', 'lkn', 1e6)                                       # Ra
    c.add('PM', c.n('lk'), c.n('lkn'), c.n('vb'), 0.2, 1.7)   # M5 (BSS84)
    R('lk', 'nb', 1e6)                                        # Rfb
    # front montant du verrou -> arrêt complet (une seule fois)
    C('lk', 'ke', 4.7e-6); c.add('D', -1, c.n('ke'), 1e-8, 1.05); R('ke', 'kb', 100e3)
    # chargeur branché -> verrou levé
    R('chgin', 'b9', 100e3); R('b9', '0', 47e3)
    c.add('NPN', c.n('nb'), c.n('b9'), -1)                    # Q9
    # 8) interrupteur moteurs M4
    c.add('PM', c.n('vmot'), c.n('gm'), c.n('vsw'))           # M4
    R('vsw', 'gm', 100e3); R('gm', 'c10', 4.7e3)
    c.add('NPN', c.n('c10'), c.n('b10'), -1)                  # Q10
    R('vsw', 'b10', 100e3); R('b10', '0', 100e3)
    c.add('NPN', c.n('b10'), c.n('b11'), -1)                  # Q11
    R('lk', 'b11', 1e6); R('b11', '0', 1e6)
    R('vmot', 'msen', 100e3); R('msen', '0', 22e3)
    # 9) charges
    C('vsw', '0', 470e-6); R('vsw', '0', 10e3)
    C('vmot', '0', 220e-6)
    imot, ikick = p['imot'], p['ikick']
    c.add('BI', c.n('vmot'), -1, lambda V, t: (imot(t) + ikick(t)) * min(max(V('vmot') / 11, 0), 1.3) * V('vit'), ['vmot', 'vit'])
    c.add('BI', c.n('vsw'), -1, lambda V, t: (0.469 + 0.825 * p['tx']) * V('en') / min(max(V('vsw'), 3), 20), ['vsw', 'en'])
    c.add('BV', c.n('en'), -1, lambda V, t: sig(3 * (V('vsw') - 4.5)), ['vsw'])
    R('vsw', 'adc', 30e3); R('adc', '0', 10e3); C('adc', '0', 100e-9)
    # 10) modèle du programme : estimation + ralentissement >= 90 %
    vc90 = ocv(0.90); p['vc90'] = vc90
    c.add('BV', c.n('vest'), -1, lambda V, t: 4 * V('adc') + 5 * V('ima') * 0.18, ['adc', 'ima'])
    R('vest', 'vfil', 10e3); C('vfil', '0', 10e-6)
    c.add('BV', c.n('vit'), -1, lambda V, t: V('en') * (1 - 0.5 * sig(60 * (V('vfil') - vc90))), ['en', 'vfil'])
    # capacités parasites (convergence)
    for nd in ['lkn', 'lk', 'nb', 'b9', 'b10', 'b11', 'c10', 'gm', 'k10', 'k25', 'kb', 'ke', 'd10', 'vtop', 'g1', 'c2', 'b2',
               'cg', 'chs', 'c5', 'b5', 'k1', 'g3', 'msen', 'st', 'hg', 'b7', 'chgdet', 'chgin', 'vsh', 'nset', 'r25', 'ns2']:
        C(nd, '0', 100e-12)
    C('g1', 'vb', 2e-9); C('cg', 'chs', 4e-9); C('gm', 'vsw', 2e-9)
    return c, st
