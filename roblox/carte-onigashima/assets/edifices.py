"""Édifices hauts de la couronne Onigashima : pagodes, donjons, tours de guet (yagura), temples sur pilotis et
sanctuaire de l'esplanade (constructeur 3 ; SPECS.md § 1 et § 5, STYLE.md § 4.0, § 4.C, § 4.E).

Toutes les fonctions suivent la convention des assets : `f(b, variant=0, **params) -> dict` ; origine au centre de
l'emprise, au sol (pour une pièce posée sur un piton : y = 0 = dessus du plateau) ; avant = -Z local (côté pelouse).
Silhouettes couronnées (toits empilés à coins relevés, cornes d'ivoire, flèches annelées, épis dorés), colonnes de
fenêtres chaudes côté pelouse (Neon `n_shoji` derrière des barreaux sombres), planches de rive claires en haut de ce
qui se découpe sur le ciel (règle R4). Toits R1 en trois niveaux de détail (complet, rue, loin : STYLE § 4.0).

| Fonction | Emprise, hauteur | Plafond par appel (pièces / Neon / transp. ; lumières) |
|---|---|---|
| pagode(b, variant=0, hauteur=120.0, diametre=40.0, neige=False, penche=0.0, coin=False, largeur=None, profondeur=None) | Ø diametre ; v2 largeur × profondeur | v0 140/8, v1 170/10, v2 100/6, v3 150/8/1 ; coin × 1,3 (0 ; coin 1) |
| donjon(b, variant=0, hauteur=160.0, diametre=48.0, etages=4, neige=False, coin=False) | Ø diametre | 210/18 ; coin × 1,3 (1 ; coin 2) |
| yagura(b, variant=0, hauteur=125.0, diametre=40.0, schema=0, neige=False, largeur=None, profondeur=None) | v0 Ø diametre ; v1 largeur × profondeur | v0 130/8 (1), v1 90/5 (0) |
| temple_pilotis(b, variant=0, hauteur=70.0, diametre=48.0, neige=False) | Ø diametre (plateau + 8) | 170/10 (0) |
| sanctuaire(b, variant=0, largeur=100.0, profondeur=60.0, hauteur=70.0) | largeur × profondeur | 260/24/4 (1) |

`lumiere=False` en paramètre : aucune lumière. Aucun texte, aucun emblème, aucun personnage (CONVENTIONS § 8).
"""
from __future__ import annotations

import contextlib
import math

import numpy as np

import palette
from kit import lumiere, rot_x, rot_z, shade

PETIT = {"collide": False, "shadow": False}
SHOJI_CHAUD = "#FF9A50"          # shoji orange-ambre des donjons et tours (moins « bureau » que le papier pâle)
GRIS_ISHIGAKI = ("#8A8A92", "#74747E", "#A6A6AE")   # gradins de pierre gris, arête claire
NEON = {"material": "Neon", "collide": False, "shadow": False}


def C(nom):
    """Nom de la palette (ou « nom*f », ou "#RRGGBB", ou tuple) → couleur du kit."""
    if isinstance(nom, tuple):
        return nom
    return palette.resoudre(nom)


def _lum(params) -> bool:
    return params.get("lumiere", True) is not False


# =====================================================================================================================
# Recettes communes (STYLE § 4.0)
# =====================================================================================================================

def _sch_toit(toit="tuile", toit_cote="tuile_claire", faitage="faitage", neige=False):
    s = {"jupe": C(toit), "jupe_cote": C(toit_cote), "pente": C(toit_cote), "faitage": C(faitage),
         "rive": C("rive"), "corne": C("ivoire"), "noyau": shade(C(toit), 0.8)}
    if neige:      # toit enneigé (SCHEMAS["toit"][2]) : pentes raides et faîtage en neige, jupe et rive gardées
        s["pente"], s["faitage"] = C("neige"), C("neige")
    return s


def _corne(b, base, sens, taille=2.0, couleur="ivoire", n=3, a0=15.0):
    """Corne d'ivoire recourbée au coin d'un toit : n segments (cylindre + boule) qui sortent en diagonale puis se
    relèvent de 32° par segment. 2 n pièces."""
    sx, sz = sens
    d = np.array([sx, 0.0, sz]) / math.sqrt(2)
    p = np.asarray(base, float)
    r = max(0.22, taille * 0.16)
    for i in range(n):
        a = math.radians(min(80.0, a0 + 32 * i))
        v = d * math.cos(a) + np.array([0, 1.0, 0]) * math.sin(a)
        q = p + v * taille * (0.55 - 0.1 * i)
        b.cyl_entre(p, q, r, C(couleur), name="Corne", **PETIT)
        b.ball(q, r, C(couleur), name="Corne", **PETIT)
        p, r = q, max(0.12, r * 0.72)


def _toit(b, x0, x1, z0, z1, y, h, st, *, lod="loin", releve=0.32, jupe=0.45, a=None, pans=True, faitage=True,
          noyau=True, rive=None, cornes=None, seg=None, oni=None, manque=(), taille_corne=None, ep_rive=0.6,
          oni_couleur=None, hb_rive=None, sous_face=None, a0_corne=15.0):
    """Toit R1 (croupe à profil creux et coins relevés). (x0..x1, z0..z1) = bord de l'avant-toit, y = niveau du bord,
    h = hauteur. lod : « complet » (rive sur 4 faces, 4 cornes de 3 segments, blocs d'about : 46 pièces), « rue »
    (rive avant, 2 cornes avant de 2 segments : ≈ 19), « loin » (rive avant, 2 cornes de 1 segment : ≈ 15).
    pans=False : jupe seule (sur toute la hauteur h, profondeur a), pour les jupes de donjon et les auvents.
    manque : faces sans jupe ni rive (toits brisés). hb_rive : hauteur des planches de rive (défaut 0,2 h, 0,5-1,6).
    sous_face : couleur d'une plaque peinte sous l'avant-toit (vue d'en bas, + 1 pièce). Renvoie {"sommet", "ya", "interieur"}."""
    W, D = x1 - x0, z1 - z0
    a = min(W, D) * 0.22 if a is None else a
    h1 = h if not pans else h * jupe
    h2 = 0.0 if not pans else h - h1
    xi0, xi1, zi0, zi1 = x0 + a, x1 - a, z0 + a, z1 - a
    if rive is None:
        rive = ("av", "ar", "g", "d") if lod == "complet" else ("av",)
    if cornes is None:
        cornes = 4 if lod == "complet" else 2
    if seg is None:
        seg = {"complet": 3, "rue": 2, "loin": 1}[lod]
    if oni is None:
        oni = lod == "complet"
    j, jc = st["jupe"], st["jupe_cote"]
    if "av" not in manque:
        b.wedge((x0, y, z0), (x1, y + h1, zi0), j, down="-z", studs="top", name="Jupe")
    if "ar" not in manque:
        b.wedge((x0, y, zi1), (x1, y + h1, z1), j, down="+z", studs="top", name="Jupe")
    if "g" not in manque:
        b.wedge((x0, y, zi0), (xi0, y + h1, zi1), jc, down="-x", studs="top", name="Jupe")
    if "d" not in manque:
        b.wedge((xi1, y, zi0), (x1, y + h1, zi1), jc, down="+x", studs="top", name="Jupe")
    ya = y + h1
    sommet = ya
    bouts = []
    if pans:
        zm, xm = (zi0 + zi1) / 2, (xi0 + xi1) / 2
        if (xi1 - xi0) >= (zi1 - zi0):           # faîtage parallèle à X
            b.wedge((xi0 - 0.6, ya, zi0), (xi1 + 0.6, ya + h2, zm), st["pente"], down="-z", studs="top", name="Pan")
            b.wedge((xi0 - 0.57, ya + 0.02, zm), (xi1 + 0.57, ya + h2, zi1), st["pente"], down="+z", studs="top",
                    name="Pan")
            r0, r1 = (xi0 - 1.2, ya + h2 - 0.9, zm - 0.8), (xi1 + 1.2, ya + h2 + 0.7, zm + 0.8)
            bouts = [(xi0 - 1.2, zm), (xi1 + 1.2, zm)]
            t_oni = (1.6, 2.2, 1.9)
        else:
            b.wedge((xi0, ya, zi0 - 0.6), (xm, ya + h2, zi1 + 0.6), st["pente"], down="-x", studs="top", name="Pan")
            b.wedge((xm, ya + 0.02, zi0 - 0.57), (xi1, ya + h2, zi1 + 0.57), st["pente"], down="+x", studs="top",
                    name="Pan")
            r0, r1 = (xm - 0.8, ya + h2 - 0.9, zi0 - 1.2), (xm + 0.8, ya + h2 + 0.7, zi1 + 1.2)
            bouts = [(xm, zi0 - 1.2), (xm, zi1 + 1.2)]
            t_oni = (1.9, 2.2, 1.6)
        if noyau:
            b.box((xi0 + 0.05, y, zi0 + 0.05), (xi1 - 0.05, ya + 0.02, zi1 - 0.05), st["noyau"], name="Coeur")
        if faitage:
            b.box(r0, r1, st["faitage"], studs="top", name="Faitage")
            sommet = ya + h2 + 0.7
            if oni:
                for (bx, bz) in bouts:
                    b.boxc((bx, ya + h2 + 0.6, bz), t_oni, oni_couleur or shade(st["faitage"], 0.85),
                           name="Oni", **PETIT)
                sommet = ya + h2 + 1.7
        else:
            sommet = ya + h2
    rv = st["rive"]
    hb_rive = max(0.5, min(1.6, 0.2 * h)) if hb_rive is None else hb_rive
    if sous_face is not None:
        # sous-face peinte de l'avant-toit (lue d'en bas, contre le ciel de nuit)
        b.box((x0 + 0.55, y - 0.33, z0 + 0.55), (x1 - 0.55, y - 0.08, z1 - 0.55), sous_face, name="Sous_face",
              **PETIT)
    L = {"av": (x0, x1), "ar": (x0, x1), "g": (z0, z1), "d": (z0, z1)}
    dy = h * releve if pans else min(h * releve * 2.2, 3.5)
    for f in rive:
        if f in manque:
            continue
        u0, u1 = L[f]
        k = (u1 - u0) * 0.2
        pts = [(u0 - 0.3, dy), (u0 + k, 0.0), (u1 - k, 0.0), (u1 + 0.3, dy)]

        def P(u, yy, f=f):
            if f == "av":
                return (u, y + yy + 0.1, z0 - 0.15)
            if f == "ar":
                return (u, y + yy + 0.1, z1 + 0.15)
            if f == "g":
                return (x0 - 0.15, y + yy + 0.1, u)
            return (x1 + 0.15, y + yy + 0.1, u)
        haut = {"av": (0, 0, -1), "ar": (0, 0, 1), "g": (-1, 0, 0), "d": (1, 0, 0)}[f]
        for i in range(3):
            (ua, ya_), (ub, yb_) = pts[i], pts[i + 1]
            ext = 0.25 if i == 1 else 0.0
            b.bloc_entre(P(ua - ext, ya_), P(ub + ext, yb_), hb_rive + 0.06 * i, ep_rive + 0.02 * (i % 2), rv,
                         haut=haut, studs="none", name="Rive", **PETIT)
    coins = [(x0, z0, -1, -1, ("av", "g")), (x1, z0, 1, -1, ("av", "d")),
             (x0, z1, -1, 1, ("ar", "g")), (x1, z1, 1, 1, ("ar", "d"))][:cornes]
    tc = taille_corne or max(1.4, h * 0.42)
    for (cx, cz, sx, sz, faces) in coins:
        if any(f in manque for f in faces):
            continue
        _corne(b, (cx, y + dy + 0.3, cz), (sx, sz), taille=tc, couleur=st.get("corne", "ivoire"), n=seg, a0=a0_corne)
    return {"sommet": sommet, "ya": ya, "interieur": (xi0, xi1, zi0, zi1)}


def _fenetre(b, cx, cy, zf, w, h, *, barres=2, neon="n_shoji", barre="bois_sombre", lum=None):
    """Fenêtre allumée sur une face -Z (plan du mur z = zf) : panneau Neon (dépasse de 0,2), barreaux sombres de 0,38
    dont l'avant est 0,26 devant le Neon. 1 Neon + `barres` pièces."""
    b.boxc((cx, cy, zf - 0.05), (w, h, 0.3), C(neon), name="Fenetre", lumiere=lum, **NEON)
    pas = w / (barres + 1)
    for i in range(barres):
        b.boxc((cx - w / 2 + pas * (i + 1), cy, zf - 0.34), (0.38, h + 0.3, 0.24), C(barre), name="Barreau", **PETIT)


def _rangee(b, cx, cy, zf, w, h, n, *, neon="n_shoji", montant="bois_sombre", lum=None, ep=1.0):
    """Rangée de n fenêtres sur une face -Z : une bande Neon derrière n + 1 montants sombres (lecture de loin :
    fenêtres de (w - (n + 1) ep) / n de large). 1 Neon + n + 1 pièces."""
    b.boxc((cx, cy, zf - 0.05), (w, h, 0.3), C(neon), name="Fenetres", lumiere=lum, **NEON)
    pas = (w - ep) / n
    for i in range(n + 1):
        b.boxc((cx - w / 2 + ep / 2 + pas * i, cy, zf - 0.34), (ep, h + 0.4, 0.24), C(montant), name="Montant",
               **PETIT)


def _chochin(b, pos, r=0.8, h=None, corps="n_lanterne", lum=None, cordon=0.5):
    """Lampion de papier (chōchin) suspendu au point `pos` : cordon, chapeau et culot noirs, corps Neon. 4 pièces."""
    h = h or 2.4 * r
    x, y, z = pos
    b.boxc((x, y - cordon / 2, z), (0.14, cordon, 0.14), C("cordon"), name="Cordon", **PETIT)
    yt = y - cordon
    b.cyl((x, yt - 0.15, z), r * 0.62, 0.3, C("noir_lanterne"), name="Chapeau", **PETIT)
    b.cyl((x, yt - 0.3 - h / 2, z), r, h, C(corps), name="Chochin", lumiere=lum, **NEON)
    b.cyl((x, yt - 0.3 - h - 0.15, z), r * 0.62, 0.3, C("noir_lanterne"), name="Culot", **PETIT)
    return yt - h - 0.6


def _toro(b, x, z, y0=0.0, k=1.0, lum=None, pierre="pierre"):
    """Lanterne de pierre (tōrō, type Kasuga) × k : 12 pièces, 1 Neon."""
    ps = C(pierre)
    pd = shade(ps, 0.82)
    b.cyl((x, y0 + 0.4 * k, z), 1.3 * k, 0.8 * k, pd, studs="top", name="Kiso")
    b.cyl((x, y0 + 2.4 * k, z), 0.55 * k, 3.2 * k, ps, name="Sao", **PETIT)
    b.boxc((x, y0 + 4.25 * k, z), (2.4 * k, 0.5 * k, 2.4 * k), pd, studs="top", name="Chudai", **PETIT)
    yb = y0 + 4.5 * k
    hf = 1.7 * k
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        b.boxc((x + dx * 0.78 * k, yb + hf / 2, z + dz * 0.78 * k), (0.42 * k, hf, 0.42 * k), ps, name="Montant",
               **PETIT)
    b.boxc((x, yb + hf / 2, z), (1.3 * k, hf * 0.9, 1.3 * k), C("n_papier"), name="Foyer", lumiere=lum, **NEON)
    yr = yb + hf
    b.boxc((x, yr + 0.2 * k, z), (3.0 * k, 0.4 * k, 3.0 * k), pd, studs="top", name="Kasa", **PETIT)
    b.wedge((x - 1.4 * k, yr + 0.4 * k, z - 1.4 * k), (x + 1.4 * k, yr + 1.3 * k, z), ps, down="-z", studs="top",
            name="Kasa", **PETIT)
    b.wedge((x - 1.4 * k, yr + 0.4 * k, z), (x + 1.4 * k, yr + 1.3 * k, z + 1.4 * k), ps, down="+z", studs="top",
            name="Kasa", **PETIT)
    b.ball((x, yr + 1.55 * k, z), 0.42 * k, ps, name="Hoju", **PETIT)


def _epi(b, x, y, z, k=1.0, couleur="or"):
    """Épi doré générique (fleuron de faîtage) : tige + boule. 2 pièces."""
    b.cyl((x, y + 0.9 * k, z), 0.35 * k, 1.8 * k, C(couleur), name="Epi", **PETIT)
    b.ball((x, y + 2.1 * k, z), 0.75 * k, C(couleur), name="Epi", **PETIT)


def _mur_bas(b, largeur, profondeur, hauteur=5.5, couleur="pierre", chaperon="ardoise"):
    """Mur bas de pierre à chaperon qui ferme toute la largeur d'une baie côté rue (tours de baie, D4) : avant à
    local z = -profondeur/2 + 2,5 ; rien devant -profondeur/2. 3 pièces."""
    z0 = -profondeur / 2 + 2.5
    L = largeur / 2 - 0.03
    b.box((-L, 0, z0 + 0.1), (L, 1.2, z0 + 2.3), C("pierre_sombre"), studs="top", name="Mur_Base")
    b.box((-L + 0.02, 1.2, z0 + 0.3), (L - 0.02, hauteur, z0 + 2.1), C(couleur), name="Mur")
    b.box((-L, hauteur, z0), (L, hauteur + 0.8, z0 + 2.4), C(chaperon), studs="top", name="Chaperon")


# =====================================================================================================================
# Pagode (C1, C6 coins SO et NO, D4 tours de baie)
# =====================================================================================================================

def pagode(b, variant=0, hauteur=120.0, diametre=40.0, neige=False, penche=0.0, coin=False, largeur=None,
           profondeur=None, **params):
    """Pagode à toits empilés (STYLE § 4.C C1). Origine sur le plateau du piton (v2 : au sol). v0 rouge à 5 toits,
    v1 sombre à 7 toits, v2 tour de baie à 3 toits (largeur × profondeur, mur bas côté rue, sans lumière), v3 ruine
    du coin hanté NO (toits brisés, feux follets bleus). `diametre` = portée du toit le plus bas (corps = /2,15).
    `penche` (degrés, + vers +X local) : la flèche et les deux toits du haut penchent. coin=True : une lumière."""
    v = int(variant) % 4
    s = palette.schema("pagode", v)
    H = float(hauteur)
    lum_ok = _lum(params)
    st = _sch_toit(s["toit"], s["toit_cote"], s["faitage"], neige)
    n = {0: 5, 1: 7, 2: 3, 3: 5}[v]
    k_corps, k_toit, dec = ((0.86, 0.88, 0.05) if v != 1 else (0.885, 0.9, 0.035))
    zc = 0.0
    emprise = (float(diametre), float(diametre))
    if v == 2:
        Lg = float(largeur) if largeur else float(diametre)
        Pf = float(profondeur) if profondeur else float(diametre)
        span = min(float(diametre), Lg - 4.0, Pf - 4.5)
        zc = 1.5 if profondeur else 0.0
        h_soc = max(6.0, 0.09 * H)
        emprise = (Lg, Pf)
    else:
        span = float(diametre)
        h_soc = 2.5
    corps0 = span / 2.15
    spire = (0.27 if v != 3 else 0.2) * H
    dispo = H - h_soc - spire
    fe = [1 - dec * i for i in range(n)]
    A = sum(0.7475 * fe[i] for i in range(n - 1)) + 1.05 * fe[-1]
    h0 = max(6.0, (dispo - (1.2 * (n - 1) + 1.7)) / A)
    rng = np.random.default_rng(17 + v)
    fen = s["fenetre"]
    sous = C({0: "laque_rouge", 1: "bois", 2: "laque_rouge"}.get(v, "bois_sombre"))   # sous-faces vues d'en bas
    if v == 2:
        with b.group("Mur"):
            _mur_bas(b, emprise[0], emprise[1], hauteur=5.5 if H < 85 else 6.5)
    with b.at((0, 0, zc), group="Pagode"):
        # soubassement de pierre
        sw = corps0 * 1.45
        if v == 2:
            b.box((-sw / 2, 0.04, -sw / 2), (sw / 2, h_soc, sw / 2), C(s["socle"]), studs="top", name="Socle")
            b.box((-sw / 2 - 1.2, 0, -sw / 2 - 1.2), (sw / 2 + 1.2, 1.4, sw / 2 + 1.2), C("pierre_sombre"),
                  studs="top", name="Socle")
        else:
            b.box((-sw / 2, 0.02, -sw / 2), (sw / 2, h_soc, sw / 2), C(s["socle"]), studs="top", name="Soubassement")
        y = h_soc
        corps, toit = corps0, span
        pile = contextlib.ExitStack()
        oy = 0.0
        sommet = y
        y_fen = []
        brises = {1: (17.0, 6.0, ("d", "ar")), 3: (-19.0, -5.0, ("g", "ar"))} if v == 3 else {}
        with pile:
            for i in range(n):
                if penche and i == n - 2:
                    pile.enter_context(b.at((0, y, 0), rot=rot_z(-float(penche))))
                    oy = y
                he = h0 * fe[i]
                hc = 0.5 * he
                hr = 0.55 * he
                yb = y - oy
                b.boxc((0, yb + hc / 2, 0), (corps, hc, corps), C(s["corps"]), name="Corps")
                coins_p = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
                npost = 4 if (i == 0 or (coin and i == 1)) else 2
                for (sx, sz) in coins_p[:npost]:
                    b.boxc((sx * (corps / 2 - 0.35), yb + hc / 2, sz * (corps / 2 - 0.35)), (1.0, hc + 0.02, 1.0),
                           C(s["poteaux"]), name="Poteau")
                # fenêtre chaude côté pelouse (la ruine garde un étage éteint)
                if not (v == 3 and i == 2):
                    w = max(3.2, min(4.6, corps * 0.34))
                    hw = max(3.8, min(5.8, hc - 1.2))
                    lum = None
                    if coin and lum_ok and v == 3 and i == 1:
                        lum = lumiere(palette.LUMIERES["onibi"], 30, 1.5)
                    _fenetre(b, 0, yb + hc * 0.5, -corps / 2, w, hw, barres=2 if (w >= 3.4 and v != 1) else 1, neon=fen, lum=lum)
                    y_fen.append(yb + hc * 0.5 + oy)
                # consoles sous le toit
                b.boxc((0, yb + hc + 0.5, 0), (corps + 1.6, 1.0, corps + 1.6), C("bois_sombre"), name="Consoles")
                yt = yb + hc + 1.0
                t = toit / 2
                dernier = i == n - 1
                lod = "rue" if i == 0 else "loin"
                hbr = max(1.2, min(2.4, 0.3 * hr))          # rive épaisse : lisible à 150-500 studs
                if i in brises:
                    az, ax, manque = brises[i]
                    with b.at((0, yt, 0), rot=rot_z(az) @ rot_x(ax)):
                        _toit(b, -t, t, -t, t, 0.0, hr, st, lod=lod, releve=0.32, faitage=False, noyau=False,
                              manque=manque, hb_rive=hbr)
                        b.bloc_entre((t * 0.3, -0.5, -t * 0.55), (t * 0.75, -hc * 0.8, -t * 0.9), 0.9, 0.5,
                                     C("bois_sombre"), name="Poutre_tombee", **PETIT)
                    r = {"sommet": yt + hr}
                else:
                    r = _toit(b, -t, t, -t, t, yt, hr, st, lod=lod, releve=0.42 if v != 3 else 0.32,
                          taille_corne=1.5 * max(1.4, hr * 0.42), a0_corne=48.0,   # plus grandes, plus dressées
                              faitage=dernier, noyau=dernier, oni=False, hb_rive=hbr,
                              rive=("av", "g", "d") if (i == 0 and v == 0) else None,
                              sous_face=sous if (v != 3 and i < n - 1) else None)
                if i == 0 and v != 3 and not coin:
                    # deux lampions rouges aux coins avant du premier toit (chaleur des réf. 1 et 6)
                    for sx in (-1, 1):
                        _chochin(b, (sx * (t - 2.4), yt - 0.35, -(t - 2.4)), r=1.8, cordon=0.8)
                if coin and v == 0 and i == 0:
                    # coin SO : balustrade rouge du premier étage et deux lampions (la lumière de la pièce)
                    yg = yb + 1.4
                    e = corps / 2 + 1.6
                    for j_, (p0, p1) in enumerate((((-e, yg, -e), (e, yg, -e)), ((-e, yg, -e), (-e, yg, e)), ((e, yg, -e), (e, yg, e)))):
                        b.bloc_entre(p0, p1, 0.5 - 0.05 * (j_ > 0), 0.5 - 0.05 * (j_ > 0), C("laque_rouge"), name="Garde_corps", **PETIT)
                    for sx in (-1, 1):
                        b.boxc((sx * e, yb + 0.7, -e), (0.6, 1.4, 0.6), C("laque_rouge"), name="Garde_corps", **PETIT)
                    for k, sx in enumerate((-1, 1)):
                        _chochin(b, (sx * (corps / 2 - 1.4), yt - 0.05, -corps / 2 - 2.2), r=1.5,
                                 lum=lumiere(palette.LUMIERES["lanterne"], 30, 2.0) if (lum_ok and k == 0) else None)
                if dernier:
                    sommet = r["sommet"] + oy
                y = yt + hr * 0.45 + 0.2 + oy if not dernier else y
                corps *= k_corps
                toit *= k_toit
            # flèche annelée (sōrin) : tige, 9 anneaux or / sombre, joyau
            yf = sommet - oy
            rb = max(1.2, 0.016 * H)
            if v == 3:
                with b.at((0, yf, 0), rot=rot_z(-9.0) @ rot_x(6.0)):
                    b.cyl((0, 1.0, 0), rb * 0.8, 2.4, C(s["fleche_sombre"]), name="Fleche")
                    b.cone_etage((0, 2.2, 0), rb, rb * 0.5, H - sommet - 3.0, [C(s["fleche"]), C(s["fleche_sombre"])],
                                 etages=6, profil="bas", name="Sorin", collide=False)
            else:
                hs = max(4.0, H - sommet - 2.2 - 2.0 * rb)
                b.cyl((0, yf + 1.0, 0), rb * 0.85, 2.4, C(s["fleche_sombre"]), name="Fleche")
                b.cone_etage((0, yf + 2.2, 0), rb, rb * 0.45, hs, [C(s["fleche"]), C(s["fleche_sombre"])], etages=9,
                             profil="bas", name="Sorin", collide=False)
                b.ball((0, yf + 2.2 + hs + rb * 0.8, 0), rb * 1.2, C(s["fleche"]), name="Hoju", **PETIT)
        # ruine : feux follets (flottants voulus) autour de la tour
        if v == 3:
            for k in range(3):
                a = math.radians(-120 + 60 * k + rng.uniform(-12, 12))
                rr = span * 0.5 + 2.5
                yy = H * (0.25 + 0.17 * k)
                b.ellipsoid((rr * math.sin(a), yy, -rr * math.cos(a) * 0.8), (1.8, 2.8, 1.8), C("n_onibi"),
                            name="Feu_follet", **NEON)
    return {"emprise": emprise, "hauteur": round(H, 2), "ame": round(corps0 / 2, 2), "sommet": round(H, 2),
            "fenetres_y": [round(v_, 1) for v_ in y_fen]}


# =====================================================================================================================
# Donjon (C2, C6 coins NE et SE)
# =====================================================================================================================

def donjon(b, variant=0, hauteur=160.0, diametre=48.0, etages=4, neige=False, coin=False, **params):
    """Donjon de château sur base de pierre fruitée (ishigaki) : 3 gradins et un talus, porte éclairée côté pelouse
    (la lumière), 3-5 niveaux d'enduit blanc réduits de 0,82 avec des rangées de fenêtres chaudes, jupes R1 à pignons
    chidori, toit irimoya à épis dorés, balustrade rouge au dernier niveau. Variantes = SCHEMAS["donjon"]."""
    v = int(variant) % 4
    s = palette.schema("donjon", v)
    H, d = float(hauteur), float(diametre)
    n = int(min(5, max(3, etages)))
    lum_ok = _lum(params)
    st = _sch_toit(s["toit"], s["toit_cote"], s["faitage"], neige)
    hb = 0.24 * H
    s0 = 0.70 * d
    hr_top = 0.13 * H
    # --- base de pierre ---
    with b.group("Ishigaki"):
        for k in range(3):
            # gradins gris nettement en retrait (0,1 par gradin), arête claire en haut de chacun
            w = s0 * (1 - 0.1 * k)
            y0_, y1_ = hb * k / 3, hb * (k + 1) / 3
            b.box((-w / 2, y0_, -w / 2), (w / 2, y1_ - 0.9, w / 2), C(GRIS_ISHIGAKI[k % 2]), studs="top",
                  name="Ishigaki")
            b.box((-w / 2 - 0.4, y1_ - 0.9, -w / 2 - 0.4), (w / 2 + 0.4, y1_, w / 2 + 0.4), C(GRIS_ISHIGAKI[2]),
                  studs="top", name="Ishigaki")
        tl = 0.07 * s0
        ht = hb / 3 * 0.92
        e = s0 / 2
        cb = C(GRIS_ISHIGAKI[1])
        m = 0.68 * e                  # talus au milieu de chaque face : les coins restent dans le disque
        b.wedge((-m, 0.02, -e - tl), (m, ht, -e), cb, down="-z", studs="top", name="Talus")
        b.wedge((-m, 0.02, e), (m, ht, e + tl), cb, down="+z", studs="top", name="Talus")
        b.wedge((-e - tl, 0.04, -m), (-e, ht - 0.02, m), cb, down="-x", studs="top", name="Talus")
        b.wedge((e, 0.04, -m), (e + tl, ht - 0.02, m), cb, down="+x", studs="top", name="Talus")
        # porte côté pelouse : cadre sombre, vantaux, imposte allumée (la lumière du pied), petit auvent
        zf = -e - tl - 0.4
        b.box((-4.0, 0.03, zf), (4.0, 11.2, -e + 0.6), C(s["bois"]), name="Porte")
        b.box((-3.0, 0.06, zf - 0.2), (3.0, 7.6, zf + 0.1), C("noir_kasagi"), name="Vantaux")
        _fenetre(b, 0, 9.6, zf + 0.05, 5.4, 2.6, barres=3, lum=lumiere(palette.LUMIERES["fenetre"], 30, 2.0)
                 if lum_ok else None)
        b.wedge((-5.0, 11.2, zf - 2.0), (5.0, 13.2, -e + 0.6), st["jupe"], down="-z", studs="top", name="Auvent")
    # --- niveaux ---
    W0 = 0.86 * s0
    Ws = [W0 * (0.8 if n >= 5 else 0.82) ** k for k in range(n)]
    Ds = [0.84 * w for w in Ws]
    dispo = H - hb - hr_top - 0.7 - 3.2 - 0.05 * (n - 1)
    fk = [1 - 0.08 * k for k in range(n)]
    hk0 = dispo / sum(fk)
    ov = 3.6
    y = hb
    y_fen = []
    with b.group("Niveaux"):
        for k in range(n):
            W, D = Ws[k], Ds[k]
            h = hk0 * fk[k]
            cache = 0.0 if k == 0 else 0.42 * hk0 * fk[k - 1]   # bas du niveau caché par la jupe du dessous
            b.box((-W / 2, y, -D / 2), (W / 2, y + h, D / 2), C(s["mur"]), name="Niveau")
            # 2-3 petits shoji orange-ambre côté pelouse (une seule bande Neon derrière de larges trumeaux d'enduit :
            # on lit des fenêtres séparées, pas une grille de bureaux)
            visible = h - cache
            nw = 3 if (k == 0 and W > 26) else 2
            hw = min(3.6, max(2.6, visible * 0.3))
            cy = y + cache + visible * 0.5 + 0.4
            lum = None
            if coin and lum_ok and k == 1:
                lum = lumiere(palette.LUMIERES["fenetre"], 30, 2.0)
            wf = 2.6 if k < 2 else 2.2
            ep = max(2.4, min(5.5, 0.12 * W))
            _rangee(b, 0, cy, -D / 2, nw * wf + (nw + 1) * ep, hw, nw, neon=SHOJI_CHAUD, montant=s["mur"], lum=lum,
                    ep=ep)
            y_fen.append(round(cy, 1))
            # bandeau sombre au-dessus des fenêtres et volets sombres sur les côtés
            b.box((-W / 2 - 0.12, y + h - 1.6, -D / 2 - 0.12), (W / 2 + 0.12, y + h - 0.6, D / 2 + 0.12),
                  C(s["bois"]), name="Bandeau")
            for sx in (-1, 1):
                b.boxc((sx * (W / 2 + 0.1), y + cache + visible * 0.5, 0), (0.3, 3.4, D * 0.5), C(s["bois"]),
                       name="Volets", **PETIT)
            ye = y + h
            if k < n - 1:
                # jupe R1 (sans pans : le niveau suivant la couvre), pignon chidori à l'avant
                W2, D2 = Ws[k + 1], Ds[k + 1]
                a = ov + (W - W2) / 2 + 0.6
                a = min(a, (D + 2 * ov) / 2 - 0.5)
                rj = 0.42 * h
                # jupe koshi évasée à chaque niveau (débord + 1,4), petites cornes aux coins avant de toutes les jupes
                ovk = ov + 1.4
                a = min(a + 1.4, (D + 2 * ovk) / 2 - 0.5)
                _toit(b, -W / 2 - ovk, W / 2 + ovk, -D / 2 - ovk, D / 2 + ovk, ye, rj, st, pans=False, a=a,
                      lod="rue" if k == 0 else "loin", rive=("av", "g", "d"),
                      cornes=(4 if coin else 2) if k == 0 else 2, seg=2, releve=0.36,
                      taille_corne=max(2.0, min(3.2 if coin else 2.4, 0.2 * W)) if k == 0 else max(1.8, min(2.4, 0.16 * W)),
                      sous_face=C("enduit"), hb_rive=2.0)
                # pignon chidori (triangle de toit tourné vers la pelouse, bordé de rive)
                wg = (0.42 if k % 2 == 0 else 0.3) * W
                hg = rj * 1.35
                zf_ = -D / 2 - ovk + 0.4
                zb_ = -D2 / 2 + 0.8
                b.wedge((-wg / 2, ye + 0.15, zf_), (0.0, ye + hg, zb_), st["jupe"], down="-x", studs="top",
                        name="Chidori")
                b.wedge((0.0, ye + 0.15, zf_ + 0.03), (wg / 2, ye + hg, zb_ - 0.03), st["jupe"], down="+x",
                        studs="top", name="Chidori")
                for sx in (-1, 1):
                    b.bloc_entre((sx * (wg / 2 + 0.6), ye + 0.0, zf_ - 0.2), (0.0, ye + hg + 0.45, zf_ - 0.2),
                                 0.7 + 0.05 * (sx > 0), 0.5 + 0.04 * (sx > 0), st["rive"], haut=(0, 0, -1),
                                 studs="none", name="Rive", **PETIT)
                y = ye + 0.05
            else:
                # balustrade rouge autour du dernier niveau (réf. 6)
                yg = y + max(1.5, cache + 0.6)
                e2 = W / 2 + 1.3
                f2 = D / 2 + 1.3
                for j_, (p0, p1) in enumerate( (((-e2, yg, -f2), (e2, yg, -f2)), ((-e2, yg, -f2), (-e2, yg, f2)),
                                 ((e2, yg, -f2), (e2, yg, f2)))):
                    b.bloc_entre(p0, p1, 0.6 - 0.06 * (j_ > 0), 0.6 - 0.06 * (j_ > 0), C("laque_rouge"), name="Garde_corps", **PETIT)
                for sx in (-1, 1):
                    b.boxc((sx * e2, yg - 0.8, -f2), (0.7, 1.6, 0.7), C("laque_rouge"), name="Garde_corps", **PETIT)
                # toit irimoya du sommet, épis dorés
                tt = _toit(b, -W / 2 - ov - 0.6, W / 2 + ov + 0.6, -D / 2 - ov - 0.6, D / 2 + ov + 0.6, ye,
                           hr_top, st, lod="rue", cornes=0, rive=("av", "g", "d"), releve=0.32, oni=False, sous_face=C("enduit"), hb_rive=2.0)
                xi0, xi1, zi0, zi1 = tt["interieur"]
                zm = (zi0 + zi1) / 2
                for sx in (-1, 1):
                    _epi(b, sx * ((xi1 - xi0) / 2 + 0.6), tt["sommet"] - 0.1, zm, k=2.0 if n >= 5 else 1.7)
                # pignon (chidori) sur l'avant du toit du sommet, bordé de rive
                wg, hg = 0.5 * W, hr_top * 0.62
                zf_, zb_ = -D / 2 - ov + 0.2, zm - 0.06
                b.wedge((-wg / 2, ye + 0.2, zf_), (0.0, ye + hg, zb_), st["pente"], down="-x", studs="top",
                        name="Chidori")
                b.wedge((0.0, ye + 0.2, zf_ + 0.03), (wg / 2, ye + hg, zb_ - 0.03), st["pente"], down="+x",
                        studs="top", name="Chidori")
                for sx in (-1, 1):
                    b.bloc_entre((sx * (wg / 2 + 0.6), ye + 0.05, zf_ - 0.2), (0.0, ye + hg + 0.5, zf_ - 0.2),
                                 0.8 + 0.05 * (sx > 0), 0.5 + 0.04 * (sx > 0), st["rive"], haut=(0, 0, -1),
                                 studs="none", name="Rive", **PETIT)
                b.ball((0, ye + hg + 0.9, zf_ - 0.1), 0.8, C(s["or"]), name="Epi", **PETIT)
                dyr = hr_top * 0.32
                for sx in (-1, 1):
                    b.ball((sx * (W / 2 + ov + 0.9), ye + dyr + 0.9, -D / 2 - ov - 0.8), 0.7, C(s["or"]),
                           name="Epi", **PETIT)
                sommet = tt["sommet"] + 3.2
    return {"emprise": (d, d), "hauteur": round(sommet, 2), "ame": round(s0 / 2, 2), "sommet": round(sommet, 2),
            "fenetres_y": y_fen}


# =====================================================================================================================
# Tour de guet (C4, D4 tours de baie)
# =====================================================================================================================

def yagura(b, variant=0, hauteur=125.0, diametre=40.0, schema=0, neige=False, largeur=None, profondeur=None,
           **params):
    """Tour de guet (yagura) : socle de pierre, 4 poteaux sombres en fruit contreventés en X tous les 12-16, cabine
    de guet à balcon, fenêtres chaudes sur 3 côtés, toit R1-rue, grand chōchin qui porte la lumière (v0). v1 : tour
    de baie (largeur × profondeur), mur bas côté rue, sans lumière. `schema` 0/1 = SCHEMAS["yagura"]."""
    v = int(variant) % 2
    s = palette.schema("yagura", int(schema))
    H = float(hauteur)
    d = float(diametre)
    lum_ok = _lum(params) and v == 0
    st = _sch_toit(s["toit"], s["toit_cote"], "faitage", neige)
    zc = 0.0
    emprise = (d, d)
    if v == 1:
        Lg = float(largeur) if largeur else d
        Pf = float(profondeur) if profondeur else d
        d = min(d, Lg - 4.0, Pf - 4.5)
        zc = 1.5 if profondeur else 0.0
        emprise = (Lg, Pf)
        with b.group("Mur"):
            _mur_bas(b, Lg, Pf, hauteur=5.5)
    hs = (0.11 if v == 0 else 0.1) * H
    B0, B1 = 0.5 * d, 0.34 * d
    Wc = 0.46 * d
    hcab = max(7.5, 0.075 * H)
    hr = max(5.5, 0.085 * H)
    t = Wc / 2 + max(3.2, 0.2 * Wc)
    yr = H - 2.6 - 0.7 - hr                    # bord du toit
    yc = yr - hcab - 1.0                       # dessous du plancher de la cabine
    with b.at((0, 0, zc), group="Tour"):
        sw = 0.62 * d
        b.box((-sw / 2, 0, -sw / 2), (sw / 2, hs * 0.55, sw / 2), C(s["socle"]), studs="top", name="Socle")
        sw2 = sw * 0.84
        b.box((-sw2 / 2, hs * 0.55, -sw2 / 2), (sw2 / 2, hs, sw2 / 2), shade(C(s["socle"]), 0.82), studs="top",
              name="Socle")
        # corps bas fermé (enduit ou planches) à bandeaux sombres et colonne de fenêtres chaudes, jupe R1 au sommet
        hbas = (0.30 if v == 0 else 0.26) * H
        Wb = 0.5 * d
        y1 = hs + hbas
        b.box((-Wb / 2, hs, -Wb / 2), (Wb / 2, y1, Wb / 2), C(s["cabine"]), name="Corps_bas")
        for f in (0.36, 0.7):
            b.box((-Wb / 2 - 0.12, hs + hbas * f - 0.6, -Wb / 2 - 0.12), (Wb / 2 + 0.12, hs + hbas * f + 0.6,
                  Wb / 2 + 0.12), C(s["poteaux"]), name="Bandeau")
        # un seul shoji chaud sur le corps bas (la cabine porte la lumière du haut)
        _fenetre(b, 0, hs + hbas * 0.6, -Wb / 2, 3.0, min(4.2, hbas * 0.2), barres=2, neon=SHOJI_CHAUD)
        ov = 3.2
        _toit(b, -Wb / 2 - ov, Wb / 2 + ov, -Wb / 2 - ov, Wb / 2 + ov, y1, max(3.5, 0.045 * H), st, pans=False,
              a=ov + 3.0, lod="rue" if v == 0 else "loin", rive=("av",), cornes=2, releve=0.3, sous_face=C("bois"))
        # cadre ouvert en fruit : 4 poteaux contreventés en X tous les 12-16
        Bf = 0.8 * Wb
        def demi(y_):
            return Bf / 2 + (B1 / 2 - Bf / 2) * (y_ - y1) / (yc - y1)
        ep_p = max(1.8, 0.06 * d)
        for (sx, sz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            b.bloc_entre((sx * Bf / 2, y1 - 0.4, sz * Bf / 2), (sx * B1 / 2, yc + 0.3, sz * B1 / 2), ep_p, ep_p,
                         C(s["poteaux"]), studs="none", name="Poteau")
        nsec = max(2, int(round((yc - y1) / 16.0)))
        ys = [y1 + (yc - y1) * i / nsec for i in range(nsec + 1)]
        eb = max(0.9, 0.032 * d)
        cx = C(s["croix"])
        for i in range(nsec):
            ya_, yb_ = ys[i], ys[i + 1]
            da, db = demi(ya_), demi(yb_)
            for sz in ((-1, 1) if v == 0 else (-1,)):
                o = 0.06 * sz
                b.bloc_entre((-da, ya_, sz * da), (db, yb_, sz * db + o), eb, eb, cx, studs="none", name="Croix",
                             **PETIT)
                b.bloc_entre((da, ya_, sz * da + o), (-db, yb_, sz * db + 2 * o), eb * 0.9, eb * 0.9, cx,
                             studs="none", name="Croix", **PETIT)
            for sx in (-1, 1):
                o = 0.06 * sx
                b.bloc_entre((sx * da, ya_, -da), (sx * db + o, yb_, db), eb, eb, cx, studs="none", name="Croix",
                             **PETIT)
                if v == 0:
                    b.bloc_entre((sx * da + o, ya_, da), (sx * db + 2 * o, yb_, -db), eb * 0.9, eb * 0.9, cx,
                                 studs="none", name="Croix", **PETIT)
            if i < nsec - 1:
                dd = demi(yb_)
                for j, (p0, p1) in enumerate((((-dd, yb_, -dd), (dd, yb_, -dd)), ((-dd, yb_, dd), (dd, yb_, dd)),
                                              ((-dd, yb_, -dd), (-dd, yb_, dd)), ((dd, yb_, -dd), (dd, yb_, dd)))):
                    k_ = 1.25 if j < 2 else 1.33
                    b.bloc_entre(p0, p1, eb * k_, eb * k_, C(s["poteaux"]), studs="none", name="Lisse", **PETIT)
        # cabine de guet à balcon
        ws = Wc + 4.0
        b.box((-ws / 2, yc, -ws / 2), (ws / 2, yc + 1.0, ws / 2), C("planche"), studs="top", name="Plancher")
        b.box((-Wc / 2, yc + 1.0, -Wc / 2), (Wc / 2, yr, Wc / 2), C(s["cabine"]), name="Cabine")
        hw = min(5.6, hcab - 2.0)
        wf = max(3.2, 0.42 * Wc)
        _fenetre(b, 0, yc + 1.0 + hcab * 0.55, -Wc / 2, wf, hw, barres=3 if wf > 4 else 2, neon=SHOJI_CHAUD)
        for yaw in (90, -90):
            with b.at((0, 0, 0), yaw=yaw):
                _fenetre(b, 0, yc + 1.0 + hcab * 0.55, -Wc / 2, wf * 0.7, hw * 0.8, barres=1, neon=SHOJI_CHAUD)
        e = ws / 2 - 0.3
        yg = yc + 2.2
        for j_, (p0, p1) in enumerate((((-e, yg, -e), (e, yg, -e)), ((-e, yg, -e), (-e, yg, e)), ((e, yg, -e), (e, yg, e)))):
            b.bloc_entre(p0, p1, 0.5 - 0.05 * (j_ > 0), 0.5 - 0.05 * (j_ > 0), C("laque_rouge"), name="Garde_corps", **PETIT)
        for (sx, sz) in ((-1, -1), (1, -1)):
            b.boxc((sx * e, yc + 1.6, sz * e), (0.6, 1.2, 0.6), C("laque_rouge"), name="Garde_corps", **PETIT)
        for (sx, sz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            b.boxc((sx * (Wc / 2 - 0.3), (yc + 1.0 + yr) / 2, sz * (Wc / 2 - 0.3)), (0.9, yr - yc - 1.06, 0.9),
                   C(s["poteaux"]), name="Poteau_cabine")
        tt = _toit(b, -t, t, -t, t, yr, hr, st, lod="rue", releve=0.32, oni=False, sous_face=C("bois"))
        _epi(b, 0, tt["sommet"] - 0.1, (tt["interieur"][2] + tt["interieur"][3]) / 2, k=1.1)
        # grand chōchin sous l'avant-toit (la lumière de la pièce, v0)
        rch = 2.0 if v == 0 else 1.3
        _chochin(b, (Wc / 2 + 0.6, yr - 0.1, -Wc / 2 - 1.6), r=rch, corps=s["lanterne"],
                 lum=lumiere(palette.LUMIERES["lanterne"], 30, 2.0) if lum_ok else None)
    return {"emprise": emprise, "hauteur": round(H, 2), "ame": round(B0 / 2, 2), "sommet": round(H, 2)}


# =====================================================================================================================
# Temple sur pilotis (C5, kakezukuri)
# =====================================================================================================================

def temple_pilotis(b, variant=0, hauteur=70.0, diametre=48.0, neige=False, **params):
    """Grande salle sur pilotis posée sur le plateau d'un piton (plateau = diametre - 8) : véranda en avant du plateau
    (débord 3,5), pilotis tous les 6 sur 2 rangs (ceux de l'avant descendent le long de la roche), 2 niveaux de
    longrines, salle à véranda éclairée (shoji derrière treillis rouge), auvent mokoshi, toit irimoya R1 à cornes.
    v0 enduit blanc et tuiles violettes ; v1 bois sombre, ardoise et un étage de plus. Sans lumière (le piton)."""
    v = int(variant) % 2
    H, d = float(hauteur), float(diametre)
    plateau = d - 8.0
    st = _sch_toit("tuile" if v == 0 else "ardoise", "tuile_claire" if v == 0 else "ardoise_claire", "faitage",
                   neige)
    mur = "enduit" if v == 0 else "bois"
    hp = 0.17 * H
    Wd = plateau
    zf = -plateau / 2 - 3.5
    zb = plateau / 2 - 2.5
    with b.group("Pilotis"):
        xs = np.linspace(-Wd / 2 + 0.8, Wd / 2 - 0.8, max(4, int(round(Wd / 6.0)) + 1))
        for x in xs:
            b.box((x - 0.6, -16.0, zf + 0.2), (x + 0.6, hp - 1.0, zf + 1.4), C("bois_clair"), name="Pilotis")
            b.box((x - 0.55, 0.0, zf + 6.2), (x + 0.55, hp - 1.0, zf + 7.3), C("bois"), name="Pilotis")
        for yy in (hp * 0.35, -6.0):
            b.box((-Wd / 2, yy, zf + 0.05), (Wd / 2, yy + 1.0, zf + 1.55), C("bois"), name="Longrine")
        for yy in (hp * 0.35, hp * 0.7):
            b.box((-Wd / 2 + 0.3, yy, zf + 6.1), (Wd / 2 - 0.3, yy + 0.9, zf + 7.4), C("bois"), name="Longrine",
                  **PETIT)
            for sx in (-1, 1):
                b.box((sx * (Wd / 2 - 0.2) - 0.45, yy + 0.05, zf + 0.3), (sx * (Wd / 2 - 0.2) + 0.45, yy + 0.95, zb),
                      C("bois"), name="Longrine", **PETIT)
        # roche de remplissage sous l'arrière du plancher
        b.box((-Wd / 2 + 1.0, 0.0, -plateau / 2 + 5.0), (Wd / 2 - 1.0, hp - 1.05, zb - 0.5), C("roche_ombre"),
              name="Assise")
    with b.group("Salle"):
        b.box((-Wd / 2, hp - 1.0, zf), (Wd / 2, hp, zb), C("planche"), studs="top", name="Plancher")
        # garde-corps de la véranda (avant et côtés)
        yg = hp + 1.6
        e = Wd / 2 - 0.4
        for j_, (p0, p1) in enumerate((((-e, yg, zf + 0.4), (e, yg, zf + 0.4)), ((-e, yg, zf + 0.4), (-e, yg, zf + 6.0)),
                         ((e, yg, zf + 0.4), (e, yg, zf + 6.0)))):
            b.bloc_entre(p0, p1, 0.6 - 0.05 * (j_ > 0), 0.6 - 0.05 * (j_ > 0), C("laque_rouge"), name="Garde_corps", **PETIT)
        for x in np.linspace(-e, e, 7):
            b.boxc((x, hp + 0.8, zf + 0.4), (0.5, 1.6, 0.5), C("laque_rouge"), name="Balustre", **PETIT)
        # salle : niveau bas (véranda éclairée), auvent mokoshi, niveau haut
        W = Wd - 6.0
        z0, z1 = zf + 7.5, zb - 1.0
        h1 = 0.21 * H
        b.box((-W / 2, hp, z0), (W / 2, hp + h1, z1), C(mur), name="Salle")
        wl = W - 4.0
        nb = 5
        b.boxc((0, hp + h1 * 0.45, z0 - 0.05), (wl, h1 * 0.6, 0.3), C("n_shoji"), name="Shoji", **NEON)
        pas = wl / nb
        for i in range(nb + 1):
            b.boxc((-wl / 2 + pas * i, hp + h1 / 2, z0 - 0.4), (1.2, h1, 0.5), C("laque_rouge"), name="Poteau")
        b.boxc((0, hp + h1 * 0.45, z0 - 0.3), (wl, 0.4, 0.2), C("bois_sombre"), name="Traverse", **PETIT)
        ym = hp + h1
        ov = 3.0
        _toit(b, -W / 2 - ov, W / 2 + ov, z0 - 6.0, z1 + ov, ym, 0.07 * H, st, pans=False, a=ov + 3.0,
              lod="rue", rive=("av", "g", "d"), cornes=2, seg=2, releve=0.3, taille_corne=2.6, sous_face=C("laque_rouge_ombre"))
        for sx in (-1, 1):
            _chochin(b, (sx * W * 0.28, ym - 0.1, z0 - 3.6), r=1.1, corps="n_lanterne")
        W2, z2a, z2b = W - 6.0, z0 + 3.0, z1 - 3.0
        h2 = 0.13 * H
        b.box((-W2 / 2, ym + 0.05, z2a), (W2 / 2, ym + h2, z2b), C(mur), name="Salle_haute")
        _rangee(b, 0, ym + 0.07 * H + (h2 - 0.07 * H) * 0.5 + 0.3, z2a, W2 * 0.6, 3.4, 4, montant="laque_rouge",
                ep=1.0)
        yy = ym + h2
        if v == 1:
            # un étage de plus (silhouette en deux toits)
            _toit(b, -W2 / 2 - 2.5, W2 / 2 + 2.5, z2a - 2.5, z2b + 2.5, yy, 0.06 * H, st, pans=False, a=5.0,
                  lod="loin", rive=("av",), cornes=2, seg=1, releve=0.3, sous_face=C("laque_rouge_ombre"))
            W3 = W2 - 8.0
            b.box((-W3 / 2, yy + 0.05, z2a + 3.0), (W3 / 2, yy + 0.09 * H, z2b - 3.0), C(mur), name="Salle_haute")
            _fenetre(b, 0, yy + 0.06 * H, z2a + 3.0, 4.0, 3.6, barres=2)
            yy += 0.09 * H
            W2, z2a, z2b = W3, z2a + 3.0, z2b - 3.0
        # toit irimoya principal
        ht = max(8.0, H - yy - 2.6)
        ht = min(ht, 0.62 * (z2b - z2a + 9.0))
        tt = _toit(b, -W2 / 2 - 4.5, W2 / 2 + 4.5, z2a - 4.5, z2b + 4.5, yy, ht, st, lod="rue",
                   rive=("av", "g", "d"), cornes=4, seg=2, releve=0.32, oni=True, oni_couleur=C("or"), sous_face=C("laque_rouge_ombre"))
        sommet = tt["sommet"]
        # escalier de pierre sur le côté, du plateau au plancher
        b.wedge((Wd / 2 - 0.2, 0.0, zb - 7.0), (Wd / 2 + 3.2, hp - 1.05, zb - 2.0), C("pierre_sombre"), down="+x",
                studs="top", name="Escalier")
    return {"emprise": (d, d), "hauteur": round(sommet, 2), "ame": round(plateau / 2, 2), "sommet": round(sommet, 2),
            "plateau": plateau}


# =====================================================================================================================
# Sanctuaire de l'esplanade (E1)
# =====================================================================================================================

def sanctuaire(b, variant=0, largeur=100.0, profondeur=60.0, hauteur=70.0, **params):
    """Sanctuaire (repère de l'esplanade, sous l'île) : plateforme de pierre à studs et 5 marches jusqu'au bord avant
    (local z = -profondeur/2), salle de culte (haiden) ≈ 70 × 34 (poteaux rouges, enduit, bandeau de shoji Neon en
    panneaux ≤ 6 × 6, toit irimoya R1 complet à cornes et épis dorés), porche à karahafu sur l'axe, sanctuaire
    intérieur (honden) plus haut derrière (chigi, katsuogi), 2 petites lanternes de pierre, tronc à offrandes,
    corde tressée unie, clôtures rouges. Symétrique autour de x = 0. Une lumière : la façade de la salle."""
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    lum_ok = _lum(params)
    st = _sch_toit("tuile", "tuile_claire", "faitage", False)
    zA = -P / 2                       # bord avant (ligne z -490 sur la carte)
    zp = zA + 5.0                     # avant de la plateforme
    hp = 4.0
    Wp = min(80.0, L - 20.0)
    zh0 = zp + 8.0                    # mur avant de la salle
    Dh = min(34.0, P - 26.0)
    zh1 = zh0 + Dh
    Wh = min(70.0, Wp - 10.0)
    hw = 14.0
    with b.group("Plateforme"):
        b.box((-Wp / 2 - 0.6, 0.0, zp - 0.6), (Wp / 2 + 0.6, 1.0, P / 2 - 0.4), C("pierre_sombre"), studs="top",
              name="Plateforme")
        b.box((-Wp / 2, 1.0, zp), (Wp / 2, hp, P / 2 - 1.0), C("pierre"), studs="top", name="Plateforme")
        for i in range(5):
            z0 = zA + 0.08 + i * 1.0
            y1 = (i + 1) * hp / 5
            b.box((-16.0 + 0.03 * i, 0.02 + 0.01 * i, z0), (16.0 - 0.03 * i, y1 - 0.02 * (i == 4),
                  zp + 0.1 + 0.03 * i), C("pierre_sombre"), studs="top", name="Marche")
            b.box((-16.05, y1 - 0.3, z0 - 0.05), (16.05, y1 + 0.03, z0 + 0.35), C("pierre_inlay"), studs="top",
                  name="Nez_marche", **PETIT)
    with b.group("Haiden"):
        b.box((-Wh / 2, hp, zh0), (Wh / 2, hp + hw, zh1), C("enduit"), name="Salle")
        # bandeau de shoji en panneaux ≤ 6 × 6 entre des poteaux rouges (la lumière de la pièce au centre)
        nb = 11
        pas = Wh / nb
        b.boxc((0, hp + 7.2, zh0 - 0.05), (Wh - 1.0, 5.6, 0.3), C("n_shoji"), name="Shoji",
               lumiere=lumiere(palette.LUMIERES["fenetre"], 30, 2.0) if lum_ok else None, **NEON)
        for i in range(nb + 1):
            x = -Wh / 2 + pas * i
            b.boxc((x, hp + hw / 2, zh0 - 0.45), (1.4, hw + 0.02, 0.9), C("laque_rouge"), name="Poteau")
        b.boxc((0, hp + 7.2, zh0 - 0.33), (Wh - 1.0, 0.4, 0.24), C("bois_sombre"), name="Traverse", **PETIT)
        b.boxc((0, hp + 10.6, zh0 - 0.4), (Wh + 0.4, 1.2, 0.6), C("bois_sombre"), name="Linteau")
        for sx in (-1, 1):
            b.boxc((sx * (Wh / 2 - 0.2), hp + hw / 2, zh1 - 0.2), (1.4, hw + 0.02, 1.4), C("laque_rouge"),
                   name="Poteau")
        # toit irimoya complet (avant-toits ≈ 84 × 46, h 22), épis dorés
        ov = (min(84.0, Wh + 14.0) - Wh) / 2
        ht = 22.0
        tt = _toit(b, -Wh / 2 - ov, Wh / 2 + ov, zh0 - 6.0, zh1 + 6.0, hp + hw, ht, st, lod="complet", releve=0.32,
                   taille_corne=4.2, oni=True, oni_couleur=C("or"), hb_rive=2.0,
                   sous_face=C("laque_rouge_ombre"))
        xi0, xi1, zi0, zi1 = tt["interieur"]
        zm = (zi0 + zi1) / 2
        faite = (0.0, round(tt["sommet"] - 1.0, 2), round(zm, 2))
        for sx in (-1, 1):
            _epi(b, sx * ((xi1 - xi0) / 2 + 1.2), tt["sommet"] - 0.2, zm, k=1.4)
        # porche à karahafu sur l'axe
        zk0, zk1 = zp + 0.8, zh0 - 0.2
        for sx in (-1, 1):
            b.boxc((sx * 7.0, hp + 8.0, zk0 + 0.7), (1.4, 16.0, 1.4), C("laque_rouge"), name="Poteau_porche")
        b.boxc((0, hp + 15.4, zk0 + 0.7), (15.6, 1.3, 1.25), C("bois_sombre"), name="Linteau_porche")
        yk = hp + 16.0
        # profil en cloche du karahafu : bouts tombants, milieu bombé (5 tronçons de toit + 5 planches de rive)
        prof = [(-11.0, yk - 0.4), (-6.5, yk + 1.9), (-2.6, yk + 3.4), (2.6, yk + 3.4), (6.5, yk + 1.9),
                (11.0, yk - 0.4)]
        zc_ = (zk0 + zk1 + 2.0) / 2 - 0.6
        prof_k = zk1 + 2.0 - zk0 + 1.2
        for i in range(5):
            (xa, ya_), (xb, yb_) = prof[i], prof[i + 1]
            b.bloc_entre((xa - 0.15, ya_, zc_), (xb + 0.15, yb_, zc_), prof_k + 0.04 * (i % 2), 1.2 + 0.05 * (i % 2),
                         st["jupe"], studs="top", name="Karahafu")
            b.bloc_entre((xa - 0.2, ya_ - 0.25, zk0 - 1.25), (xb + 0.2, yb_ - 0.25, zk0 - 1.25), 1.0 + 0.04 * (i % 2),
                         0.6 + 0.05 * (i % 2), C("rive"), haut=(0, 0, -1), studs="none", name="Rive", **PETIT)
        b.box((-6.6, yk - 0.6, zk0 - 0.2), (6.6, yk + 1.2, zk0 + 1.2), C("bois_sombre"), name="Pignon")
        # corde tressée unie et papiers blancs (sans inscription), tronc à offrandes, lampions
        yc_ = hp + 14.0
        pts = [(-6.2, yc_, zk0 - 0.1), (-2.5, yc_ - 1.5, zk0 - 0.1), (2.5, yc_ - 1.5, zk0 - 0.1), (6.2, yc_, zk0 - 0.1)]
        for i in range(3):
            b.cyl_entre(pts[i], pts[i + 1], 0.55, C("poignee"), name="Corde", **PETIT)
        for x in (-3.5, 0.0, 3.5):
            b.boxc((x, yc_ - 3.0 + (0.6 if x else 0), zk0 - 0.1), (0.7, 1.8, 0.2), C("papier"), name="Papier", **PETIT)
        b.box((-3.2, hp, zk0 + 3.2), (3.2, hp + 2.6, zk0 + 5.4), C("bois_sombre"), name="Tronc_offrandes")
        b.box((-3.4, hp + 2.6, zk0 + 3.0), (3.4, hp + 3.0, zk0 + 5.6), C("bois"), studs="top", name="Tronc_offrandes",
              **PETIT)
        for sx in (-1, 1):
            _chochin(b, (sx * 4.2, yk - 0.7, zk0 + 2.5), r=1.2)
            _chochin(b, (sx * 20.0, hp + hw - 0.4, zh0 - 3.2), r=1.3, corps="n_coeur")
            for x_ in (11.0, 29.0):      # rangée de lampions sous l'avant-toit (réf. 1 et 3)
                _chochin(b, (sx * x_, hp + hw - 0.4, zh0 - 3.2), r=1.5, corps="n_lanterne")
    with b.group("Honden"):
        # sanctuaire intérieur derrière, plus haut : la silhouette pointe vers le crâne
        Wn, zn0, zn1 = 26.0, zh1 + 1.0, min(P / 2 - 2.5, zh1 + 12.0)
        b.box((-Wn / 2 - 1.0, hp, zn0 - 1.0), (Wn / 2 + 1.0, hp + 16.0, zn1 + 0.5), C("pierre"), studs="top",
              name="Socle_honden")
        yh = hp + 16.0
        hhn = 18.0
        b.box((-Wn / 2 + 2.0, yh, zn0 + 0.5), (Wn / 2 - 2.0, yh + hhn, zn1 - 1.0), C("laque_rouge"), name="Honden")
        _rangee(b, 0, yh + hhn * 0.55, zn0 + 0.5, Wn - 8.0, 4.4, 3, montant="bois_sombre")
        yt = yh + hhn
        htn = max(10.0, min(22.0, H - yt - 7.0))
        tn = _toit(b, -Wn / 2 - 2.5, Wn / 2 + 2.5, zn0 - 2.5, zn1 + 1.2, yt, htn, st, lod="rue",
                   rive=("av", "g", "d"), cornes=2, seg=2, releve=0.3, taille_corne=3.0)
        xi0, xi1, zi0, zi1 = tn["interieur"]
        zm = (zi0 + zi1) / 2
        ys = tn["sommet"]
        for sx in (-1, 1):            # chigi : planches croisées aux bouts du faîtage
            xb = sx * ((xi1 - xi0) / 2 + 0.6)
            b.bloc_entre((xb - sx * 0.2, ys - 2.0, zm - 2.4), (xb + sx * 0.6, ys + 4.5, zm + 1.0), 0.7, 0.7,
                         C("bois_sombre"), name="Chigi", **PETIT)
            b.bloc_entre((xb - sx * 0.2, ys - 2.0, zm + 2.4), (xb + sx * 0.6, ys + 4.5, zm - 1.0), 0.7, 0.7,
                         C("bois_sombre"), name="Chigi", **PETIT)
        for x in (-5.0, 0.0, 5.0):    # katsuogi : rondins sur le faîtage, bouts dorés
            b.cyl((x, ys + 0.6, zm), 0.7, 4.0, C("bois_sombre"), axis="z", name="Katsuogi", **PETIT)
        _epi(b, 0, ys + 1.2, zm, k=1.2)
        sommet = ys + 1.2 + 2.1 * 1.2 + 0.9
    with b.group("Abords"):
        for sx in (-1, 1):
            _toro(b, sx * 20.0, zA + 2.5, 0.0, k=0.9)
            # clôture rouge (tamagaki) le long des côtés de la plateforme
            xf = sx * (Wp / 2 + 4.0)
            for yy in (1.4, 3.0):
                b.box((xf - 0.3, yy, zp + 2.0), (xf + 0.3, yy + 0.5, P / 2 - 3.0), C("laque_rouge"), name="Cloture",
                      **PETIT)
            for z in np.linspace(zp + 2.0, P / 2 - 3.0, 5):
                b.boxc((xf, 1.9, z), (0.8, 3.8, 0.8), C("laque_rouge"), name="Cloture", **PETIT)
    return {"emprise": (L, P), "hauteur": round(sommet, 2), "ame": round(Wh / 2, 2), "sommet": round(sommet, 2),
            "accroche_guirlande": (0.0, round(hp + 15.4, 2), round(zk0 + 0.7, 2)), "accroche_faitage": faite}
