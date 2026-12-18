"""Plan de câblage du BMS v4 sur la CARTE VERTE à bandes SANS trous (montage en surface).

Carte (mesurée sur photo, à vérifier) :
  - 6 colonnes de petites bandes A, B, C, D, E, F ; 19 bandes par colonne (rangées 1 à 19, de haut en bas),
    pas de 2,54 mm ; chaque bande a 4 points de soudure (1 à 4, de gauche à droite) ;
  - rails verticaux : L1, L2 (bord gauche), V1 V2 (entre A et B), V3 V4 (entre C et D), V5 V6 (entre E et F),
    P1, P2 (bord droit) ; rails horizontaux H1, H2, H3 en haut ; 5 grosses pastilles O1 à O5 tout en haut.
  - B et C se touchent presque (comme les deux moitiés d'une breadboard), D et E aussi.
Tous les composants sont soudés à plat sur le dessus, pattes pliées : aucune inversion gauche / droite.

Le script vérifie que chaque broche tombe sur le bon net (mêmes nets que plaque_v4.py / circuit_v4.py),
qu'aucun point de soudure n'est utilisé deux fois, et dessine le plan (SVG).
"""
import os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)

COLS = 'ABCDEF'
NR = 19
# ---------------------------------------------------------------- géométrie (mm, vue de dessus)
X = {'L1': (0.0, 3.6), 'L2': (4.2, 7.8), 'A': (8.4, 18.0), 'V1': (18.5, 19.7), 'V2': (20.3, 21.5),
     'B': (22.0, 31.6), 'C': (32.0, 41.6), 'V3': (42.1, 43.3), 'V4': (43.9, 45.1), 'D': (45.6, 55.2),
     'E': (55.6, 65.2), 'V5': (65.7, 66.9), 'V6': (67.5, 68.7), 'F': (69.2, 78.8), 'P1': (79.4, 83.0), 'P2': (83.6, 87.2)}
Y0 = 26.0                         # milieu de la rangée 1
ROW = lambda r: Y0 + 2.54 * (r - 1)
H_RAILS = {'H1': 15.2, 'H2': 18.0, 'H3': 20.8}          # milieu de chaque rail horizontal (de A à F)
OVALES = {'O1': 12.5, 'O2': 27.0, 'O3': 41.5, 'O4': 56.0, 'O5': 70.5}   # centres x, y = 7.5


def point(ilot, slot=None, rang=None):
    """Coordonnées d'un point de soudure : bande 'C12' + slot 1..4, ou rail + rangée."""
    if ilot[0] in COLS and ilot[1:].isdigit():
        c, r = ilot[0], int(ilot[1:])
        x0, x1 = X[c]
        return x0 + (x1 - x0) * (0.125 + 0.25 * (slot - 1)), ROW(r)
    if ilot in X:
        return sum(X[ilot]) / 2, ROW(rang)
    if ilot in H_RAILS:
        return X['A'][0] + 2 + (X['F'][1] - X['A'][0] - 4) * rang, H_RAILS[ilot]
    if ilot in OVALES:
        return OVALES[ilot], 7.5


# ---------------------------------------------------------------- nets des rails
RAILS = {'L1': '0', 'L2': 'bm', 'V2': '0', 'V3': 'vsw', 'V4': '0', 'V5': '0', 'V6': 'vb', 'P1': 'vmot',
         'H1': 'vb', 'H2': 'vsw', 'H3': '0', 'O1': 'vb', 'O5': 'vmot'}
NON_UTILISES = ['V1', 'P2', 'O2', 'O3', 'O4']
# ponts de soudure entre une bande et ce qui la touche presque (rail voisin ou bande voisine)
VOISINS = {('A', 'g'): 'L2', ('A', 'd'): 'V1', ('B', 'g'): 'V2', ('B', 'd'): 'C', ('C', 'd'): 'V3',
           ('D', 'g'): 'V4', ('D', 'd'): 'E', ('E', 'd'): 'V5', ('F', 'g'): 'V6', ('F', 'd'): 'P1'}
PONTS = [  # (bande, côté) -> pont vers le voisin
    ('B9', 'g'), ('B10', 'g'), ('C7', 'd'),                      # LM358 : broches 3, 4 à la masse, broche 8 au +12 V élec
    ('B12', 'd'), ('B13', 'g'), ('B15', 'd'), ('B16', 'g'), ('B19', 'g'), ('B19', 'd'),
    ('C14', 'd'), ('C17', 'd'),
    ('D5', 'd'), ('D6', 'g'), ('D16', 'd'), ('D18', 'g'),
    ('E6', 'd'), ('E13', 'd'), ('E15', 'd'),
    ('F2', 'g'), ('F5', 'g'), ('F15', 'g'), ('F16', 'd'), ('F18', 'g'),
]
# fils : (de, slot ou rang, vers, slot ou rang, type) ; type 'fil' = fil isolé fin, 'gros' = fil 1 mm²
FILS = [
    ('B7', 1, 'A7', 4, 'fil'), ('B8', 1, 'A8', 4, 'fil'), ('A11', 4, 'B12', 1, 'fil'),
    ('C10', 3, 'C12', 3, 'fil'), ('C9', 3, 'C15', 1, 'fil'), ('B15', 3, 'B17', 3, 'fil'),
    ('C8', 3, 'D12', 2, 'fil'), ('E4', 4, 'F4', 1, 'fil'), ('E17', 4, 'F17', 1, 'fil'),
    ('F12', 1, 'E12', 4, 'fil'), ('C17', 4, 'D17', 1, 'fil'), ('F3', 1, 'H2', 0.93, 'fil'),
    ('H1', 0.86, 'V6', 1, 'fil'), ('H2', 0.40, 'V3', 1, 'fil'), ('H3', 0.18, 'V2', 1, 'fil'),
    ('H3', 0.45, 'V4', 1, 'fil'), ('H3', 0.70, 'V5', 1, 'fil'), ('H3', 0.0, 'L1', 0.2, 'fil'),
    ('O1', 0, 'H1', 0.05, 'gros'), ('H1', 0.86, 'V6', 1, 'gros'), ('O5', 0, 'P1', -4, 'gros'),
]
# renforts : fil de 1 mm² dénudé, soudé tout le long d'un rail (le courant des moteurs y passe)
RENFORTS = [('H1', 0.05, 0.86), ('V6', 1, 18)]
# composants : nom -> (valeur, montage, [(îlot, slot ou rang, net attendu), ...], consigne)
#   montage : 'U' circuit déjà soudé, 'deb' debout (pattes sur 2 rangées voisines), 'cou' couché (4 rangées),
#             'rail' couché à cheval sur un rail, 'to220' à plat face marquée contre la carte, 'to39' boîtier rond
#             surélevé, 'to92', 'sip', 'trim', 'radial', 'cer'
P = {
    'U1': ('LM358', 'U', [('B7', 1, 'va'), ('B8', 1, 'ninv'), ('B9', 1, '0'), ('B10', 1, '0'),
                          ('C10', 2, 's'), ('C9', 2, 'ref'), ('C8', 2, 'vo'), ('C7', 2, 'vsw')], 'déjà soudé : broche 1 en B7 (point en haut à gauche)'),
    'Rf': ('47k', 'deb', [('A7', 3, 'va'), ('A8', 3, 'ninv')], ''),
    'Rin': ('10k', 'rail', [('L2', 8, 'bm'), ('A8', 1, 'ninv')], 'une patte sur le rail L2, l\'autre sur A8'),
    'Ri': ('27k', 'cou', [('A7', 2, 'va'), ('A11', 2, 's')], ''),
    'Ria': ('1k', 'cou', [('A3', 1, 'ia'), ('A7', 1, 'va')], ''),
    'Rb': ('10k', 'deb', [('B12', 2, 's'), ('B13', 2, '0')], ''),
    'Cs': ('47 µF', 'radial', [('B12', 3, 's'), ('B13', 3, '0')], '+ en B12, − en B13'),
    'RV1': ('5k multitour', 'trim', [('C11', 2, 'nc'), ('C12', 2, 's'), ('C13', 2, 'rtm')], 'patte 3 (en C11) coupée : rien n\'y est soudé'),
    'Rt1': ('22k', 'cou', [('C13', 3, 'rtm'), ('C17', 3, 'vsw')], ''),
    'Rh': ('1M', 'cou', [('C8', 4, 'vo'), ('C12', 4, 's')], ''),
    'U2': ('TL431', 'to92', [('B15', 2, 'ref'), ('B16', 2, '0'), ('B17', 2, 'ref')], 'REF en B15, A en B16, K en B17'),
    'Rz': ('4,7k', 'deb', [('C14', 2, 'vsw'), ('C15', 2, 'ref')], ''),
    'R1': ('30k', 'deb', [('C17', 2, 'vsw'), ('C18', 2, 'adc')], ''),
    'R2': ('10k', 'deb', [('C18', 3, 'adc'), ('C19', 3, '0')], ''),
    'Cdec': ('100 nF', 'cer', [('V3', 6, 'vsw'), ('V4', 6, '0')], 'à cheval sur les rails V3 et V4, à hauteur de la rangée 6'),
    'R16': ('4,7k', 'deb', [('D3', 2, 'gp47'), ('D4', 2, 'hg')], ''),
    'D6': ('1N5819', 'deb', [('D4', 3, 'hg'), ('D5', 3, 'b2')], 'bague (cathode) en D5'),
    'R14': ('100k', 'deb', [('D5', 2, 'b2'), ('D6', 2, '0')], ''),
    'R10': ('22k', 'cou', [('D5', 4, 'b2'), ('D9', 4, 'st')], ''),
    'Q2': ('2N1711', 'to39', [('E4', 3, 'g1'), ('E5', 3, 'b2'), ('E6', 3, '0')], 'C en E4, B en E5, E en E6 ; boîtier surélevé de 3 mm'),
    'M1': ('IRF9530', 'to220', [('F2', 3, 'vb'), ('F3', 3, 'vsw'), ('F4', 3, 'g1')], 'à plat, face marquée contre la carte, pattes vers la gauche : S en F2, D en F3, G en F4'),
    'R7': ('100k', 'deb', [('F4', 2, 'g1'), ('F5', 2, 'vb')], ''),
    'R43': ('10k', 'cou', [('D12', 3, 'vo'), ('D16', 3, 'b10')], ''),
    'Q10': ('2N1711', 'to39', [('E17', 3, 'gm'), ('E16', 3, 'b10'), ('E15', 3, '0')], 'C en E17, B en E16, E en E15 ; boîtier surélevé de 3 mm'),
    'M4': ('IRF9530', 'to220', [('F15', 3, 'vb'), ('F16', 3, 'vmot'), ('F17', 3, 'gm')], 'à plat, face marquée contre la carte, pattes vers la gauche : S en F15, D en F16, G en F17'),
    'Rgm': ('100k', 'deb', [('F17', 2, 'gm'), ('F18', 2, 'vb')], ''),
    'R47': ('100k', 'cou', [('F12', 2, 'msen'), ('F16', 2, 'vmot')], ''),
    'R48': ('22k', 'deb', [('E12', 2, 'msen'), ('E13', 2, '0')], ''),
    'U3': ('TSR 1-2433', 'sip', [('D17', 2, 'vsw'), ('D18', 2, '0'), ('D19', 2, 'v33')], 'Vin en D17, GND en D18, Vout en D19 (vérifier sur sa fiche)'),
    'C3': ('22 µF', 'radial', [('D19', 4, 'v33'), ('D18', 4, '0')], '+ en D19, − en D18'),
    'Rs': ('0,05 Ω 2 W', 'rail', [('L2', 12, 'bm'), ('L1', 17, '0')], 'couchée le long des rails L1 / L2, une patte sur chaque rail'),
}
# sorties (fils qui partent de la carte)
SORTIES = [('A3', 3, 'ia', 'GPIO2 de l\'ESP32'), ('D3', 3, 'gp47', 'GPIO47 de l\'ESP32'), ('C18', 1, 'adc', 'GPIO1 de l\'ESP32'),
           ('E12', 3, 'msen', 'GPIO6 de l\'ESP32'), ('D19', 3, 'v33', 'broche 3V3 de l\'ESP32'), ('D18', 3, '0', 'GND de l\'ESP32'),
           ('D9', 2, 'st', 'bouton START (son autre patte va sur O1)'),
           ('O1', 0, 'vb', '+ batterie (après carte de protection, fusible, AU) + une patte du bouton START'),
           ('L2', 19, 'bm', '− batterie (P− de la carte de protection), fil de 1 mm² soudé en bas du rail L2'),
           ('L1', 19, '0', 'GND des deux LMD18200 (retour moteurs), fil de 1 mm² soudé en bas du rail L1'),
           ('O5', 0, 'vmot', 'VS des deux LMD18200 (fil de 1 mm²)')]
# un fil de bloc (couché sur 4 rangées) bloque le même slot des rangées intermédiaires
NETS_ATTENDUS = None


def ilot_de(nom, x):
    return nom


def verifier():
    err = []
    parent = {}

    def f(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a

    def u(a, b):
        parent[f(a)] = f(b)

    for b, cote in PONTS:
        c, r = b[0], b[1:]
        v = VOISINS[(c, cote)]
        u(b, v + r if v in COLS else v)
    for a, _, b, _, _ in FILS:
        u(a, b)
    net_de = {}
    for rail, n in RAILS.items():
        net_de.setdefault(f(rail), set()).add(n)
    utilises = {}
    for nom, (val, mont, pins, _) in P.items():
        for ilot, slot, n in pins:
            if n == 'nc':
                continue
            net_de.setdefault(f(ilot), set()).add(n)
            if ilot[0] in COLS:
                k = (ilot, slot)
                if k in utilises: err.append(f'{nom} et {utilises[k]} sur le même point {ilot}.{slot}')
                utilises[k] = nom
    for ilot, slot, n, _ in SORTIES:
        net_de.setdefault(f(ilot), set()).add(n)
        if ilot[0] in COLS:
            k = (ilot, slot)
            if k in utilises: err.append(f'sortie et {utilises[k]} sur le même point {ilot}.{slot}')
            utilises[k] = 'sortie'
    for a, sa, b, sb, _ in FILS:
        for ilot, s in ((a, sa), (b, sb)):
            if ilot[0] in COLS and ilot[1:].isdigit():
                k = (ilot, s)
                if k in utilises and utilises[k] not in ('fil', 'U1'):   # un fil peut partir de la soudure d'une patte du LM358
                    err.append(f'fil et {utilises[k]} sur le même point {ilot}.{s}')
                utilises[k] = 'fil'
    # corps couchés : le slot des rangées intermédiaires est caché
    for nom, (val, mont, pins, _) in P.items():
        if mont == 'cou':
            (i1, s1, _), (i2, s2, _) = pins
            c, r1, r2 = i1[0], int(i1[1:]), int(i2[1:])
            if s1 != s2 or i2[0] != c or abs(r2 - r1) != 4: err.append(f'{nom} : couché mal défini')
            for r in range(min(r1, r2) + 1, max(r1, r2)):
                if (f'{c}{r}', s1) in utilises: err.append(f'{nom} couché passe sur {c}{r}.{s1} ({utilises[(c + str(r), s1)]})')
        if mont in ('deb', 'radial'):
            (i1, s1, _), (i2, s2, _) = pins
            if i1[0] in COLS and (i1[0] != i2[0] or abs(int(i1[1:]) - int(i2[1:])) != 1 or s1 != s2):
                err.append(f'{nom} : debout mal défini')
    # chaque groupe d'îlots reliés = un seul net
    for g, ns in net_de.items():
        if len(ns) > 1: err.append(f'nets en court-circuit : {sorted(ns)} (groupe de {g})')
    # chaque net = un seul groupe
    groupes = {}
    for g, ns in net_de.items():
        for n in ns: groupes.setdefault(n, set()).add(g)
    for n, gs in groupes.items():
        if len(gs) > 1: err.append(f'net {n} coupé en {len(gs)} morceaux : {sorted(gs)}')
    # comparaison avec la nomenclature de la plaque percée (mêmes composants, mêmes nets)
    import plaque_v4
    ref = {}
    for nom, v in plaque_v4.P.items():
        if nom.startswith('J'): continue
        ref[nom] = sorted(n for n in v[4] if n != 'nc')
    for nom, (val, mont, pins, _) in P.items():
        mien = sorted(n for _, _, n in pins if n != 'nc')
        if ref.get(nom) != mien: err.append(f'{nom} : nets {mien} ≠ nomenclature {ref.get(nom)}')
    manque = set(ref) - set(P)
    if manque: err.append(f'composants manquants : {sorted(manque)}')
    return err


# ---------------------------------------------------------------- dessin
COUL = {'vb': '#d00', 'vsw': '#e67e00', 'vmot': '#b0008a', 'bm': '#666', '0': '#111'}


def dessiner(chemin):
    k = 9.0                       # px par mm
    W, H = 88 * k + 40, 80 * k + 40
    ox, oy = 20, 20
    S = lambda x, y: (ox + x * k, oy + y * k)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W + 470}" height="{H}" viewBox="0 0 {W + 470} {H}" '
         f'font-family="Arial, sans-serif">', f'<rect width="{W + 470}" height="{H}" fill="#fff"/>',
         f'<rect x="{ox - 6}" y="{oy - 6}" width="{88 * k + 12}" height="{75 * k + 12}" rx="8" fill="#0f8f5f"/>']
    net_rail = dict(RAILS)
    # rails verticaux
    for n, (x0, x1) in X.items():
        if n in COLS: continue
        y0, y1 = (10.5, ROW(NR) + 1.2) if n in ('L1', 'L2', 'P1', 'P2') else (ROW(1) - 1.2, ROW(NR) + 1.2)
        a = S(x0, y0)
        col = COUL.get(net_rail.get(n), '#c9ccd1') if n not in NON_UTILISES else '#c9ccd1'
        o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{(x1 - x0) * k}" height="{(y1 - y0) * k}" fill="#d9dde2" stroke="{col}" stroke-width="2.5"/>')
        t = S((x0 + x1) / 2, y0 - 0.6)
        o.append(f'<text x="{t[0]}" y="{t[1] + (30 if n in ("L1", "L2", "P1", "P2") else -2)}" font-size="11" font-weight="bold" text-anchor="middle" fill="#fff">{n}</text>')
    for n, y in H_RAILS.items():
        a = S(X['A'][0], y - 1.0)
        o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{(X["F"][1] - X["A"][0]) * k}" height="{2.0 * k}" fill="#d9dde2" stroke="{COUL[RAILS[n]]}" stroke-width="2.5"/>')
        o.append(f'<text x="{a[0] - 4}" y="{a[1] + 13}" font-size="11" font-weight="bold" text-anchor="end" fill="#fff">{n}</text>')
    for n, x in OVALES.items():
        c = S(x, 7.5)
        o.append(f'<ellipse cx="{c[0]}" cy="{c[1]}" rx="{6.5 * k}" ry="{3.2 * k}" fill="#d9dde2" stroke="{COUL.get(RAILS.get(n), "#9aa0a6")}" stroke-width="2.5"/>')
        o.append(f'<text x="{c[0]}" y="{c[1] + 5}" font-size="13" font-weight="bold" text-anchor="middle">{n}</text>')
    # bandes
    for c in COLS:
        x0, x1 = X[c]
        for r in range(1, NR + 1):
            a = S(x0, ROW(r) - 0.75)
            o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{(x1 - x0) * k}" height="{1.5 * k}" fill="#d9dde2" stroke="#9aa0a6"/>')
        t = S((x0 + x1) / 2, ROW(NR) + 3.2)
        o.append(f'<text x="{t[0]}" y="{t[1]}" font-size="14" font-weight="bold" text-anchor="middle" fill="#fff">{c}</text>')
    for r in range(1, NR + 1):
        t = S(X['A'][0] - 0.3, ROW(r))
        o.append(f'<text x="{t[0] - 60}" y="{t[1] + 4}" font-size="10" fill="#fff">{r}</text>')
    # ponts
    for b, cote in PONTS:
        c, r = b[0], int(b[1:])
        x = X[c][0] if cote == 'g' else X[c][1]
        a = S(x - 0.9, ROW(r) - 0.75)
        o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{1.8 * k}" height="{1.5 * k}" fill="#ffd400" stroke="#8a6d00"/>')
    # composants
    for nom, (val, mont, pins, _) in P.items():
        pts = []
        for ilot, s, n in pins:
            if ilot[0] in COLS and ilot[1:].isdigit(): pts.append(point(ilot, s))
            else: pts.append(point(ilot, rang=s))
        if mont == 'U':
            a, b = S(X['B'][0] + 1.0, ROW(7) - 1.6), S(X['C'][0] + 1.0, ROW(10) + 1.6)
            o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{b[0] - a[0]}" height="{b[1] - a[1]}" rx="3" fill="#222" opacity="0.9"/>')
            o.append(f'<circle cx="{a[0] + 8}" cy="{a[1] + 8}" r="3" fill="#ddd"/>')
            for k_, (x, y) in enumerate(pts):
                p = S(x, y)
                o.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="4" fill="#bbb" stroke="#000"/>')
                o.append(f'<text x="{p[0] + (-14 if k_ < 4 else 8)}" y="{p[1] + 4}" font-size="10" font-weight="bold" fill="{"#fff" if k_ < 4 else "#000"}">{k_ + 1}</text>')
            o.append(f'<text x="{(a[0] + b[0]) / 2}" y="{(a[1] + b[1]) / 2 + 4}" font-size="12" fill="#fff" text-anchor="middle">U1</text>')
            continue
        if mont == 'to39':
            cx = sum(p[0] for p in pts) / 3; cy = sum(p[1] for p in pts) / 3
            c = S(cx, cy)
            o.append(f'<circle cx="{c[0]}" cy="{c[1]}" r="{4.6 * k}" fill="#9aa3ab" stroke="#444" stroke-width="2" opacity="0.75"/>')
        if mont == 'to220':
            a = S(X['P1'][0] - 1.0, pts[0][1] - 4.0)
            o.append(f'<rect x="{a[0]}" y="{a[1]}" width="{10.0 * k}" height="{(pts[2][1] - pts[0][1] + 8.0) * k}" rx="3" fill="#333" opacity="0.85"/>')
            o.append(f'<text x="{a[0] + 5 * k}" y="{a[1] + (pts[2][1] - pts[0][1] + 8.0) * k / 2 + 4}" font-size="12" fill="#fff" text-anchor="middle">{nom}</text>')
            for (x, y), lettre in zip(pts, 'SDG'):
                p, q = S(x, y), S(X['P1'][0] - 1.0, y)
                o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="#aaa" stroke-width="4"/>')
                o.append(f'<text x="{p[0] + 6}" y="{p[1] - 4}" font-size="10" font-weight="bold">{lettre}</text>')
        if mont in ('deb', 'cou', 'rail', 'radial', 'cer') and len(pts) == 2:
            p, q = S(*pts[0]), S(*pts[1])
            if mont == 'cou' or mont == 'rail':
                coul = '#f5f0dc' if nom != 'Rs' else '#cfd8dc'
                o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="#888" stroke-width="2"/>')
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                L_ = ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5
                ang = __import__('math').degrees(__import__('math').atan2(q[1] - p[1], q[0] - p[0]))
                o.append(f'<rect x="{mx - L_ * 0.3}" y="{my - 6}" width="{L_ * 0.6}" height="12" rx="5" fill="{coul}" stroke="#555" transform="rotate({ang} {mx} {my})"/>')
            elif mont == 'radial':
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                o.append(f'<circle cx="{mx}" cy="{my}" r="{2.4 * k}" fill="#2a4d8f" opacity="0.85"/>')
                o.append(f'<text x="{p[0] + 7}" y="{p[1] + 4}" font-size="13" font-weight="bold" fill="#ff4d4d">+</text>')
            elif mont == 'cer':
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                o.append(f'<ellipse cx="{mx}" cy="{my - 14}" rx="12" ry="7" fill="#e3a43b" stroke="#7a5"/>')
                o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{mx - 4}" y2="{my - 10}" stroke="#888" stroke-width="2"/><line x1="{q[0]}" y1="{q[1]}" x2="{mx + 4}" y2="{my - 10}" stroke="#888" stroke-width="2"/>')
            else:   # debout
                o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="#888" stroke-width="2"/>')
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                fillc = '#333' if nom.startswith('D') else '#f5f0dc'
                o.append(f'<circle cx="{mx}" cy="{my}" r="7" fill="{fillc}" stroke="#555"/>')
        if mont in ('to92', 'sip', 'trim'):
            xs = [S(*p) for p in pts]
            fillc = {'to92': '#222', 'sip': '#555', 'trim': '#1f5fbf'}[mont]
            o.append(f'<rect x="{xs[0][0] - 9}" y="{xs[0][1] - 9}" width="18" height="{xs[2][1] - xs[0][1] + 18}" rx="4" fill="{fillc}" opacity="0.8"/>')
            if mont == 'trim':
                o.append(f'<text x="{xs[0][0] - 4}" y="{xs[0][1] + 4}" font-size="11" font-weight="bold" fill="#ff4d4d">✕</text>')
        for (x, y), (ilot, s, n) in zip(pts, pins):
            if n == 'nc': continue
            p = S(x, y)
            o.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="3.2" fill="{COUL.get(n, "#2a7ab0")}" stroke="#fff"/>')
        # étiquette
        lx = sum(p[0] for p in pts) / len(pts); ly = sum(p[1] for p in pts) / len(pts)
        e = S(lx, ly)
        dx = 14 if mont not in ('to220',) else -9999
        if dx > -9999:
            o.append(f'<text x="{e[0] + dx}" y="{e[1] - 6}" font-size="11" font-weight="bold" fill="#000" stroke="#fff" stroke-width="3" paint-order="stroke">{nom} {val}</text>')
    # fils
    for a, sa, b, sb, typ in FILS:
        pa = point(a, sa) if a[0] in COLS and a[1:].isdigit() else point(a, rang=sa)
        pb = point(b, sb) if b[0] in COLS and b[1:].isdigit() else point(b, rang=sb)
        p, q = S(*pa), S(*pb)
        coul = '#2a7ab0' if typ == 'fil' else '#000'
        o.append(f'<path d="M {p[0]} {p[1]} Q {(p[0] + q[0]) / 2 + 8} {(p[1] + q[1]) / 2 - 10} {q[0]} {q[1]}" fill="none" '
                 f'stroke="{coul}" stroke-width="{2.5 if typ == "fil" else 5}" stroke-dasharray="{"6 3" if typ == "fil" else "0"}" opacity="0.9"/>')
    for rail, a_, b_ in RENFORTS:
        p, q = S(*point(rail, rang=a_)), S(*point(rail, rang=b_))
        o.append(f'<line x1="{p[0]}" y1="{p[1]}" x2="{q[0]}" y2="{q[1]}" stroke="#000" stroke-width="5" opacity="0.8"/>')
    for ilot, s, n, txt in SORTIES:
        p = S(*(point(ilot, s) if ilot[0] in COLS and ilot[1:].isdigit() else point(ilot, rang=s)))
        o.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="5" fill="none" stroke="#ff00ff" stroke-width="2.5"/>')
    # légende
    lx = W + 10
    leg = [('CARTE VERTE (bandes sans trous) — vue de dessus', '#000', 15, True),
           ('Tout se soude sur le dessus, pattes pliées à plat.', '#000', 12, False),
           ('Colonnes A à F, rangées 1 à 19, points 1 à 4 de gauche à droite.', '#000', 12, False),
           ('Rails : rouge +BAT, orange +12 V élec, violet +12 V moteurs,', '#000', 12, False),
           ('gris −BAT, noir GND. V1 et P2 non utilisés.', '#000', 12, False),
           ('Carré jaune = pont de soudure bande ↔ rail (ou bande voisine).', '#8a6d00', 12, False),
           ('Pointillés bleus = fil isolé fin sur le dessus.', '#2a7ab0', 12, False),
           ('Trait noir épais = fil de 1 mm² (puissance), posé et soudé', '#000', 12, False),
           ('tout le long des rails H1 et V6 (renfort pour le courant moteurs).', '#000', 12, False),
           ('Cercle rose = fil qui part vers l\'ESP32 / l\'extérieur.', '#c000c0', 12, False),
           ('Debout = résistance verticale, pattes sur 2 rangées voisines.', '#000', 12, False),
           ('Couché = résistance à plat sur 4 rangées (10 mm).', '#000', 12, False),
           ('2N1711 : boîtier rond SURÉLEVÉ (collecteur), ne touche rien.', '#000', 12, False),
           ('IRF9530 : à plat sur les rails P1/P2, face marquée contre la carte,', '#000', 12, False),
           ('languette métal vers le haut (drain).', '#000', 12, False),
           ('RV1 : patte 3 (✕) coupée.', '#000', 12, False),
           ('Ne JAMAIS faire de pont qui n\'est pas dessiné.', '#d00', 12, True)]
    for i, (t, col, fs, g) in enumerate(leg):
        o.append(f'<text x="{lx}" y="{oy + 18 + i * 22}" font-size="{fs}" fill="{col}"{" font-weight=\"bold\"" if g else ""}>{t}</text>')
    o.append('</svg>')
    open(chemin, 'w', encoding='utf-8').write('\n'.join(o))


def tableau():
    """Liste de montage pas à pas (Markdown)."""
    MONT = {'U': 'déjà soudé', 'deb': 'debout', 'cou': 'couchée (4 rangées)', 'rail': 'couchée, à cheval sur un rail',
            'to220': 'à plat sur les rails P1/P2', 'to39': 'boîtier rond surélevé', 'to92': 'debout (3 pattes)',
            'sip': 'debout (3 pattes)', 'trim': 'ajustable (3 pattes)', 'radial': 'chimique debout', 'cer': 'céramique'}
    L = ['| Composant | Valeur | Montage | Pattes (bande.point) | Consigne |', '|---|---|---|---|---|']
    for nom, (val, mont, pins, cons) in P.items():
        pp = ', '.join(f'{i}.{s}' if i[0] in COLS and i[1:].isdigit() else f'rail {i} (rangée {s})' for i, s, n in pins if n != 'nc')
        L.append(f'| {nom} | {val} | {MONT[mont]} | {pp} | {cons} |')
    L += ['', '| Pont de soudure | Relie |', '|---|---|']
    for b, cote in PONTS:
        v = VOISINS[(b[0], cote)]
        L.append(f'| {b} côté {"gauche" if cote == "g" else "droit"} | {b} ↔ {v + b[1:] if v in COLS else "rail " + v} |')
    L += ['', '| Fil | De | Vers |', '|---|---|---|']
    for a, sa, b, sb, typ in FILS:
        fa = f'{a}.{sa}' if a[0] in COLS and a[1:].isdigit() else a
        fb = f'{b}.{sb}' if b[0] in COLS and b[1:].isdigit() else b
        L.append(f'| {"fil 1 mm²" if typ == "gros" else "fil isolé fin"} | {fa} | {fb} |')
    L += ['', '| Renfort (fil 1 mm² soudé le long du rail) | De | À |', '|---|---|---|']
    for rail, a_, b_ in RENFORTS:
        L.append(f'| rail {rail} | {"gauche" if rail == "H1" else "rangée " + str(a_)} | {"jusqu\'au fil vers V6" if rail == "H1" else "rangée " + str(b_)} |')
    L += ['', '| Fil vers l\'extérieur | Part de | Va vers |', '|---|---|---|']
    for ilot, s, n, txt in SORTIES:
        L.append(f'| {n} | {ilot + "." + str(s) if ilot[0] in COLS and ilot[1:].isdigit() else ilot} | {txt} |')
    return '\n'.join(L)


ORDRE = """## Ordre de soudage (cocher au fur et à mesure)

Avant tout : étamer légèrement chaque point avant d'y poser une patte ; pattes coupées à 2-3 mm et pliées à plat ;
après CHAQUE étape, contrôler au multimètre (continuité) qu'aucune bande ne touche un rail ou une bande voisine
par erreur.

1. [ ] **Contrôle du LM358 déjà soudé** : aucune paire de broches voisines ne bipe, sauf 3-4 (masse). Rien ne bipe entre la rangée 11 et les broches.
2. [ ] **Ponts de soudure** (carrés jaunes, tableau « Pont de soudure ») : un petit pont d'étain entre le bout de la bande et le rail. Après chaque pont, vérifier qu'il touche le BON rail (V1/V2, V3/V4 et V5/V6 sont collés deux à deux).
3. [ ] **Fils entre rails** en haut (H1-V6, H2-V3, H3-V2, H3-V4, H3-V5, H3-L1) et **renforts 1 mm²** le long de H1 et V6.
4. [ ] **Petits fils isolés** (pointillés bleus), dont les deux qui partent des broches 1 et 2 du LM358.
5. [ ] **Résistances couchées** (Ri, Ria, Rt1, Rh, R10, R43, R47), puis **Rin** et **Rs** à cheval sur les rails L1 / L2.
6. [ ] **Résistances debout** et **D6** (bague en D5).
7. [ ] **Cdec** (à cheval sur V3 / V4), **Cs** et **C3** (le + là où le plan l'indique).
8. [ ] **TL431**, **RV1** (patte 3 coupée), **U3** (ordre Vin-GND-Vout vérifié sur sa fiche).
9. [ ] **2N1711** (test diode avant : B→E et B→C ≈ 0,6 V), boîtier surélevé de 3 mm.
10. [ ] **IRF9530** à plat sur P1/P2, face marquée contre la carte, pattes vers la gauche.
11. [ ] **Fils de puissance** : + batterie sur O1, − batterie et GND moteurs en bas de L2 / L1, VS moteurs sur O5 (1 mm²).
12. [ ] **Fils vers l'ESP32** et vers le bouton START.
13. [ ] **Contrôle final** avec le tableau des nets de `BMS_simple_cablage.md` (mêmes nets que la plaque percée) : pas de bip entre +BAT et GND, ≈ 0,05 Ω entre −BAT et GND.
14. [ ] **Premier essai** à l'alimentation de labo (12 V, limite 100 mA), comme dans l'onglet « Manips utilisateur » de l'Excel.
"""


if __name__ == '__main__':
    e = verifier()
    print('erreurs :', e or 'aucune')
    dessiner(os.path.join(ICI, '..', 'BMS_carte_verte_plan.svg'))
    open(os.path.join(ICI, '..', 'BMS_carte_verte_montage.md'), 'w', encoding='utf-8').write(
        '# BMS simple sur la carte verte (bandes sans trous)\n\nGénéré par `verification/carte_verte.py` (liaisons vérifiées '
        'automatiquement). Plan : `BMS_carte_verte_plan.svg`.\n\n' + ORDRE + '\n\n' + tableau() + '\n')
    sys.exit(1 if e else 0)
