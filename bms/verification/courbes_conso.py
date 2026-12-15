"""Dessine la consommation au cours du temps (SVG autonome, sans bibliothèque) à partir de longue_duree.py.

Cinq bandeaux superposés, même axe du temps en heures :
courant de la batterie, puissance, énergie consommée, charge, tensions.
"""
import math

C = dict(fond='#ffffff', texte='#191919', texte2='#666666', grille='#e6e6e6', axe='#b3b3b3',
         bleu='#257de0', orange='#f47230', vert='#00b894', jaune='#f2a600', zone='#f4f4f4')


def _pas(vmax, n=4):
    brut = vmax / n
    m = 10 ** math.floor(math.log10(brut))
    for k in (1, 2, 2.5, 5, 10):
        if k * m >= brut:
            return k * m


def _fmt(v):
    s = f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) < 10 else f'{v:.0f}'
    return s.replace('.', ',')


def _reduire(xs, ys, largeur_px):
    """Garde le min et le max de chaque colonne de pixels : les pointes restent visibles, le fichier reste léger."""
    if len(xs) <= 4 * largeur_px:
        return list(zip(xs, ys))
    x0, x1 = xs[0], xs[-1]
    seaux = {}
    for x, y in zip(xs, ys):
        k = int((x - x0) / (x1 - x0 + 1e-12) * largeur_px * 2)
        b = seaux.setdefault(k, [(x, y), (x, y)])
        if y < b[0][1]: b[0] = (x, y)
        if y > b[1][1]: b[1] = (x, y)
    pts = []
    for k in sorted(seaux):
        a, b = seaux[k]
        pts += sorted({a, b})
    return pts


def _hm(h):
    return f'{int(h)} h {round((h - int(h)) * 60):02d} min'


def _note(x, y, texte, ancre='start'):
    # texte avec un liseré blanc pour rester lisible par-dessus les courbes et la grille
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{ancre}" fill="{C["texte"]}" stroke="{C["fond"]}" '
            f'stroke-width="4" paint-order="stroke" font-size="12">{texte}</text>')


def dessiner(lignes, ev, chemin):
    W, G, D = 1100, 92, 150          # largeur, marge gauche, marge droite (étiquettes des courbes)
    H_TITRE, H_BANDE, ECART, H_AXE = 132, 150, 34, 56
    tmax = lignes[-1]['t_h']
    tx = lambda t: G + (W - G - D) * t / tmax
    larg = W - G - D
    t = [L['t_h'] for L in lignes]
    t_cut = (ev['moteurs_coupes'] or (0, 0))[0] / 3600
    ext = [e[0] / 3600 for e in ev['extinctions']]
    t_rappui = ext[0] + 60 / 3600 if ext else None

    bandes = [
        ('Courant tiré de la batterie (A)', [('i_batterie', C['bleu'], 'batterie'), ('i_moteurs', C['orange'], 'dont moteurs')], 0),
        ('Puissance (W)', [('p_batterie', C['bleu'], None)], 0),
        ('Énergie consommée depuis le départ (Wh)', [('energie_wh', C['bleu'], None)], 0),
        ('Charge de la batterie (%)', [('charge_pct', C['bleu'], None)], 0),
        ('Tensions (V)', [('u_batterie', C['bleu'], 'batterie'), ('u_12v_elec', C['vert'], '12 V électronique'),
                          ('u_moteurs', C['orange'], '12 V moteurs'), ('u_3v3', C['jaune'], '3,3 V ESP32')], 0),
    ]
    H = H_TITRE + len(bandes) * (H_BANDE + ECART) + H_AXE
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         f'font-family="Segoe UI, Arial, sans-serif" font-size="13">',
         f'<rect width="{W}" height="{H}" fill="{C["fond"]}"/>']
    e_tot = lignes[-1]['energie_wh']
    o.append(f'<text x="{G}" y="30" font-size="20" font-weight="600" fill="{C["texte"]}">'
             f'Consommation du robot sur une décharge complète (batterie 2,2 Ah, simulation)</text>')
    sous1 = (f'Roulage par cycles jusqu\'à la coupure des moteurs à 25 % ({_hm(t_cut)}), puis électronique seule (zone grisée)' if len(ext) > 1 else '')
    sous2 = (f'jusqu\'à l\'extinction à 10 % ({_hm(ext[-1])}).  Énergie totale tirée de la batterie : {_fmt(e_tot)} Wh.' if len(ext) > 1 else '')
    o.append(f'<text x="{G}" y="52" fill="{C["texte2"]}">{sous1}</text>')
    o.append(f'<text x="{G}" y="70" fill="{C["texte2"]}">{sous2}</text>')
    o.append(f'<text x="{G}" y="88" fill="{C["texte2"]}">Profil de roulage et consommation ESP32 + GPS estimés : '
             f'à remplacer par les mesures du robot (bms/verification/longue_duree.py).</text>')

    # phases (fond grisé = électronique seule) et repères verticaux
    y_haut, y_bas = H_TITRE, H_TITRE + len(bandes) * (H_BANDE + ECART) - ECART
    if len(ext) > 1:
        o.append(f'<rect x="{tx(t_rappui):.1f}" y="{y_haut}" width="{tx(ext[-1]) - tx(t_rappui):.1f}" '
                 f'height="{y_bas - y_haut}" fill="{C["zone"]}"/>')
    TY = []
    for i, (titre, series, _) in enumerate(bandes):
        y0 = H_TITRE + i * (H_BANDE + ECART)
        y1 = y0 + H_BANDE
        vals = [L[k] for k, _, _ in series for L in lignes]
        vmax = max(vals) * 1.08 or 1
        pas = _pas(vmax)
        vmax = math.ceil(vmax / pas) * pas
        if series[0][0] == 'charge_pct':
            vmax, pas = 100, 25
        ty = lambda v, y1=y1, y0=y0, vmax=vmax: y1 - (y1 - y0 - 18) * v / vmax
        TY.append(ty)
        o.append(f'<text x="{G}" y="{y0 + 4}" font-weight="600" fill="{C["texte"]}">{titre}</text>')
        v = 0
        while v <= vmax + 1e-9:
            o.append(f'<line x1="{G}" x2="{W - D}" y1="{ty(v):.1f}" y2="{ty(v):.1f}" stroke="{C["grille"] if v else C["axe"]}"/>')
            o.append(f'<text x="{G - 8}" y="{ty(v) + 4:.1f}" text-anchor="end" fill="{C["texte2"]}">{_fmt(v)}</text>')
            v += pas
        for k, coul, nom in (series[::-1] if titre.startswith('Tensions') else series):   # tension batterie par-dessus
            pts = _reduire(t, [L[k] for L in lignes], larg)
            d = 'M' + ' L'.join(f'{tx(a):.1f},{ty(b):.1f}' for a, b in pts)
            o.append(f'<path d="{d}" fill="none" stroke="{coul}" stroke-width="{1.2 if k.startswith("i_") or k == "p_batterie" else 2}" '
                     f'stroke-linejoin="round"/>')
        # légende en tête de bandeau (les courbes se croisent trop pour être étiquetées au bout)
        if len(series) > 1:
            x = W - D + 12
            for j, (k, coul, nom) in enumerate(series):
                yy = y0 + 22 + j * 20
                o.append(f'<line x1="{x}" x2="{x + 18}" y1="{yy - 4}" y2="{yy - 4}" stroke="{coul}" stroke-width="3" stroke-linecap="round"/>')
                o.append(f'<text x="{x + 24}" y="{yy}" fill="{C["texte"]}">{nom}</text>')
    # annotations : valeurs à lire directement sur les courbes (panneau, temps, valeur, texte, ancrage)
    def ligne_a(th):
        return min(lignes, key=lambda L: abs(L['t_h'] - th))
    if len(ext) > 1:
        milieu = (t_rappui + ext[-1]) / 2
        Lm, Lc, Lf = ligne_a(milieu), ligne_a(t_cut - 0.01), lignes[-1]
        roul = [L for L in lignes if 0.05 < L['t_h'] < t_cut]
        i_moy = sum(L['i_batterie'] for L in roul) / len(roul)
        p_moy = sum(L['p_batterie'] for L in roul) / len(roul)
        i_pic = max(L['i_batterie'] for L in roul)
        xg = tx(t_cut) + 10                                  # juste à droite de la coupure
        notes = [
            (0, xg, TY[0](max(L['i_batterie'] for L in roul)) + 4, f'← en roulant : {_fmt(i_moy)} A en moyenne, pointes à {_fmt(i_pic)} A', 'start'),
            (0, tx(milieu), TY[0](Lm['i_batterie']) - 10, f'électronique seule : {Lm["i_batterie"]*1000:.0f} mA', 'middle'),
            (1, xg, TY[1](max(L['p_batterie'] for L in roul)) + 4, f'← en roulant : {_fmt(p_moy)} W en moyenne', 'start'),
            (1, tx(milieu), TY[1](Lm['p_batterie']) - 10, f'électronique seule : {_fmt(Lm["p_batterie"])} W', 'middle'),
            (2, tx(t_cut) - 8, TY[2](Lc['energie_wh']) - 10, f'{_fmt(Lc["energie_wh"])} Wh à la coupure des moteurs', 'end'),
            (2, tx(ext[-1]) - 8, TY[2](Lf['energie_wh']) - 12, f'{_fmt(Lf["energie_wh"])} Wh au total', 'end'),
            (3, tx(t_cut) + 8, TY[3](25) - 10, '25 %', 'start'),
            (3, tx(ext[-1]) - 8, TY[3](10) - 10, '10 %', 'end'),
        ]
        for _, x, y, texte, ancre in notes:
            o.append(_note(x, y, texte, ancre))
    # repères d'événements, sur une ligne au-dessus des bandeaux
    reperes = [(t_cut, 'moteurs coupés (25 %)', 'end', -6)]
    if ext:
        reperes.append((t_rappui, '→ nouvel appui sur START : électronique seule', 'start', 6))
    if len(ext) > 1:
        reperes.append((ext[-1], 'extinction par l\'ESP32 (10 %)', 'end', -6))
    for te, nom, ancre, dx in reperes:
        o.append(f'<line x1="{tx(te):.1f}" x2="{tx(te):.1f}" y1="{y_haut - 22}" y2="{y_bas}" stroke="{C["texte2"]}" '
                 f'stroke-dasharray="4 4"/>')
        o.append(f'<text x="{tx(te) + dx:.1f}" y="{y_haut - 12}" text-anchor="{ancre}" font-size="12" '
                 f'fill="{C["texte2"]}">{nom}</text>')
    # axe du temps
    pas = _pas(tmax, 8)
    v = 0
    while v <= tmax + 1e-9:
        o.append(f'<line x1="{tx(v):.1f}" x2="{tx(v):.1f}" y1="{y_bas}" y2="{y_bas + 5}" stroke="{C["axe"]}"/>')
        o.append(f'<text x="{tx(v):.1f}" y="{y_bas + 20}" text-anchor="middle" fill="{C["texte2"]}">{_fmt(v)}</text>')
        v += pas
    o.append(f'<text x="{G + larg / 2}" y="{y_bas + 44}" text-anchor="middle" fill="{C["texte"]}">temps (heures)</text>')
    o.append('</svg>')
    with open(chemin, 'w', encoding='utf-8') as f:
        f.write('\n'.join(o))
