"""Plan de soudure du BMS v4 SIMPLE sur une plaque à pastilles (pas de 2,54 mm).

- Chaque composant traversant est placé sur la grille de trous (vue de DESSUS).
- Les pistes sont faites DESSOUS, à l'étain (ponts entre pastilles voisines) ou avec du fil nu étamé.
  Le routeur relie chaque net sans jamais toucher un autre net (une pastille = un seul net).
- Quand deux pistes devraient se croiser, il place un STRAP : un petit fil isolé soudé côté composants.
- Le résultat est vérifié (chaque broche sur le bon net, aucun court-circuit) puis dessiné en SVG/PNG.
Usage : py plaque_v4.py [dossier_de_sortie]"""
import heapq, json, os, sys

ICI = os.path.dirname(os.path.abspath(__file__))
L, H = 30, 24            # trous : 30 x 24 -> plaque 7 x 9 cm (dimension courante)

# ---------------------------------------------------------------- empreintes (trous relatifs)
def emp(nom, r='h'):
    base = {
        'R': [(0, 0), (4, 0)],              # résistance 1/4 W couchée (10,16 mm)
        'RS': [(0, 0), (6, 0)],             # shunt 2 W couché (15,24 mm)
        'D': [(0, 0), (4, 0)],              # diode axiale (anode, cathode)
        'C': [(0, 0), (2, 0)],              # condensateur céramique (5,08 mm)
        'E': [(0, 0), (1, 0)],              # chimique radial (+, -) pas de 2,54 mm
        'TO92': [(0, 0), (1, 0), (2, 0)],
        'TO39': [(0, 0), (1, 1), (2, 0)],   # boîtier métal rond (2N1711) : C, B, E ; pattes à 90° sur un cercle de 5,08 mm
        'TO220': [(0, 0), (1, 0), (2, 0)],  # debout
        'TRIM': [(0, 0), (1, 0), (2, 0)],   # ajustable multitour 3296W
        'B2': [(0, 0), (0, 2)],             # bornier à vis 5,08 mm
        'HDR6': [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0)],
        'SIP3': [(0, 0), (1, 0), (2, 0)],      # régulateur à découpage 3 broches (Vin, GND, Vout)
        'DIP8': [(0, 3), (0, 2), (0, 1), (0, 0), (3, 0), (3, 1), (3, 2), (3, 3)],  # broches 1..8, encoche en bas
    }[nom]
    if r in ('v', 'vr'):
        base = [(y, x) for (x, y) in base]
    if r in ('hr', 'vr'):                     # broches dans l'ordre inverse
        mx = max(x for x, y in base); my = max(y for x, y in base)
        base = [(mx - x, my - y) for (x, y) in base]
    return base

# composants : nom -> (empreinte, orientation, x, y, [nets dans l'ordre des broches], valeur, description)
P = {}
def c(nom, e, r, x, y, nets, val, desc=''):
    P[nom] = (e, r, x, y, nets, val, desc)

# ---- bord haut : batterie, interrupteurs de puissance, sorties
c('J1', 'B2', 'h', 1, 1, ['vb', 'bm'], 'BAT', 'batterie : + en haut, - en bas (sorties P+ / P- de la carte de protection 3S)')
c('M1', 'TO220', 'hr', 4, 1, ['vb', 'vsw', 'g1'], 'IRF9530', 'interrupteur principal (électronique) : G, D, S')
c('M4', 'TO220', 'h', 20, 1, ['vb', 'vmot', 'gm'], 'IRF9530', 'interrupteur des moteurs, alimenté directement par +BAT : S, D, G')
c('J3', 'B2', 'h', 28, 1, ['vmot', '0'], 'MOT', '+12 V moteurs (VS des deux LMD18200) et masse')
c('J2', 'B2', 'h', 28, 5, ['vsw', '0'], 'ELEC', '+12 V électronique (GPS, autres modules) et masse')
# ---- marche / maintien (à gauche)
c('R7', 'R', 'v', 3, 2, ['vb', 'g1'], '100k')
c('Q2', 'TO39', 'v', 5, 6, ['g1', 'b2', '0'], '2N1711', 'boîtier métal : C, B, E comme dessiné (ergot à côté de E). Le boîtier est relié au collecteur : il ne doit rien toucher')
c('R14', 'R', 'v', 7, 7, ['b2', '0'], '100k')
c('R10', 'R', 'v', 4, 9, ['b2', 'st'], '22k')
c('D6', 'D', 'vr', 6, 10, ['hg', 'b2'], '1N5819', 'bague (cathode) en haut')
c('R16', 'R', 'vr', 6, 15, ['gp47', 'hg'], '4,7k')
c('J4', 'B2', 'h', 1, 5, ['vb', 'st'], 'START', 'bouton poussoir START (contact momentané)')
c('Rs', 'RS', 'v', 2, 14, ['bm', '0'], '0,05 Ω 2 W', 'shunt de mesure du courant (entre -BAT et la masse du robot)')
# ---- LM358 : U1A (courant) et U1B (comparateur), au centre
c('U1', 'DIP8', 'hr', 13, 7, ['va', 'ninv', '0', '0', 's', 'ref', 'vo', 'vsw'], 'LM358', 'sur support 8 broches, encoche (broche 1) en haut à droite')
c('Cdec', 'C', 'v', 12, 4, ['vsw', '0'], '100 nF', 'découplage du LM358, au plus près')
c('Rin', 'R', 'h', 10, 16, ['bm', 'ninv'], '10k')
c('Rf', 'R', 'v', 18, 5, ['ninv', 'va'], '47k')
c('Ria', 'R', 'v', 19, 11, ['va', 'ia'], '1k')
c('Ri', 'R', 'h', 13, 12, ['s', 'va'], '27k')
# ---- comparateur, référence et commande des moteurs (à droite)
c('Rz', 'R', 'v', 11, 4, ['vsw', 'ref'], '4,7k')
c('U2', 'TO92', 'h', 9, 9, ['ref', '0', 'ref'], 'TL431', 'REF, A, K de gauche à droite (face plate vers le bas)')
c('Rt1', 'R', 'v', 18, 11, ['vsw', 'rtm'], '22k')
c('RV1', 'TRIM', 'v', 18, 16, ['rtm', 's', 'nc'], '5k', 'ajustable multitour : réglage du seuil de 25 %')
c('Rb', 'R', 'v', 21, 14, ['s', '0'], '10k')
c('Cs', 'E', 'h', 23, 15, ['s', '0'], '47 µF', 'chimique : + à gauche')
c('Rh', 'R', 'h', 13, 15, ['vo', 's'], '1M')
c('R43', 'R', 'v', 25, 7, ['b10', 'vo'], '10k')
c('Q10', 'TO39', 'v', 24, 5, ['gm', 'b10', '0'], '2N1711', 'boîtier métal : C, B, E comme dessiné (ergot à côté de E). Le boîtier est relié au collecteur : il ne doit rien toucher')
c('Rgm', 'R', 'v', 23, 1, ['vb', 'gm'], '100k')
# ---- mesures et connecteur vers l'ESP32 (en bas)
c('J5', 'HDR6', 'h', 9, 19, ['v33', 'gp47', 'adc', 'ia', 'msen', '0'], 'ESP32', '3V3, GPIO47, GPIO1, GPIO2, GPIO6, GND')
c('U3', 'SIP3', 'h', 14, 17, ['vsw', '0', 'v33'], 'TSR 1-2433', 'régulateur 12 V -> 3,3 V 1 A (ou Recom R-78E3.3-1.0) : Vin, GND, Vout, face marquée vers le bas')
c('C3', 'E', 'h', 23, 19, ['v33', '0'], '22 µF', 'chimique sortie 3,3 V : + à gauche')
c('R1', 'R', 'v', 9, 4, ['vsw', 'adc'], '30k', 'pont batterie (÷ 4) -> GPIO1')
c('R2', 'R', 'v', 8, 13, ['adc', '0'], '10k')
c('R47', 'R', 'v', 27, 9, ['vmot', 'msen'], '100k', 'moteurs alimentés ? -> GPIO6')
c('R48', 'R', 'v', 26, 15, ['msen', '0'], '22k')

# rails (fil nu de 1 mm² soudé sur toute la longueur) : +12 V électronique en haut, masse en bas
RAILS = [
    ('vb', [(1, 1), (0, 1), (0, 5), (1, 5)]),
    ('vb', [(1, 1), (1, 0), (20, 0), (20, 1)]),     # +BAT -> M1 et M4 (les moteurs ne passent plus par M1)
    ('vb', [(6, 0), (6, 1)]),
    ('vmot', [(21, 1), (21, 0), (28, 0), (28, 1)]),
    ('vsw', [(5, 1), (5, 3), (19, 3)]),
    ('0', [(28, 3), (29, 3), (29, 21), (1, 21)]),
    ('0', [(28, 7), (29, 7)]),
]
PUISSANCE = {'vb', 'vsw', 'vmot', 'bm', '0'}

def trous():
    out = {}
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        for i, (dx, dy) in enumerate(emp(e, r)):
            out[(x + dx, y + dy)] = (nom, i, nets[i])
    return out

HAUTS = set()   # trous sous les boîtiers hauts (LM358, MOSFET, borniers...) : pas de strap par-dessus

def router():
    global HAUTS
    HAUTS = set()
    for nom, v in P.items():
        if v[0] in ('DIP8', 'TO220', 'B2', 'HDR6', 'TRIM', 'E', 'TO92', 'TO39', 'SIP3'):
            HAUTS |= corps(nom)
    pins = trous()
    occ = {p: n for p, (_, _, n) in pins.items() if n != 'nc'}
    for p in pins:
        if pins[p][2] == 'nc': occ[p] = '#nc'
    assert all(0 <= x < L and 0 <= y < H for x, y in pins), 'composant hors de la plaque'
    par_net = {}
    for p, (nom, i, n) in pins.items():
        if n != 'nc': par_net.setdefault(n, []).append(p)
    pistes, straps, echecs = [], [], []
    arbres = {}
    for net, pts in RAILS:
        for a, b_ in zip(pts, pts[1:]):
            dx = (b_[0] > a[0]) - (b_[0] < a[0]); dy = (b_[1] > a[1]) - (b_[1] < a[1])
            q = a
            while q != b_:
                q2 = (q[0] + dx, q[1] + dy)
                assert occ.get(q, net) == net and occ.get(q2, net) == net, ('rail sur une autre broche', net, q2)
                pistes.append((net, q, q2)); occ[q] = net; occ[q2] = net
                arbres.setdefault(net, set()).update((q, q2)); q = q2
    ordre = sorted(par_net, key=lambda n: (n not in PUISSANCE, -len(par_net[n])))
    for net in ordre:
        pts = par_net[net]
        arbre = set(arbres.get(net, ())) or {pts[0]}
        reste = [q for q in pts if q not in arbre]
        while reste:
            reste.sort(key=lambda p: min(abs(p[0] - a[0]) + abs(p[1] - a[1]) for a in arbre))
            dep = reste.pop(0)
            ch = astar(net, dep, arbre, occ)
            if ch is None:
                echecs.append((net, dep)); continue
            for a, b, saut in ch:
                (straps if saut else pistes).append((net, a, b))
                occ[a] = net; occ[b] = net; arbre.add(a); arbre.add(b)
    return pins, pistes, straps, echecs

def astar(net, dep, arbre, occ):
    """Chemin de pastilles libres de dep vers l'arbre du net ; un virage coûte cher (un bout de fil en plus)."""
    xs = [a[0] for a in arbre]; ys = [a[1] for a in arbre]
    bx1, bx2, by1, by2 = min(xs), max(xs), min(ys), max(ys)
    def h(p):
        return max(bx1 - p[0], 0, p[0] - bx2) + max(by1 - p[1], 0, p[1] - by2)
    depart = (dep, None)
    import itertools
    cpt = itertools.count()
    file = [(h(dep), 0, next(cpt), dep, None, None)]
    vu, parent = {}, {}
    while file:
        f, g, _, p, d, par = heapq.heappop(file)
        if (p, d) in vu: continue
        vu[(p, d)] = g; parent[(p, d)] = par
        if p in arbre and p != dep:
            ch = []; e = (p, d)
            while parent[e] is not None:
                (q, dq), saut = parent[e]; ch.append((q, e[0], saut)); e = (q, dq)
            return ch[::-1]
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nd = (dx, dy)
            virage = 4 if d is not None and nd != d else 0
            q = (p[0] + dx, p[1] + dy)
            if 0 <= q[0] < L and 0 <= q[1] < H and occ.get(q, net) == net and (q, nd) not in vu:
                cout = 1 + virage
                heapq.heappush(file, (g + cout + h(q), g + cout, next(cpt), q, nd, ((p, d), False)))
            # strap : fil isolé côté composants, saute 2 à 8 trous en ligne droite
            for k in range(2, 9):
                q = (p[0] + dx * k, p[1] + dy * k)
                if not (0 <= q[0] < L and 0 <= q[1] < H): break
                if (p[0] + dx * (k - 1), p[1] + dy * (k - 1)) in HAUTS: break
                if occ.get(q, net) == net and (q, None) not in vu:
                    cout = 14 + k * 0.3
                    heapq.heappush(file, (g + cout + h(q), g + cout, next(cpt), q, None, ((p, d), True)))
    return None

def morceaux(pistes):
    """Nombre de bouts de fil droits (une piste droite = un fil nu étamé soudé sur les pastilles)."""
    par_net = {}
    for net, a, b in pistes: par_net.setdefault(net, []).append((a, b))
    total = 0
    for net, segs in par_net.items():
        hor = {(min(a[0], b[0]), a[1]) for a, b in segs if a[1] == b[1]}
        ver = {(a[0], min(a[1], b[1])) for a, b in segs if a[0] == b[0]}
        total += sum(1 for (x, y) in hor if (x - 1, y) not in hor) + sum(1 for (x, y) in ver if (x, y - 1) not in ver)
    return total

def verifier(pins, pistes, straps):
    """Reconstruit les liaisons (pistes + straps) et compare aux nets voulus."""
    par = {}
    def f(a):
        par.setdefault(a, a)
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for net, a, b in pistes + straps: par[f(a)] = f(b)
    erreurs = []
    groupe = {}
    for p, (nom, i, n) in pins.items():
        if n == 'nc': continue
        g = f(p)
        if g in groupe and groupe[g] != n: erreurs.append(f'court-circuit entre {groupe[g]} et {n} ({nom})')
        groupe.setdefault(g, n)
    nets = {}
    for g, n in groupe.items(): nets.setdefault(n, set()).add(g)
    for n, gs in nets.items():
        if len(gs) > 1: erreurs.append(f'net {n} coupé en {len(gs)} morceaux')
    # une pastille ne porte qu'un net
    porte = {}
    for net, a, b in pistes:
        for q in (a, b):
            if porte.setdefault(q, net) != net: erreurs.append(f'pastille {q} sur deux nets')
    return erreurs


def corps(nom):
    """Trous couverts par le corps du composant (vue de dessus)."""
    e, r, x, y, nets, val, desc = P[nom]
    pts = [(x + dx, y + dy) for dx, dy in emp(e, r)]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
    if e in ('TO92', 'TRIM', 'SIP3'):
        y2 += 1                           # le boîtier déborde d'une rangée
    if e == 'TO220':                      # 10 mm de large (1 trou de plus de chaque côté), 4,5 mm d'épaisseur + languette
        x1 -= 1; x2 += 1; y2 += 2
    if e == 'B2':
        x1 -= 1; x2 += 1
    if e == 'TO39':                       # boîtier rond de 9 mm centré entre C et E
        cx, cy = (pts[0][0] + pts[2][0]) // 2, (pts[0][1] + pts[2][1]) // 2
        return {(cx + i, cy + j) for i in range(-2, 3) for j in range(-2, 3) if i * i + j * j <= 4}   # Ø 9,4 mm + marge
    return {(i, j) for i in range(x1, x2 + 1) for j in range(y1, y2 + 1)}

def collisions():
    out = []
    noms = list(P)
    bod = {n: corps(n) for n in noms}
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            if bod[a] & bod[b]: out.append((a, b))
    return out

COUL = {'vb': '#d00', 'vsw': '#e67e00', 'vmot': '#b0008a', 'bm': '#555', '0': '#000'}

def dessiner(chemin, pins, pistes, straps):
    s = 30; m = 40
    W, Hh = L * s + 2 * m + 520, H * s + 2 * m + 60
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Hh}" font-family="sans-serif">',
         f'<rect width="{W}" height="{Hh}" fill="#fff"/>',
         f'<rect x="{m - s/2}" y="{m - s/2}" width="{L*s}" height="{H*s}" rx="8" fill="#e9d8a6" stroke="#8a6d1f"/>']
    X = lambda i: m + i * s
    Y = lambda j: m + j * s
    for (x0, y0) in ((0, 0), (L - 1, 0), (0, H - 1), (L - 1, H - 1)):
        pass
    for i in range(L):
        for j in range(H):
            o.append(f'<circle cx="{X(i)}" cy="{Y(j)}" r="6" fill="#c9a24a" stroke="#8a6d1f" stroke-width="1"/>')
    # pistes (dessous) : vues par transparence
    for net, a, b in pistes:
        coul = COUL.get(net, '#2a7ab0'); ep = 9 if net in PUISSANCE else 6
        o.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="{coul}" stroke-width="{ep}" stroke-linecap="round" opacity="0.85"/>')
    # composants (dessus)
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        pts = [(x + dx, y + dy) for dx, dy in emp(e, r)]
        xs = [X(p[0]) for p in pts]; ys = [Y(p[1]) for p in pts]
        if e in ('R', 'RS', 'D'):
            (ax, ay), (bx, by) = (xs[0], ys[0]), (xs[1], ys[1])
            o.append(f'<line x1="{ax}" y1="{ay}" x2="{bx}" y2="{by}" stroke="#444" stroke-width="2"/>')
            mx, my = (ax + bx) / 2, (ay + by) / 2
            lg = (abs(bx - ax) + abs(by - ay)) * 0.55
            w, hh = (lg, 14) if ay == by else (14, lg)
            fill = '#f5f0dc' if e == 'R' else ('#cfd8dc' if e == 'RS' else '#333')
            o.append(f'<rect x="{mx - w/2}" y="{my - hh/2}" width="{w}" height="{hh}" rx="5" fill="{fill}" stroke="#444"/>')
            if e == 'D':   # bague de cathode
                cx, cy = (bx - (bx - ax) * 0.22, by - (by - ay) * 0.22)
                o.append(f'<rect x="{cx - (3 if ay == by else 7)}" y="{cy - (7 if ay == by else 3)}" width="{6 if ay == by else 14}" height="{14 if ay == by else 6}" fill="#ddd"/>')
        elif e in ('C', 'E'):
            mx, my = (xs[0] + xs[-1]) / 2, (ys[0] + ys[-1]) / 2
            if e == 'E':
                o.append(f'<circle cx="{mx}" cy="{my}" r="{s*0.75}" fill="#2a4d8f" stroke="#123" opacity="0.9"/>')
                o.append(f'<text x="{xs[0]-4}" y="{ys[0]-14}" font-size="16" font-weight="bold" fill="#d00">+</text>')
            else:
                o.append(f'<ellipse cx="{mx}" cy="{my}" rx="{s*0.9}" ry="{s*0.45}" fill="#e3a43b" stroke="#7a5"/>')
        elif e == 'TO39':
            cx, cy = (xs[0] + xs[2]) / 2, (ys[0] + ys[2]) / 2
            o.append(f'<circle cx="{cx}" cy="{cy}" r="{s*1.75}" fill="#9aa3ab" stroke="#555" stroke-width="2" opacity="0.92"/>')
            ex, ey = xs[2] + (xs[2] - cx) * 0.55 + (ys[1] - cy) * -0.55, ys[2] + (ys[2] - cy) * 0.55 + (xs[1] - cx) * -0.55
            o.append(f'<rect x="{ex - 5}" y="{ey - 5}" width="10" height="10" fill="#555" transform="rotate(45 {ex} {ey})"/>')
            for k, (px, py) in enumerate(zip(xs, ys)):
                o.append(f'<text x="{px + 6}" y="{py - 6}" font-size="11" font-weight="bold" fill="#000">{"CBE"[k]}</text>')
        elif e in ('TO92', 'TO220', 'TRIM', 'SIP3'):
            x1, x2 = min(xs) - 12, max(xs) + 12
            h_ = 22 if e == 'TO92' else 26
            fill = {'TO92': '#222', 'TO220': '#333', 'TRIM': '#1f5fbf', 'SIP3': '#555'}[e]
            o.append(f'<rect x="{x1}" y="{ys[0] - 10}" width="{x2 - x1}" height="{h_ + 10}" rx="4" fill="{fill}" opacity="0.88"/>')
            if e == 'TO220':
                o.append(f'<rect x="{x1}" y="{ys[0] + 18}" width="{x2 - x1}" height="8" fill="#bbb"/>')
            for k, (px, py) in enumerate(zip(xs, ys)):
                lettre = {'TO92': 'CBE' if nom.startswith('Q') else 'RAK', 'TO220': 'SDG', 'TRIM': '123', 'SIP3': 'IGO'}[e][k]
                o.append(f'<text x="{px - 4}" y="{py + 22}" font-size="10" fill="#fff">{lettre}</text>')
        elif e == 'DIP8':
            o.append(f'<rect x="{min(xs) - 10}" y="{min(ys) - 14}" width="{max(xs) - min(xs) + 20}" height="{max(ys) - min(ys) + 28}" rx="4" fill="#222" opacity="0.9"/>')
            yb = max(ys) + 14 if ys[0] == max(ys) else min(ys) - 14
            o.append(f'<path d="M {(min(xs)+max(xs))/2 - 8} {yb} a 8 8 0 0 {1 if yb > min(ys) else 0} 16 0" fill="#e9d8a6"/>')
            for k, (px, py) in enumerate(zip(xs, ys)):
                o.append(f'<text x="{px + (-26 if px == min(xs) else 12)}" y="{py + 4}" font-size="11" fill="#000">{k+1}</text>')
        elif e in ('B2', 'HDR6'):
            o.append(f'<rect x="{min(xs) - 14}" y="{min(ys) - 14}" width="{max(xs) - min(xs) + 28}" height="{max(ys) - min(ys) + 28}" rx="3" fill="#2e8b57" opacity="0.85"/>')
            for k, (px, py) in enumerate(zip(xs, ys)):
                n = nets[k]
                etiq = {'vb': '+BAT', 'bm': '-BAT', 'st': 'START', 'vsw': '+12V', 'vmot': '+12V', '0': 'GND',
                        'gp47': 'IO47', 'adc': 'IO1', 'ia': 'IO2', 'msen': 'IO6', 'v33': '3V3'}.get(n, n)
                if e == 'B2':
                    tx = px + (22 if x < L / 2 else -22 - 8 * len(etiq))
                    o.append(f'<text x="{tx}" y="{py + 5}" font-size="13" font-weight="bold" fill="#063">{etiq}</text>')
                else:
                    o.append(f'<text x="{px - 12}" y="{py + 30}" font-size="11" font-weight="bold" fill="#063">{etiq}</text>')
        for px, py in zip(xs, ys):
            o.append(f'<circle cx="{px}" cy="{py}" r="4" fill="#bbb" stroke="#333"/>')
        # nom + valeur
        tx, ty = min(xs), min(ys) - 14
        if e in ('R', 'D', 'RS') and ys[0] != ys[1]:
            tx, ty = xs[0] + 12, (ys[0] + ys[1]) / 2 + 4
        lab = nom if e in ('B2', 'HDR6') else f'{nom} {val}'
        o.append(f'<text x="{tx}" y="{ty}" font-size="12" font-weight="bold" fill="#000" stroke="#fff" stroke-width="3" paint-order="stroke">{lab}</text>')
    # straps (dessus, fil isolé)
    for net, a, b in straps:
        o.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="#d00" stroke-width="4" stroke-dasharray="8 5"/>')
    # légende
    lx = m + L * s + 10; ly = m
    leg = [('Plaque à pastilles 7 x 9 cm (30 x 24 trous), VUE DE DESSUS', '#000', 15),
           ('Pistes = soudées DESSOUS (ponts d étain ou fil nu étamé) :', '#000', 13),
           ('rouge : +BAT (vb)   orange : +12 V élec (vsw)', '#d00', 13),
           ('violet : +12 V moteurs (vmot)   gris : -BAT   noir : GND', '#b0008a', 13),
           ('-> ces pistes de puissance : fil 1 mm² soudé tout du long', '#000', 13),
           ('bleu : signaux (fil fin ou pont d étain)', '#2a7ab0', 13),
           ('Tirets rouges : STRAP = fil isolé soudé côté composants', '#d00', 13),
           ('Chimiques : + marqué en rouge. Diode : bague = cathode.', '#000', 13),
           ('LM358 sur support, encoche (broche 1) vers le ' + ('haut' if P['U1'][1] == 'hr' else 'bas') + ' du plan.', '#000', 13),
           ('IRF9530 debout, face métal (S D G) comme dessinée.', '#000', 13),
           ('2N1711 (rond, métal) : ergot côté E. Boîtier = collecteur, ne doit rien toucher.', '#000', 13),
           ('U3 : régulateur 12 V -> 3,3 V (Vin I, GND G, Vout O) -> 3V3 de l ESP32.', '#000', 13),
           ('4 trous de fixation M3 dans les coins (entretoises 10 mm).', '#000', 13)]
    for k, (t, col, fs) in enumerate(leg):
        o.append(f'<text x="{lx}" y="{ly + k * 26}" font-size="{fs}" fill="{col}">{t}</text>')
    for (i, j) in ((0, 0), (L - 1, 0), (0, H - 1), (L - 1, H - 1)):
        o.append(f'<circle cx="{X(i)}" cy="{Y(j)}" r="11" fill="none" stroke="#000" stroke-width="2"/>')
    o.append('</svg>')
    open(chemin, 'w', encoding='utf-8').write('\n'.join(o))


# ---------------------------------------------------------------- optimisation du placement
FIXES = {'J1', 'J2', 'J3', 'J4', 'J5', 'M1', 'M4', 'Rs'}
ORIENT = {'R': ('h', 'v', 'hr', 'vr'), 'RS': ('v', 'vr', 'h', 'hr'), 'D': ('h', 'v', 'hr', 'vr'),
          'C': ('h', 'v'), 'E': ('h', 'v', 'hr', 'vr'), 'TO92': ('h', 'hr', 'v', 'vr'), 'TO39': ('h', 'hr', 'v', 'vr'),
          'TRIM': ('h', 'hr', 'v', 'vr'), 'DIP8': ('h', 'hr'), 'SIP3': ('h', 'hr', 'v', 'vr')}
COINS = {(0, 0), (L - 1, 0), (0, H - 1), (L - 1, H - 1)}

def trous_rails():
    out = {}
    for net, pts in RAILS:
        for a, b_ in zip(pts, pts[1:]):
            dx = (b_[0] > a[0]) - (b_[0] < a[0]); dy = (b_[1] > a[1]) - (b_[1] < a[1])
            q = a; out[q] = net
            while q != b_:
                q = (q[0] + dx, q[1] + dy); out[q] = net
    return out

def valide():
    rails = trous_rails()
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        for (dx, dy), n in zip(emp(e, r), nets):
            q = (x + dx, y + dy)
            if q in rails and rails[q] != n: return False
    vus = set()
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        for dx, dy in emp(e, r):
            q = (x + dx, y + dy)
            if not (0 <= q[0] < L and 0 <= q[1] < H) or q in COINS or q in vus: return False
            vus.add(q)
    return not collisions()

def cout():
    pins, pistes, straps, echecs = router()
    return 4 * morceaux(pistes) + 0.3 * len(pistes) + 8 * len(straps) + 400 * len(echecs)

def optimiser(iterations=6000, graine=1):
    import random, math
    rnd = random.Random(graine)
    meilleur = dict(P); cm = cour = cout()
    T = 30.0
    for it in range(iterations):
        nom = rnd.choice([n for n in P if n not in FIXES])
        e, r, x, y, nets, val, desc = P[nom]
        ancien = P[nom]
        if rnd.random() < 0.3:
            r = rnd.choice(ORIENT[e])
        else:
            x += rnd.randint(-3, 3); y += rnd.randint(-3, 3)
        P[nom] = (e, r, x, y, nets, val, desc)
        if not valide():
            P[nom] = ancien; continue
        c2 = cout()
        if c2 <= cour or rnd.random() < math.exp((cour - c2) / T):
            cour = c2
            if c2 < cm:
                cm = c2; meilleur = dict(P)
        else:
            P[nom] = ancien
        T = max(0.5, T * 0.9993)
    P.clear(); P.update(meilleur)
    return cm

PLACEMENT = os.path.join(ICI, 'plaque_v4_placement.json')

def charger():
    if os.path.exists(PLACEMENT):
        for nom, (r, x, y) in json.load(open(PLACEMENT)).items():
            e, _, _, _, nets, val, desc = P[nom]
            P[nom] = (e, r, x, y, nets, val, desc)

def sauver():
    json.dump({n: (v[1], v[2], v[3]) for n, v in P.items()}, open(PLACEMENT, 'w'), indent=0)


# ---------------------------------------------------------------- documents pour le montage
NOM_NET = {'v33': '+3,3 V (3V3 de l ESP32)', 'vb': '+BAT', 'bm': '-BAT (avant le shunt)', '0': 'GND (masse du robot)', 'vsw': '+12 V électronique',
           'vmot': '+12 V moteurs', 'g1': 'grille de M1', 'c2': 'collecteur de Q2', 'b2': 'base de Q2', 'h': 'maintien (h)',
           'st': 'START', 'hg': 'entre R16 et D6', 'gp47': 'GPIO47', 'ninv': 'entrée - de U1A', 'va': 'sortie U1A (courant)',
           'ia': 'GPIO2 (courant)', 'ref': 'référence 2,495 V', 's': 'entrée + de U1B (seuil)', 'rtm': 'entre Rt1 et RV1',
           'vo': 'sortie U1B (moteurs autorisés)', 'b10': 'base de Q10', 'c10': 'collecteur de Q10', 'gm': 'grille de M4',
           'adc': 'GPIO1 (tension)', 'msen': 'GPIO6 (moteurs alimentés)'}
BROCHE = {'TO220': 'SDG', 'TO39': 'CBE', 'DIP8': '12345678', 'TRIM': '123', 'B2': '12', 'HDR6': '123456', 'SIP3': ['Vin', 'GND', 'Vout']}

def nom_broche(nom, i):
    e = P[nom][0]
    if e == 'TO92':
        return f'{nom}.' + (['C', 'B', 'E'] if nom.startswith('Q') else ['REF', 'A', 'K'])[i]
    if e in BROCHE:
        return f'{nom}.{BROCHE[e][i]}'
    if e in ('E',):
        return f'{nom}.' + '+-'[i]
    if e == 'D':
        return f'{nom}.' + ['A', 'K'][i]
    return nom

def tableau_nets():
    par_net = {}
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        for i, n in enumerate(nets):
            if n != 'nc': par_net.setdefault(n, []).append(nom_broche(nom, i))
    lignes = ['| Net | À relier ensemble |', '|---|---|']
    ordre = ['vb', 'bm', '0', 'vsw', 'vmot'] + sorted(n for n in par_net if n not in ('vb', 'bm', '0', 'vsw', 'vmot'))
    for n in ordre:
        lignes.append(f'| {NOM_NET.get(n, n)} | {", ".join(par_net[n])} |')
    return '\n'.join(lignes)

def nomenclature():
    groupes = {}
    for nom, (e, r, x, y, nets, val, desc) in P.items():
        if e == 'R': cle = ('Résistance 1/4 W 1 %', val)
        elif e == 'C': cle = ('Condensateur céramique', val)
        elif e == 'E': cle = ('Condensateur chimique 25 V', val)
        else: cle = ({'RS': 'Résistance de puissance', 'D': 'Diode Schottky', 'TO92': 'Boîtier TO-92', 'TO39': 'Transistor NPN boîtier métal TO-39', 'TO220': 'MOSFET canal P TO-220',
                      'TRIM': 'Résistance ajustable multitour', 'DIP8': 'Double ampli-op DIP-8 (+ support 8 broches)',
                      'B2': 'Bornier à vis 2 points, pas 5,08 mm', 'HDR6': 'Barrette mâle 6 broches, pas 2,54 mm',
                      'SIP3': 'Régulateur à découpage 12 V -> 3,3 V, 1 A, 3 broches'}[e], val)
        groupes.setdefault(cle, []).append(nom)
    lignes = ['| Qté | Composant | Valeur | Repères |', '|---|---|---|---|']
    for (typ, val), noms in sorted(groupes.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        lignes.append(f'| {len(noms)} | {typ} | {val} | {", ".join(sorted(noms))} |')
    return '\n'.join(lignes)


if __name__ == '__main__':
    sortie = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, '..')
    charger()
    assert valide(), 'placement invalide (composants qui se chevauchent)'
    pins, pistes, straps, echecs = router()
    err = verifier(pins, pistes, straps)
    print(f'plaque {L} x {H} trous : {morceaux(pistes)} bouts de fil nu, {len(pistes)} pastilles reliées, {len(straps)} straps, '
          f'non routés : {echecs or "aucun"}, erreurs : {err or "aucune"}')
    dessiner(os.path.join(sortie, 'BMS_simple_plan_de_soudure.svg'), pins, pistes, straps)
    open(os.path.join(sortie, 'BMS_simple_cablage.md'), 'w', encoding='utf-8').write(
        '# BMS simple : nomenclature et vérification du câblage\n\n'
        'Généré par `verification/plaque_v4.py` à partir du plan de soudure.\n\n## Nomenclature (carte)\n\n'
        + nomenclature() + '\n\n## Nets : ce qui doit être relié (à vérifier au multimètre, mode continuité)\n\n'
        'Notation : `M1.S` = broche Source de M1, `U1.5` = broche 5 du LM358, `Q2.B` = base de Q2, '
        '`C2.+` = borne + du chimique, `D6.K` = cathode (bague).\n\n' + tableau_nets() + '\n')
    sys.exit(1 if err or echecs else 0)
