"""Mini simulateur transitoire (MNA + Newton, Euler implicite) pour valider le BMS hybride.
Ce n'est pas LTspice : il sert à vérifier la logique du circuit (seuils, verrouillages, coupure)."""
import math, sys
import numpy as np

VT = 0.02585

def lexp(x):
    # exponentielle limitée (prolongement linéaire au-delà de 40) pour la convergence
    if x > 40:
        e = math.exp(40)
        return e * (1 + x - 40), e
    e = math.exp(x)
    return e, e

def pulse(v1, v2, td, tr, tf, ton, per):
    def f(t):
        if t < td:
            return v1
        tt = (t - td) % per
        if tt < tr:
            return v1 + (v2 - v1) * tt / tr
        if tt < tr + ton:
            return v2
        if tt < tr + ton + tf:
            return v2 + (v1 - v2) * (tt - tr - ton) / tf
        return v1
    return f

class Circuit:
    def __init__(self):
        self.nodes = {}
        self.el = []
        self.nbranch = 0
    def n(self, name):
        if name in ('0', 'gnd'):
            return -1
        if name not in self.nodes:
            self.nodes[name] = len(self.nodes)
        return self.nodes[name]
    def add(self, kind, *args):
        self.el.append([kind] + list(args))

def build(p):
    c = Circuit()
    st = {'soc': p['soc0']}
    def ocv(s):
        s = min(max(s, 0), 1.1)
        return 3 * (3.61 + 0.1244 * s + 0.463 * s * s - 0.6086 * math.exp(-s / 0.0626))
    p['ocv'] = ocv
    R = lambda a, b, v: c.add('R', c.n(a), c.n(b), v)
    C = lambda a, b, v: c.add('C', c.n(a), c.n(b), v)
    # --- 1) batterie
    R('vb', 'bi', 0.15)
    c.add('BV', c.n('bi'), -1, lambda V, t: ocv(st['soc']), [])
    # --- 2) chargeur (défectueux : 14 V) branché jusqu'à 25 s
    c.add('V', c.n('vc'), -1, p['vchg_f'])
    R('vc', 'chg', 0.5)
    # --- 3) interrupteur de charge : 2 P-MOS dos à dos, sources communes (chs)
    c.add('PM', c.n('chg'), c.n('cg'), c.n('chs'))   # M2a : drain côté chargeur
    c.add('PM', c.n('vb'), c.n('cg'), c.n('chs'))    # M2b : drain côté batterie
    R('chs', 'cg', 100e3)            # R20 : grille tirée vers la source -> bloqué par défaut
    R('cg', 'c5', 47e3)              # R21
    c.add('NPN', c.n('c5'), c.n('b5'), -1)           # Q5 : chargeur présent -> charge autorisée
    R('chg', 'b5', 47e3); R('b5', '0', 100e3)        # R22, R23
    c.add('NPN', c.n('b5'), c.n('b7'), -1)           # Q7 : arrêt de charge logiciel
    c.add('V', c.n('gchg'), -1, lambda t: p['chgstop'](t) if callable(p['chgstop']) else p['chgstop'])
    R('gchg', 'b7', 10e3); R('b7', '0', 100e3)       # R24, R25
    # protection surtension matérielle : TL431 + PNP Q6
    R('vb', 'r1', 1.05e6); R('r1', '0', 100e3); R('chg', 'r1', 680e3)  # R26, R27, R28
    def tl431(V, t):
        return 5e-3 / (1 + math.exp(min(max(-(V('r1') - 2.495) / 0.001, -60), 60))) * min(max((V('k1') - 2) / 0.5, 0), 1) + 1e-9 * V('k1')
    c.add('BI', c.n('k1'), -1, tl431, ['r1', 'k1'])
    c.add('PM', c.n('cg'), c.n('b6'), c.n('chs'), 0.2, 1.7)   # M3 (BSS84) : surtension -> grille de M2 = source -> charge coupée
    R('chs', 'b6', 10e3); R('b6', 'k1', 10e3)        # R29, R30
    # capacités parasites (grilles des MOSFET, jonctions) + filtre 10 nF sur REF du TL431
    C('cg', 'chs', 4e-9); C('r1', '0', 10e-9); C('k1', '0', 20e-12); C('b6', 'chs', 70e-12); C('chs', '0', 1e-9)
    C('g1', 'vb', 2e-9); C('c5', '0', 20e-12); C('b5', '0', 20e-12); C('c2', '0', 20e-12)
    # --- 4) interrupteur principal + maintien
    c.add('PM', c.n('vsh'), c.n('g1'), c.n('vb'))    # M1
    R('vb', 'g1', 100e3); R('g1', 'c2', 4.7e3)       # R7, R6
    c.add('NPN', c.n('c2'), c.n('b2'), -1)           # Q2
    R('h', 'b2', 47e3); R('b2', '0', 100e3)          # R13, R14
    C('h', '0', 22e-6); R('h', '0', 100e3)           # C2, R15
    c.add('V', c.n('st0'), -1, pulse(0, 12, p['t_start'], 1e-3, 1e-3, 1.5, p['per_start']))
    R('st0', 'st', 4.7e3); c.add('D', c.n('st'), c.n('h'), 1e-8, 1.05)   # R10, D5 (Schottky)
    # GPIO de maintien de l'ESP32 (modèle du programme)
    c.add('BV', c.n('hg0'), -1, lambda V, t: (0.0 if p.get('reset') and p['reset'] <= t < p['reset'] + 0.6 else 3.3) * V('en') / (1 + math.exp(min(max(-20 * (V('okd') - 1.3), -60), 60))), ['en', 'okd'])
    R('hg0', 'hg', 1e3); c.add('D', c.n('hg'), c.n('h'), 1e-8, 1.05)     # R16, D6
    # --- 5) mesure du courant : shunt 10 mohm + INA180A2 (gain 50)
    R('vsh', 'vsw', 0.01)
    c.add('BV', c.n('ima'), -1, lambda V, t: min(max(50 * (V('vsh') - V('vsw')), 0), 3.3), ['vsh', 'vsw'])
    # --- 6) charges
    C('vsw', '0', 470e-6); R('vsw', '0', 10e3)
    imot = pulse(0, 2, p['t_moteurs'], 10e-3, 10e-3, 12, 20)
    ikick = pulse(0, 4, p['t_moteurs'], 10e-3, 300e-3, 1e-6, 20)
    istall = pulse(0, 4, 70, 10e-3, 10e-3, 1.5, 1000)
    c.add('BI', c.n('vsw'), -1, lambda V, t: (imot(t) + ikick(t) + istall(t)) * min(max(V('vsw') / 11, 0), 1.3) * V('okmot'), ['vsw', 'okmot'])
    c.add('BI', c.n('vsw'), -1, lambda V, t: (0.469 + 0.825 * 0.1) * V('en') / min(max(V('vsw'), 3), 20), ['vsw', 'en'])
    c.add('BV', c.n('en'), -1, lambda V, t: 1 / (1 + math.exp(min(max(-3 * (V('vsw') - 4.5), -40), 40))), ['vsw'])
    # --- 7) mesure de tension (pont sur vsw) -> ADC
    R('vsw', 'adc', 30e3); R('adc', '0', 10e3); C('adc', '0', 100e-9)
    # --- 8) modèle du programme de l'ESP32
    vc25, vc30 = ocv(0.25), ocv(0.30)
    p['vc25'], p['vc30'] = vc25, vc30
    c.add('BV', c.n('vest'), -1, lambda V, t: 4 * V('adc') + 2 * V('ima') * 0.18, ['adc', 'ima'])
    R('vest', 'vfil', 10e3); C('vfil', '0', 30e-6)
    c.add('BV', c.n('ok'), -1, lambda V, t: V('en') / (1 + math.exp(min(max(-60 * (V('vfil') - (vc25 + (1 - V('okf')) * (vc30 - vc25))), -40), 40))), ['en', 'vfil', 'okf'])
    R('ok', 'okf', 1e3); C('okf', '0', 10e-6)
    c.add('BV', c.n('okmot'), -1, lambda V, t: V('ok'), ['ok'])
    c.add('BV', c.n('od0'), -1, lambda V, t: 3.3 * V('ok'), ['ok'])
    c.add('D', c.n('od0'), c.n('okd'), 1e-14, 1.0)
    C('okd', '0', 100e-6); R('okd', '0', 50e3)
    return c, st

def simulate(p, tstop, dt0=5e-3, sonde=(), build_fn=None):
    c, st = (build_fn or build)(p)
    N = len(c.nodes)
    # branches des sources de tension
    nb = 0
    for e in c.el:
        if e[0] in ('V', 'BV'):
            e.append(N + nb); nb += 1
    M = N + nb
    idx = c.nodes
    x = np.zeros(M)
    for k, v in p.get('ic', {}).items():
        x[idx[k]] = v
    def stamp(x, xp, t, dt):
        F = np.zeros(M); J = np.zeros((M, M))
        Vget = lambda name: 0.0 if name == '0' else x[idx[name]]
        def add_i(a, b, i, g_pairs):
            if a >= 0: F[a] += i
            if b >= 0: F[b] -= i
            for (k, g) in g_pairs:
                if k < 0: continue
                if a >= 0: J[a, k] += g
                if b >= 0: J[b, k] -= g
        v = lambda k: 0.0 if k < 0 else x[k]
        vp = lambda k: 0.0 if k < 0 else xp[k]
        for k in range(N):
            F[k] += 1e-12 * x[k]; J[k, k] += 1e-12
        for e in c.el:
            kind = e[0]
            if kind == 'R':
                a, b, r = e[1:4]; g = 1 / r
                add_i(a, b, g * (v(a) - v(b)), [(a, g), (b, -g)])
            elif kind == 'C':
                a, b, cap = e[1:4]; g = cap / dt
                add_i(a, b, g * ((v(a) - v(b)) - (vp(a) - vp(b))), [(a, g), (b, -g)])
            elif kind in ('V', 'BV'):
                a, b, f = e[1], e[2], e[3]; br = e[-1]
                ib = x[br]
                if a >= 0: F[a] += ib; J[a, br] += 1
                if b >= 0: F[b] -= ib; J[b, br] -= 1
                if kind == 'V':
                    E = f(t)
                else:
                    E = f(Vget, t)
                F[br] = v(a) - v(b) - E
                if a >= 0: J[br, a] += 1
                if b >= 0: J[br, b] -= 1
                if kind == 'BV':
                    for dn in e[4]:
                        k = idx[dn]; h = 1e-6
                        x[k] += h; E2 = f(Vget, t); x[k] -= h
                        J[br, k] -= (E2 - E) / h
            elif kind == 'BI':
                a, b, f, deps = e[1:5]
                i0 = f(Vget, t); pairs = []
                for dn in deps:
                    k = idx[dn]; h = 1e-6
                    x[k] += h; i2 = f(Vget, t); x[k] -= h
                    pairs.append((k, (i2 - i0) / h))
                add_i(a, b, i0, pairs)
            elif kind == 'D':
                a, k_, Is, n = e[1:5]
                vd = v(a) - v(k_)
                ex, dex = lexp(vd / (n * VT))
                i = Is * (ex - 1); g = Is * dex / (n * VT) + 1e-12
                add_i(a, k_, i, [(a, g), (k_, -g)])
            elif kind in ('NPN', 'PNP'):
                cc, bb, ee = e[1:4]
                s = 1 if kind == 'NPN' else -1
                Is, Bf, Br = 1e-14, (e[4] if len(e) > 4 else 250), 5
                vbe = s * (v(bb) - v(ee)); vbc = s * (v(bb) - v(cc))
                ef, def_ = lexp(vbe / VT); er, der = lexp(vbc / VT)
                If = Is * (ef - 1); Ir = Is * (er - 1)
                gf = Is * def_ / VT; gr = Is * der / VT
                ic = If - Ir - Ir / Br; ib = If / Bf + Ir / Br
                # courants entrants dans le composant par C et B (sortants des noeuds)
                # dérivées par rapport à vbe et vbc
                dic_dvbe, dic_dvbc = gf, -gr * (1 + 1 / Br)
                dib_dvbe, dib_dvbc = gf / Bf, gr / Br
                # vbe = s(vb-ve), vbc = s(vb-vc)
                def grads(dvbe, dvbc):
                    return [(bb, s * (dvbe + dvbc)), (ee, -s * dvbe), (cc, -s * dvbc)]
                # courant qui entre dans le collecteur = s*ic ; on l'écrit comme courant c -> e
                add_i(cc, ee, s * ic, [(k, s * g) for k, g in grads(dic_dvbe, dic_dvbc)])
                add_i(bb, ee, s * ib, [(k, s * g) for k, g in grads(dib_dvbe, dib_dvbc)])
                for k in (bb, cc, ee):
                    if k >= 0: J[k, k] += 1e-12
            elif kind == 'PM':
                d, g, s_ = e[1:4]
                Kp, Vt, lam = (e[4], e[5], 0.01) if len(e) > 4 else (8.0, 3.0, 0.01)
                def ich(vd, vg, vs):
                    # courant source -> drain (P-MOS), symétrique
                    sgn = 1
                    if vd > vs:  # inversion source/drain
                        vd, vs = vs, vd; sgn = -1
                    vov = (vs - vg) - Vt; vsd = vs - vd
                    if vov <= 0: return 0.0
                    if vsd < vov:
                        i = Kp * (vov * vsd - vsd * vsd / 2) * (1 + lam * vsd)
                    else:
                        i = Kp / 2 * vov * vov * (1 + lam * vsd)
                    return sgn * i
                vd, vg, vs = v(d), v(g), v(s_)
                i0 = ich(vd, vg, vs); h = 1e-6
                gd = (ich(vd + h, vg, vs) - i0) / h; gg = (ich(vd, vg + h, vs) - i0) / h; gs = (ich(vd, vg, vs + h) - i0) / h
                add_i(s_, d, i0, [(d, gd), (g, gg), (s_, gs)])
                # diode de structure : anode = drain, cathode = source
                vdb = vd - vs; ex, dex = lexp(vdb / VT)
                i = 1e-12 * (ex - 1); gdb = 1e-12 * dex / VT + 1e-12
                add_i(d, s_, i, [(d, gdb), (s_, -gdb)])
        return F, J
    t = 0.0; dt = dt0
    out = []
    xp = x.copy()
    # point de départ : petite résolution statique (dt très grand)
    nxt = 0
    while t < tstop - 1e-12 and not p.get('fin'):   # p['fin'] = True : arrêt anticipé demandé par le scénario
        h = min(dt, tstop - t)
        tn = t + h
        xn = xp.copy()
        ok = False
        for it in range(150):
            F, J = stamp(xn, xp, tn, h)
            try:
                dx = np.linalg.solve(J, -F)
            except np.linalg.LinAlgError:
                break
            dx[:N] = np.clip(dx[:N], -1.0, 1.0)
            xn += dx
            if np.max(np.abs(dx[:N])) < 1e-6:
                ok = True; break
        if ok and p.get('dvmax') and h > 1e-7 and np.max(np.abs(xn[:N] - xp[:N])) > p['dvmax']:
            ok = False   # pas trop grand : une tension a trop bougé (contrôle d'erreur simple)
        if not ok:
            dt = h / 4
            if dt < 1e-10:
                raise RuntimeError(f'pas de convergence à t={t}')
            continue
        # état : charge de la batterie
        if p.get('apres_pas'):
            p['apres_pas'](lambda n: xn[idx[n]], tn, h)   # état du programme de l'ESP32 (modèle)
        irint = (xn[idx['vb']] - xn[idx['bi']]) / 0.15
        st['soc'] = min(max(st['soc'] + irint * h / (p['Qah'] * 3600), 0), 1.1)
        xp = xn; t = tn
        dt = min(dt * 2, dt0)
        if t >= nxt - 1e-12:
            row = {'t': t, 'soc': st['soc'], 'irint': irint}
            for k in sonde:
                row[k] = xn[idx[k]]
            out.append(row); nxt += p.get('pas_sortie', 0.1)
    return out, p
