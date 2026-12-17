"""Outils pour dessiner un schéma LTspice ENTIÈREMENT CÂBLÉ (fils visibles, pas d'étiquettes de liaison).

- On place chaque composant à la main (position d'une broche + orientation).
- Un routeur (A* sur la grille de 16 de LTspice) trace les fils de chaque net. Il ne touche jamais
  un autre net : il ne passe pas sur une broche, ne longe pas un autre fil, et ne le croise qu'à angle
  droit (en LTspice, deux fils qui se croisent sans extrémité commune ne sont pas reliés).
- La masse est dessinée avec le symbole de masse habituel.
- verifier() relit le .asc écrit comme LTspice et compare les connexions au netlist attendu.
- apercu_svg() dessine les symboles pour contrôler la lisibilité sans LTspice.
"""
import heapq, re

G = 16
PINS = {
    'res':     {'1': (16, 16), '2': (16, 96)},
    'cap':     {'1': (16, 0), '2': (16, 64)},
    'voltage': {'+': (0, 16), '-': (0, 96)},
    'bv':      {'+': (0, 16), '-': (0, 96)},
    'diode':   {'A': (16, 0), 'K': (16, 64)},
    'npn':     {'C': (64, 0), 'B': (0, 48), 'E': (64, 96)},
    'pmos':    {'D': (48, 0), 'G': (0, 80), 'S': (48, 96)},
}
SORTIE = {  # direction dans laquelle le fil quitte chaque broche (orientation R0)
    'res': {'1': (0, -1), '2': (0, 1)}, 'cap': {'1': (0, -1), '2': (0, 1)},
    'voltage': {'+': (0, -1), '-': (0, 1)}, 'bv': {'+': (0, -1), '-': (0, 1)},
    'diode': {'A': (0, -1), 'K': (0, 1)},
    'npn': {'C': (0, -1), 'B': (-1, 0), 'E': (0, 1)},
    'pmos': {'D': (0, -1), 'G': (-1, 0), 'S': (0, 1)},
}
CORPS = {  # rectangle occupé par le dessin du symbole (orientation R0)
    'res': (0, 16, 32, 96), 'cap': (0, 0, 32, 64), 'diode': (0, 0, 32, 64),
    'voltage': (-32, 16, 32, 96), 'bv': (-32, 16, 32, 96),
    'npn': (0, 0, 64, 96), 'pmos': (0, 0, 48, 96),
}
SYMETRIQUE = {'res', 'cap'}

def rot(px, py, r):
    return {'R0': (px, py), 'R90': (-py, px), 'R180': (-px, -py), 'R270': (py, -px),
            'M0': (-px, py), 'M180': (px, -py)}[r]


class Schema:
    def __init__(self, composants):
        # composants : {nom: (symbole, valeur, spiceline, {broche: net})}
        self.def_ = composants
        self.place_ = {}      # nom -> (x, y, rot)
        self.vp = []          # broches virtuelles : (net, (x, y), direction, étiquette)
        self.etiq = {}        # net -> (broche ou point) où écrire son nom
        self.textes = []
        self.fils = []        # (net, [points])
        self.masses = []
        self.imposes = []     # (net, [points]) : rails tracés à la main
        self.fenetres = {}    # nom -> lignes WINDOW imposées (position des textes)

    # --- placement : on donne la position d'une broche
    def mettre(self, nom, r, broche, x, y):
        sym = self.def_[nom][0]
        px, py = rot(*PINS[sym][broche], r)
        assert (x - px) % G == 0 and (y - py) % G == 0, nom
        self.place_[nom] = (x - px, y - py, r)

    def broches(self, nom):
        sym = self.def_[nom][0]
        x, y, r = self.place_[nom]
        out = {}
        for b, (px, py) in PINS[sym].items():
            dx, dy = rot(px, py, r)
            sx, sy = rot(*SORTIE[sym][b], r)
            out[b] = ((x + dx, y + dy), (sx, sy))
        return out

    def corps(self, nom):
        sym = self.def_[nom][0]
        x, y, r = self.place_[nom]
        x1, y1, x2, y2 = CORPS[sym]
        a, b = rot(x1, y1, r), rot(x2, y2, r)
        return (x + min(a[0], b[0]), y + min(a[1], b[1]), x + max(a[0], b[0]), y + max(a[1], b[1]))

    def rail(self, net, *pts):
        self.imposes.append((net, list(pts)))

    def orienter_symetriques(self, tours=3, fixes=()):
        """Résistances / condensateurs : chaque broche prend le net dont les autres broches sont le plus près."""
        for _ in range(tours):
            pos = {}
            for nom in self.place_:
                for b, (pt, d) in self.broches(nom).items():
                    pos.setdefault(self.def_[nom][3][b], []).append((nom, pt))
            for net, pts in self.imposes:
                for p0, p1 in zip(pts, pts[1:]):   # tous les points du rail
                    pos.setdefault(net, []).extend(('rail', q) for ab in pas(p0, p1) for q in ab)
            for net, pt, d, _ in self.vp:
                pos.setdefault(net, []).append(('vp', pt))
            for nom in self.place_:
                sym, val, spice, nets = self.def_[nom]
                if sym not in SYMETRIQUE or nom in fixes: continue
                bp = self.broches(nom)
                (b1, (p1, _)), (b2, (p2, _)) = bp.items()
                n1, n2 = nets[b1], nets[b2]
                sorties = {pt: d for b_, (pt, d) in bp.items()}
                def dist(pt, net):
                    if net == '0': return 0 if sorties[pt][1] > 0 else 400   # la masse en bas
                    autres = [q for (o, q) in pos.get(net, []) if o != nom]
                    return min((abs(pt[0] - q[0]) + abs(pt[1] - q[1]) for q in autres), default=0)
                if dist(p1, n2) + dist(p2, n1) < dist(p1, n1) + dist(p2, n2):
                    self.def_[nom] = (sym, val, spice, {b1: n2, b2: n1})

    def virtuelle(self, net, x, y, d, texte=None):
        """Bout de fil qui porte le nom d'un nœud lu par une source comportementale (ex. REF du TL431)."""
        self.vp.append((net, (x, y), d, texte))

    # --- routage
    def router(self, ordre=None, bornes=(0, 0, 6000, 4000), zones_molles=()):
        self.bornes = bornes
        bloque = set()
        for nom in self.place_:
            x1, y1, x2, y2 = self.corps(nom)
            for gx in range(x1 // G, x2 // G + 1):
                for gy in range(y1 // G, y2 // G + 1):
                    bloque.add((gx * G, gy * G))
        broche_net, sortie = {}, {}
        par_net = {}
        for nom in self.place_:
            for b, (pt, d) in self.broches(nom).items():
                net = self.def_[nom][3][b]
                assert pt not in broche_net or broche_net[pt] == net, (nom, b, pt)
                broche_net[pt] = net; sortie[pt] = d
                bloque.discard(pt)
                if net == '0':
                    self.masses.append((pt, d))
                else:
                    par_net.setdefault(net, []).append(pt)
        for net, pt, d, _ in self.vp:
            broche_net[pt] = net; sortie[pt] = d; bloque.discard(pt)
            par_net.setdefault(net, []).append(pt)
        self.broche_net = broche_net
        # occupation : arête -> net ; point -> {net: 'fil' | 'sommet'}
        arete, point = {}, {}
        def occuper(net, pts, sommets_aussi=True):
            for p, q in zip(pts, pts[1:]):
                for a, b in pas(p, q):
                    arete[cle(a, b)] = net
                    point.setdefault(a, {}).setdefault(net, 'fil'); point.setdefault(b, {}).setdefault(net, 'fil')
            for p in (pts[0], pts[-1]) + tuple(coudes(pts)):
                point.setdefault(p, {})[net] = 'sommet'
        for pt, net in broche_net.items():
            point.setdefault(pt, {})[net] = 'sommet'
        # masses : petit fil puis symbole de masse
        for pt, d in self.masses:
            fin = (pt[0] + d[0] * G, pt[1] + d[1] * G)
            self.fils.append(('0', [pt, fin])); occuper('0#%d_%d' % pt, [pt, fin])
            bloque.discard(fin)
        arbres = {}
        for net, pts in self.imposes:
            self.fils.append((net, pts)); occuper(net, pts)
            a = arbres.setdefault(net, set())
            for p, q in zip(pts, pts[1:]):
                for u_, v_ in pas(p, q): a.add(u_); a.add(v_)
            for p in a: bloque.discard(p)
        molle = set()
        zones_molles = list(zones_molles)
        for nom, (x, y, r) in self.place_.items():
            sym, val, spice, nets = self.def_[nom]
            if nom in self.fenetres:
                continue
            if sym in ('bv', 'voltage'):
                if len(val) > 22: zones_molles.append((x - 48, y + 128, x - 40 + 9 * len(val), y + 160))
                else: zones_molles.append((x + 32, y + 16, x + 40 + 9 * max(len(val), len(nom)), y + 80))
            elif r in ('R0', 'M0', 'M180'):
                zones_molles.append((x + 32, y + 24, x + 40 + 9 * max(len(val), len(nom)), y + 80))
        for (x1, y1, x2, y2) in zones_molles:
            for gx in range(x1 // G, x2 // G + 1):
                for gy in range(y1 // G, y2 // G + 1):
                    molle.add((gx * G, gy * G))
        def etendue(n):
            xs = [p[0] for p in par_net[n]]; ys = [p[1] for p in par_net[n]]
            return max(xs) - min(xs) + max(ys) - min(ys)
        nets = [n for n in (ordre or []) if n in par_net] + sorted((n for n in par_net if n not in (ordre or [])), key=etendue)
        vus = set()
        self.echecs = []
        for net in nets:
            if net in vus: continue
            vus.add(net)
            pins = par_net[net]
            arbre = set(arbres.get(net, ()))
            if not arbre:
                if len(pins) < 2: continue
                arbre = {pins[0]}
            reste = [p for p in pins if p not in arbre]
            while reste:
                # broche la plus proche de l'arbre
                reste.sort(key=lambda p: min(abs(p[0] - a[0]) + abs(p[1] - a[1]) for a in arbre))
                dep = reste.pop(0)
                chemin = self._astar(net, dep, sortie[dep], arbre, broche_net, sortie, bloque, arete, point, molle)
                if not chemin:
                    self.echecs.append((net, dep)); continue
                self.fils.append((net, chemin)); occuper(net, chemin)
                for p, q in zip(chemin, chemin[1:]):
                    for a, b in pas(p, q): arbre.add(a); arbre.add(b)
                arbre.add(dep)
        return self.echecs

    def _astar(self, net, dep, d0, arbre, broche_net, sortie, bloque, arete, point, molle):
        X0, Y0, X1, Y1 = self.bornes
        def autre_fil(p):
            return {n: t for n, t in point.get(p, {}).items() if n != net}
        def h(p):
            return min(abs(p[0] - a[0]) + abs(p[1] - a[1]) for a in arbre) // G
        depart = (dep, d0, False)
        file = [(h(dep), 0, dep, d0, False, None)]
        meilleur = {}
        parent = {}
        n = 0
        while file:
            f, g, p, d, traverse, par = heapq.heappop(file)
            etat = (p, d, traverse)
            if etat in meilleur and meilleur[etat] <= g: continue
            meilleur[etat] = g; parent[etat] = par
            n += 1
            if n > 400000: return None
            if p != dep and p in arbre and not traverse:
                # arrivée sur une broche : seulement par son côté sortie
                if p in broche_net and p in sortie:
                    s = sortie[p]
                    if (d[0], d[1]) != (-s[0], -s[1]): continue
                pts = [p]; e = etat
                while parent[e] is not None:
                    e = parent[e]; pts.append(e[0])
                pts.reverse()
                return simplifier(pts)
            for nd in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if nd == (-d[0], -d[1]): continue
                if traverse and nd != d: continue           # on ne tourne pas sur un croisement
                if p == dep and nd != d0: continue           # on quitte la broche par sa sortie
                q = (p[0] + nd[0] * G, p[1] + nd[1] * G)
                if not (X0 <= q[0] <= X1 and Y0 <= q[1] <= Y1): continue
                if cle(p, q) in arete and arete[cle(p, q)] != net: continue
                if q in broche_net and broche_net[q] != net: continue
                if q in bloque and q not in arbre: continue
                autres = autre_fil(q)
                tr = False
                if autres:
                    if any(t == 'sommet' for t in autres.values()): continue
                    # croisement à angle droit seulement
                    a1 = cle(q, (q[0] + nd[0] * G, q[1] + nd[1] * G))
                    if a1 in arete and arete[a1] != net: continue
                    tr = True
                    if q in arbre: continue
                voisin = 0
                for vx, vy in ((G, 0), (-G, 0), (0, G), (0, -G)):
                    if any(n_ != net for n_ in point.get((q[0] + vx, q[1] + vy), ())): voisin = 2
                cout = 1 + (6 if nd != d and p != dep else 0) + (25 if tr else 0) + (5 if q in molle else 0) + voisin
                g2 = g + cout
                heapq.heappush(file, (g2 + h(q), g2, q, nd, tr, etat))
        return None

    # --- écriture du .asc
    def ecrire(self, chemin, feuille, textes, directives, y_dir, sans_accents):
        L = ['Version 4', 'SHEET 1 %d %d' % feuille]
        for net, pts in self.fils:
            for p, q in zip(pts, pts[1:]):
                L.append('WIRE %d %d %d %d' % (p[0], p[1], q[0], q[1]))
        for pt, d in self.masses:
            L.append('FLAG %d %d 0' % (pt[0] + d[0] * G, pt[1] + d[1] * G))
        for net, pt in self.etiq.items():
            L.append('FLAG %d %d %s' % (pt[0], pt[1], net))
        for net, pt, d, _ in self.vp:
            L.append('FLAG %d %d %s' % (pt[0], pt[1], net))
        for nom, (x, y, r) in self.place_.items():
            sym, val, spice, nets = self.def_[nom]
            s = ['SYMBOL %s %d %d %s' % (sym, x, y, r)]
            if sym in ('res', 'cap'):
                s += ['WINDOW 0 0 56 VBottom 2', 'WINDOW 3 32 56 VTop 2'] if r in ('R90', 'R270') else ['WINDOW 0 36 40 Left 2', 'WINDOW 3 36 76 Left 2']
            if sym in ('bv', 'voltage'):
                s += ['WINDOW 0 40 32 Left 2', 'WINDOW 3 -40 152 Left 2' if len(val) > 22 else 'WINDOW 3 40 72 Left 2']
            if nom in self.fenetres:
                s = s[:1] + self.fenetres[nom]
            s += ['SYMATTR InstName %s' % nom, 'SYMATTR Value %s' % val]
            if spice: s.append('SYMATTR SpiceLine %s' % spice)
            L += s
        for (x, y, taille, t) in textes:
            L.append('TEXT %d %d Left %d %s' % (x, y, taille, t))
        y = y_dir[1]
        for d in directives:
            L.append('TEXT %d %d Left 2 !%s' % (y_dir[0], y, d)); y += 32
        contenu = '\n'.join(L) + '\n'
        open(chemin, 'w', encoding='ascii', errors='strict', newline='\r\n').write(sans_accents(contenu))


def cle(a, b):
    return (a, b) if a <= b else (b, a)

def pas(p, q):
    dx = (q[0] > p[0]) - (q[0] < p[0]); dy = (q[1] > p[1]) - (q[1] < p[1])
    assert dx == 0 or dy == 0
    out, a = [], p
    while a != q:
        b = (a[0] + dx * G, a[1] + dy * G); out.append((a, b)); a = b
    return out

def coudes(pts):
    return [b for a, b, c in zip(pts, pts[1:], pts[2:]) if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0])]

def simplifier(pts):
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]):
            out.append(b)
    out.append(pts[-1])
    return out


# ------------------------------------------------------------------ vérification indépendante
def verifier(chemin_asc, attendu):
    """Relit le .asc comme LTspice. Connexions par les fils SEULEMENT (+ masse) ; chaque étiquette
    doit être sur un net déjà relié par fil (elle ne fait que le nommer). attendu : {nom: {broche: net}}."""
    asc = open(chemin_asc, encoding='ascii').read().splitlines()
    fils, flags, pins, cur = [], [], [], None
    for l in asc:
        m = re.match(r'WIRE (-?\d+) (-?\d+) (-?\d+) (-?\d+)$', l)
        if m: fils.append(tuple(map(int, m.groups()))); continue
        m = re.match(r'FLAG (-?\d+) (-?\d+) (\S+)$', l)
        if m: flags.append((int(m[1]), int(m[2]), m[3])); continue
        m = re.match(r'SYMBOL (\S+) (-?\d+) (-?\d+) (\S+)$', l)
        if m: cur = [m[1], int(m[2]), int(m[3]), m[4]]; continue
        m = re.match(r'SYMATTR InstName (\S+)$', l)
        if m and cur:
            for b, (px, py) in PINS[cur[0]].items():
                dx, dy = rot(px, py, cur[3]); pins.append((cur[1] + dx, cur[2] + dy, m[1], b, cur[0]))
    par = {}
    def f(a):
        par.setdefault(a, a)
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    def u(a, b): par[f(a)] = f(b)
    pts = {(x, y) for x, y, *_ in pins} | {(x, y) for x, y, _ in flags}
    for x1, y1, x2, y2 in fils: pts |= {(x1, y1), (x2, y2)}
    for x1, y1, x2, y2 in fils:
        u((x1, y1), (x2, y2))
        for (x, y) in pts:
            if min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2) and (x1 == x2 == x or y1 == y2 == y):
                u((x, y), (x1, y1))
    for x, y, n in flags:
        if n == '0': u((x, y), 'MASSE')
    erreurs = []
    # noms donnés par les étiquettes (hors masse)
    nom_groupe = {}
    for x, y, n in flags:
        if n == '0': continue
        g = f((x, y))
        if g in nom_groupe and nom_groupe[g] != n:
            erreurs.append('deux noms sur le même net : %s et %s' % (nom_groupe[g], n))
        nom_groupe[g] = n
    if len(set(nom_groupe.values())) != len(nom_groupe):
        vus = {}
        for g, n in nom_groupe.items(): vus.setdefault(n, []).append(g)
        for n, gs in vus.items():
            if len(gs) > 1: erreurs.append("l'étiquette %s est sur %d morceaux non reliés par fil" % (n, len(gs)))
    # groupe -> net attendu (pièces non symétriques)
    groupe_net = {f('MASSE'): '0'}
    for g, n in nom_groupe.items(): groupe_net.setdefault(g, n)
    def poser(g, n, qui):
        if g in groupe_net and groupe_net[g] != n:
            erreurs.append('%s : relié à %s au lieu de %s' % (qui, groupe_net[g], n))
        else:
            groupe_net[g] = n
    sym_pins = {}
    for x, y, inst, b, sym in pins:
        if sym in SYMETRIQUE:
            sym_pins.setdefault(inst, []).append(f((x, y)))
        else:
            poser(f((x, y)), attendu[inst][b], '%s.%s' % (inst, b))
    for inst, gs in sym_pins.items():
        voulu = sorted(attendu[inst].values())
        connus = [groupe_net.get(g) for g in gs]
        if None in connus:
            # un des deux nets n'a pas d'autre pièce : on le déduit
            for g, c in zip(gs, connus):
                if c is None:
                    autre = [n for n in voulu]
                    for c2 in connus:
                        if c2 in autre: autre.remove(c2)
                    groupe_net[g] = autre[0]
            connus = [groupe_net.get(g) for g in gs]
        if sorted(connus) != voulu:
            erreurs.append('%s : relié à %s au lieu de %s' % (inst, connus, voulu))
    # chaque net attendu = un seul groupe
    net_groupes = {}
    for g, n in groupe_net.items(): net_groupes.setdefault(n, set()).add(g)
    for n, gs in net_groupes.items():
        if len(gs) > 1: erreurs.append('net %s coupé en %d morceaux' % (n, len(gs)))
    # nœuds lus par les sources comportementales
    expr = ' '.join(l for l in asc if 'SYMATTR Value' in l or l.startswith('TEXT'))
    noms = set(nom_groupe.values())
    for n in sorted(set(re.findall(r'V\((\w+)\)', expr))):
        if n not in noms: erreurs.append('V(%s) utilisé mais aucun nœud ne porte ce nom' % n)
    return erreurs, len(pins), len(fils)


# ------------------------------------------------------------------ aperçu
def apercu_svg(chemin_asc, sortie, taille):
    asc = open(chemin_asc, encoding='ascii').read().splitlines()
    W, H = taille
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" style="background:#fff;font-family:sans-serif">' % (W, H),
         '<g stroke="#000" stroke-width="2" fill="none">']
    dessins = {
        'res': [('L', [(16, 16), (16, 24), (0, 28), (32, 36), (0, 44), (32, 52), (0, 60), (32, 68), (0, 76), (32, 84), (16, 88), (16, 96)])],
        'cap': [('L', [(16, 0), (16, 24)]), ('L', [(0, 24), (32, 24)]), ('L', [(0, 40), (32, 40)]), ('L', [(16, 40), (16, 64)])],
        'diode': [('L', [(16, 0), (16, 20)]), ('L', [(0, 20), (32, 20), (16, 44), (0, 20)]), ('L', [(0, 44), (32, 44)]), ('L', [(16, 44), (16, 64)])],
        'voltage': [('C', (0, 56, 40)), ('L', [(0, 16), (0, 16)]), ('L', [(-8, 36), (8, 36)]), ('L', [(0, 28), (0, 44)]), ('L', [(-8, 76), (8, 76)])],
        'bv': [('L', [(0, 16), (-32, 56), (0, 96), (32, 56), (0, 16)]), ('L', [(-8, 36), (8, 36)]), ('L', [(0, 28), (0, 44)]), ('L', [(-8, 76), (8, 76)])],
        'npn': [('L', [(0, 48), (16, 48)]), ('L', [(16, 16), (16, 80)]), ('L', [(16, 32), (64, 0)]), ('L', [(16, 64), (64, 96)]), ('L', [(48, 80), (64, 96), (44, 92)])],
        'pmos': [('L', [(0, 80), (16, 80), (16, 16)]), ('L', [(24, 16), (24, 80)]), ('L', [(48, 0), (48, 16), (24, 16)]), ('L', [(24, 80), (48, 80), (48, 96)]), ('L', [(24, 48), (48, 48), (48, 96)]), ('L', [(32, 40), (24, 48), (32, 56)])],
    }
    cur = None
    for l in asc:
        p = l.split()
        if l.startswith('WIRE'):
            x1, y1, x2, y2 = map(int, p[1:]); o.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#036"/>' % (x1, y1, x2, y2))
        elif l.startswith('WINDOW 3') and cur:
            fen3 = (int(p[2]), int(p[3]))
        elif l.startswith('SYMBOL'):
            sym, x, y, r = p[1], int(p[2]), int(p[3]), p[4]; cur = (sym, x, y, r); fen3 = None
            for k, data in dessins[sym]:
                if k == 'L':
                    pts = ' '.join('%d,%d' % (x + rot(a, b, r)[0], y + rot(a, b, r)[1]) for a, b in data)
                    o.append('<polyline points="%s"/>' % pts)
                else:
                    cx, cy = rot(data[0], data[1], r); o.append('<circle cx="%d" cy="%d" r="%d"/>' % (x + cx, y + cy, data[2]))
        elif l.startswith('SYMATTR InstName') and cur:
            sym, x, y, r = cur
            ox, oy = (40, 44) if r not in ('R90', 'R270') else (-60, -4)
            if sym in ('bv', 'voltage'): ox, oy = 40, 40
            o.append('<text x="%d" y="%d" font-size="15" fill="#000" stroke="none" font-weight="bold">%s</text>' % (x + ox, y + oy, p[2]))
        elif l.startswith('SYMATTR Value') and cur:
            sym, x, y, r = cur
            ox, oy = (40, 78) if r not in ('R90', 'R270') else (-60, 44)
            if sym in ('bv', 'voltage'): ox, oy = fen3 if fen3 else (40, 80)
            v = l.split(' ', 2)[2].replace('&', '&amp;').replace('<', '&lt;')
            o.append('<text x="%d" y="%d" font-size="13" fill="#333" stroke="none">%s</text>' % (x + ox, y + oy, v[:70]))
        elif l.startswith('FLAG'):
            x, y, n = int(p[1]), int(p[2]), p[3]
            if n == '0':
                o.append('<polyline points="%d,%d %d,%d %d,%d %d,%d"/>' % (x - 16, y, x + 16, y, x, y + 16, x - 16, y))
            else:
                o.append('<text x="%d" y="%d" font-size="15" fill="#b40" stroke="none">%s</text>' % (x + 4, y - 4, n))
        elif l.startswith('TEXT'):
            q = l.split(' ', 5); t = q[5][1:].replace('&', '&amp;').replace('<', '&lt;')
            o.append('<text x="%s" y="%s" font-size="%d" fill="#063" stroke="none">%s</text>' % (q[1], q[2], 22 if q[4] == '3' else 15, t[:190]))
    o.append('</g></svg>')
    open(sortie, 'w', encoding='utf-8').write('\n'.join(o))


def conflits(S, marge=16):
    """Composants qui se chevauchent (corps + marge) ou broches au même endroit."""
    noms = list(S.place_)
    out = []
    boites = {n: S.corps(n) for n in noms}
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            A, B = boites[a], boites[b]
            if A[0] - marge < B[2] and B[0] - marge < A[2] and A[1] - marge < B[3] and B[1] - marge < A[3]:
                out.append((a, b))
    return out
