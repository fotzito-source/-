"""Onigashima : l'île du ciel au crâne cornu, pièce maîtresse de la carte (recette A de STYLE.md § 4.A).

Une île de roche sombre flotte au nord, au-dessus de l'esplanade : plateau à falaise striée (colonnes et
corniches), masse inversée à gradins larges (facettes, gouttes, stalactites, liserés violets brisés), crâne de démon
générique en façade (calotte bosselée, arcade en V, orbites profondes aux yeux brûlants à trois couches, fissures
brûlantes, nez en cœur renversé, rangée de dents, bouche rougeoyante visible d'en bas), deux grandes cornes noires
en croissant, remparts et crêtes trapues aux épaules, flèches rocheuses, deux pagodes et deux salles aux fenêtres
allumées, rangées de lampions sous les rebords, rubans-flammes violets (bande qui enfle, flammèches couchées) qui
ne passent jamais devant le visage.

Repère local : origine au niveau de la bouche (ym = 0) sur l'axe du visage ; le visage regarde -Z local ; plan du
visage en z = -0,30 F. Sur la carte : `with b.at((0, 365, -1000), yaw=180)` (le visage regarde alors le sud) ;
+X local = ouest de la carte, -X local = est. Tout est proportionnel à F (F = 170 sur la carte).

Variantes : 0 = A1-A7 (crâne, cornes, falaise, racine, lampions, épaules, rubans) ; 1 = 0 + A8 (katana planté
sur l'épaule est + un grand éclair à deux branches) ; 2 = 0 avec une ombrelle rouge géante à lampions à la place de
la pagode ouest.

Tout est sans collision (personne n'atteint l'île) ; l'intégrateur coupe aussi les ombres de tout le ciel.
Studs seulement sur les dessus du plateau, des gradins de la calotte, de la falaise et des toits.
Aucun texte, aucun emblème, aucun personnage : un crâne de démon générique en roche.
"""
from __future__ import annotations

import math

import numpy as np

from kit import lumiere, rot_x, rot_y, rot_z, shade

# ---------------------------------------------------------------------------------------------------------------
# Couleurs (noms de STYLE.md § 2 ; palette.py les portera : on les y reprend s'il les a déjà, sinon ces valeurs)
# ---------------------------------------------------------------------------------------------------------------
COULEURS = {
    # roche de l'île
    "ile_roche": "#454C70", "ile_pic": "#525C80", "ile_claire": "#6A74A0", "ile_dessous": "#2C3150",
    # crâne
    "crane": "#8A3532", "crane_eclaire": "#B84A3C", "crane_sommet": "#4E2630", "dent": "#E2B48A",
    "corne": "#3A2230", "corne_base": "#7A3A30",
    # accessoires
    "acier": "#C8CCD8", "poignee": "#D8C8A0", "or": "#E2B04E",
    # bâtiments
    "tuile": "#6C3A86", "tuile_claire": "#80509C", "faitage": "#3E2850", "rive": "#CBC3E2",
    "laque_rouge": "#C8352E", "laque_rouge_ombre": "#8E2A26", "bois_sombre": "#4E3628", "noir_kasagi": "#2A2430",
    "pierre_sombre": "#4E4250", "ivoire": "#EDE3CC", "neige": "#D6DEF4", "papier": "#F2E6CC",
    # Neon
    "n_lanterne": "#E8461E", "n_coeur": "#FFB347", "n_shoji": "#F2D7A6",
    "n_oeil_coeur": "#FFF2A8", "n_oeil": "#FFD84A", "n_oeil_bord": "#FF7A2E", "n_oeil_halo": "#C8401E",
    "n_bouche": "#B0202A", "n_ruban": "#5B47C8", "n_ruban_coeur": "#9A88FF",
    "n_eclair": "#E6E2FF", "n_eclair_halo": "#5048E0",
}
try:                                   # palette de la carte, seulement si elle porte déjà les noms de la bible
    import palette as _palette
    _P = getattr(_palette, "P", {})
    if "ile_roche" in _P and "n_oeil" in _P:
        COULEURS.update({k: _P[k] for k in COULEURS if isinstance(_P.get(k), str)})
except Exception:                      # palette.py absente ou en cours d'écriture : valeurs ci-dessus
    pass
# roche propre à l'île (finition) : plus sombre et plus violette que les tours du nord, pour que l'île s'en
# détache ; éclair un peu moins vif que les yeux
COULEURS.update({"ile_roche": "#3A3558", "ile_pic": "#46406A", "ile_claire": "#5C5490", "ile_dessous": "#23203A",
                 "n_eclair": "#B0A8E0"})

# teintes propres à l'île (hors palette commune)
FOND_BOUCHE = "#7A3418"      # paroi du fond de la bouche-grotte (rougie par la lumière de la bouche)
CHAPEAU = "#241A22"          # chapeaux et culots des lampions
LISERE = "#4A4285"
RUBAN_DOS = "#8C78D0"      # arcs arrière des rubans : lavande mate (SmoothPlastic, pas de Neon)           # liseré violet tamisé (Neon) des bords de gradins : lueur des rubans (réf. 4)
# PointLight (STYLE.md § 2.6)
L_YEUX, L_BOUCHE, L_FENETRE, L_LANTERNE = "#FF8A3D", "#FF7A30", "#FFB070", "#FF8A3D"

NEON = {"material": "Neon"}
SANS = {"collide": False, "shadow": False}


def C(nom: str) -> str:
    return COULEURS[nom]


def _bezier(p0, p1, p2, p3, t):
    p0, p1, p2, p3 = (np.asarray(v, float) for v in (p0, p1, p2, p3))
    u = 1.0 - t
    return u ** 3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t ** 3 * p3


def _repere(x, y):
    """Rotation d'axe X local `x` et d'axe Y local au plus près de `y` (colonnes orthonormées, déterminant +1)."""
    x = np.asarray(x, float) / np.linalg.norm(x)
    y = np.asarray(y, float)
    y = y - (y @ x) * x
    y = y / np.linalg.norm(y)
    return np.column_stack([x, y, np.cross(x, y)])


# ---------------------------------------------------------------------------------------------------------------
# A1 Crâne : face en cadre (orbites et bouche creuses), calotte en dôme à gradins bosselés, yeux, nez, dents
# ---------------------------------------------------------------------------------------------------------------
def _crane(b, F, rng):
    f = F
    zf = -0.30 * f                      # plan du visage
    zb = zf + 0.14 * f                  # dos des blocs du cadre
    cr, ce, cs = C("crane"), C("crane_eclaire"), C("crane_sommet")
    # noyau de la tête (fond des orbites, fond de la bouche, nuque)
    b.box((-0.47 * f, -0.03 * f, zf + 0.10 * f), (0.47 * f, 0.785 * f, 0.66 * f), cs, name="Tete")
    # --- cadre du visage (fronts décalés de 1-2 studs : aucune face confondue)
    b.box((-0.355 * f, 0.268 * f, zf - 0.010 * f), (0.355 * f, 0.33 * f, zb), ce, name="Levre")
    for sx in (-1, 1):
        # joues étroites de part et d'autre de la bouche
        b.box((sx * 0.335 * f, -0.036 * f, zf + 0.004 * f), (sx * 0.395 * f, 0.312 * f, zb - 0.004 * f), cr,
              name="Joue")
        # pan de mâchoire : le bas du visage s'affine vers le menton (coin retourné : large en haut, étroit en bas)
        b.wedge_under((sx * 0.39 * f, -0.03 * f, zf + 0.012 * f), (sx * 0.50 * f, 0.33 * f, zb + 0.04 * f),
                      shade(cr, 0.9), down="+x" if sx > 0 else "-x", name="Machoire")
        # tempe bombée (contour arrondi de la tête, derrière le cadre)
        b.ellipsoid((sx * 0.47 * f, 0.56 * f, zf + 0.20 * f), (0.34 * f, 0.52 * f, 0.40 * f), shade(cr, 0.92),
                    name="Tempe_bombee")
        # tempes (montants extérieurs des orbites)
        b.box((sx * 0.42 * f, 0.355 * f, zf + 0.003 * f), (sx * 0.50 * f, 0.79 * f, zb + 0.002 * f), ce, name="Tempe")
        # tempes chanfreinées jusqu'à ± 0,62 F (le crâne s'élargit à hauteur des yeux)
        b.wedge((sx * 0.495 * f, 0.36 * f, zf + 0.03 * f), (sx * 0.62 * f, 0.78 * f, 0.30 * f), shade(cr, 0.88),
                down="+x" if sx > 0 else "-x", name="Tempe")
        # pommettes sous le coin extérieur des yeux (éclairées par la lueur des yeux)
        b.ellipsoid((sx * 0.39 * f, 0.33 * f, zf - 0.015 * f), (0.25 * f, 0.13 * f, 0.13 * f), ce, name="Pommette")
    b.box((-0.495 * f, 0.305 * f, zf), (0.495 * f, 0.36 * f, zb - 0.002 * f), ce, name="Pommettes_bande")
    b.box((-0.055 * f, 0.35 * f, zf - 0.010 * f), (0.055 * f, 0.632 * f, zb - 0.006 * f), ce, name="Arete_nez")
    b.box((-0.49 * f, 0.625 * f, zf - 0.005 * f), (0.49 * f, 0.80 * f, zb + 0.004 * f), ce, name="Front")
    # arcade sourcilière lourde en V (centre plus bas : regard mauvais), en saillie de 0,09 F
    for sx in (-1, 1):
        b.part("block", (0.47 * f, 0.085 * f, 0.15 * f), (sx * 0.245 * f, 0.652 * f, zf - 0.02 * f),
               rot_z(sx * 8.0), shade(cs, 1.05), name="Arcade")
    # --- yeux : halo rouge, bord orange, œil jaune, cœur pâle, emboîtés et de plus en plus avancés ; la lumière
    # de chaque œil est posée devant le visage (elle éclaire arcade, pommettes, arête du nez : lueur des yeux)
    yeux = []
    for sx in (-1, 1):
        cx, cy = sx * 0.2375 * f, 0.49 * f
        R = rot_z(sx * 9.0)
        b.part("ellipsoid", (0.39 * f, 0.29 * f, 0.10 * f), (cx, cy, zf + 0.07 * f), R, C("n_oeil_halo"),
               name="Orbite", **NEON, **SANS)
        b.part("ellipsoid", (0.31 * f, 0.21 * f, 0.10 * f), (cx, cy - 0.004 * f, zf + 0.045 * f), R, C("n_oeil_bord"),
               name="Oeil_bord", **NEON, **SANS)
        b.part("ellipsoid", (0.22 * f, 0.145 * f, 0.08 * f), (cx, cy - 0.010 * f, zf + 0.020 * f), R, C("n_oeil"),
               name="Oeil", **NEON, **SANS)
        b.part("ellipsoid", (0.11 * f, 0.07 * f, 0.06 * f), (cx, cy - 0.015 * f, zf - 0.002 * f), R,
               C("n_oeil_coeur"), name="Oeil_coeur", **NEON, **SANS)
        b.point_lumineux((cx * 0.9, cy - 0.04 * f, zf - 0.16 * f), lumiere(L_YEUX, 60, 5), name="Lueur_oeil")
        yeux.append((round(cx, 2), round(cy, 2), round(zf, 2)))
        # fissures brûlantes qui partent du bord de l'orbite : front (au-dessus de l'arcade) et tempe
        for (pts, lw) in (([(0.30, 0.695), (0.36, 0.725), (0.335, 0.76), (0.40, 0.79)], 0.026),
                          ([(0.425, 0.42), (0.45, 0.47), (0.43, 0.52), (0.48, 0.58)], 0.024)):
            q = [np.array([sx * u * f, v * f, zf - 0.018 * f - 0.4 * j]) for j, (u, v) in enumerate(pts)]
            for qa, qb in zip(q, q[1:]):
                b.bloc_entre(qa, qb, lw * f, 0.02 * f, shade(C("n_oeil_halo"), 0.8), haut=(0, 0, -1),
                             name="Fissure", **NEON, **SANS)
    # fissure du milieu du front, depuis la pointe du V des arcades
    q = [np.array([u * f, v * f, zf - 0.018 * f - 0.4 * j]) for j, (u, v) in enumerate(((0.0, 0.69), (0.025, 0.735),
                                                                                       (-0.01, 0.78)))]
    for qa, qb in zip(q, q[1:]):
        b.bloc_entre(qa, qb, 0.024 * f, 0.02 * f, shade(C("n_oeil_halo"), 0.8), haut=(0, 0, -1), name="Fissure",
                     **NEON, **SANS)
    # --- nez : cœur renversé (deux lobes en bas, pointe en haut), Neon orange plus sombre que les yeux
    yn = 0.336 * f
    for sx in (-1, 1):
        b.ball((sx * 0.033 * f, yn, zf - 0.016 * f), 0.037 * f, C("n_oeil_bord"), name="Nez", **NEON, **SANS)
        b.wedge((min(0, sx * 0.068 * f), yn, zf - 0.032 * f), (max(0, sx * 0.068 * f), yn + 0.11 * f, zf - 0.012 * f),
                C("n_oeil_bord"), down="+x" if sx > 0 else "-x", name="Nez", **NEON, **SANS)
    # --- bouche-grotte : sol de pierre, paroi du fond rougeoyante (visible d'en bas), petit torii ; la lumière de
    # la bouche est juste devant les dents (elle éclaire les dents, la lèvre et l'intérieur de la grotte)
    b.box((-0.34 * f, -0.045 * f, zf - 0.03 * f), (0.34 * f, 0.0, zf + 0.12 * f), C("pierre_sombre"), studs="top",
          name="Sol_bouche")
    b.box((-0.345 * f, -0.006 * f, zf + 0.096 * f), (0.345 * f, 0.272 * f, zf + 0.112 * f), FOND_BOUCHE,
          name="Fond_bouche", **SANS)
    b.box((-0.27 * f, -0.004 * f, zf + 0.086 * f), (0.27 * f, 0.20 * f, zf + 0.104 * f), "#B4461A",
          name="Lueur_bouche", **NEON, **SANS)
    b.part("ellipsoid", (0.42 * f, 0.22 * f, 0.03 * f), (0, 0.08 * f, zf + 0.082 * f), None, "#E8702A",
           name="Foyer_bouche", **NEON, **SANS)
    for sx in (-1, 1):                     # voûte : coins hauts arrondis (bouche en dôme)
        b.wedge_under((sx * 0.27 * f, 0.19 * f, zf + 0.006 * f), (sx * 0.338 * f, 0.269 * f, zb - 0.01 * f), cr,
                      down="-x" if sx > 0 else "+x", name="Voute", **SANS)
    b.point_lumineux((0, 0.15 * f, zf - 0.10 * f), lumiere(L_BOUCHE, 60, 4.5), name="Lueur_bouche")
    _torii(b, 0.0, zf + 0.050 * f, H=0.215 * f, y0=0.0)
    # --- dents : 11 « pierres tombales » sur un arc (racine arrondie en haut, tranchant plat en bas), espacées
    # pour que la lueur rouge passe entre elles
    n = 11
    for i in range(n):
        u = (i - (n - 1) / 2) / ((n - 1) / 2)
        x = u * 0.30 * f
        w = 0.047 * f * (1 - 0.18 * abs(u))
        hh = 0.105 * f * (1 - 0.30 * abs(u))
        ytop = 0.312 * f + 0.02 * f * abs(u)
        zt = zf - 0.045 * f + 0.022 * f * u * u
        b.box((x - w / 2, ytop - hh, zt), (x + w / 2, ytop - w / 2, zt + 0.04 * f), C("dent"), name="Dent", **SANS)
        b.cyl((x, ytop - w / 2, zt + 0.02 * f), w / 2, 0.038 * f, C("dent"), axis="z", name="Dent", **SANS)
    # --- calotte : dôme de 7 gradins (profil de sphère), studs sur les marches, bosses à demi enfoncées
    R0, H0, y0 = 0.58 * f, 0.40 * f, 0.765 * f
    zc = zf + 0.012 * f + R0
    m = 7
    for k in range(m):
        h0, h1 = H0 * k / m, H0 * (k + 1) / m
        r = max(0.17 * f, R0 * math.sqrt(max(0.0, 1 - (h0 / H0) ** 2)) * (1 - 0.015 * k))
        col = (cs, shade(cs, 1.22), cr, shade(cs, 1.1))[k % 4]
        b.cyl((0, y0 + (h0 + h1) / 2, zc), r, h1 - h0 + 0.004 * f * (k % 2), col, studs="top", name="Calotte")
    bosses = [(-0.30, 0.86), (0.33, 0.88), (-0.05, 0.96), (0.18, 0.99), (-0.24, 1.02), (0.02, 1.12), (0.30, 1.06),
              (-0.42, 0.95), (0.45, 0.93)]
    for j, (bx, by) in enumerate(bosses):
        hy = (by * f - y0) / H0
        rr = R0 * math.sqrt(max(0.05, 1 - min(1.0, hy) ** 2))
        bz = zc - math.sqrt(max(0.0, rr ** 2 - (bx * f) ** 2)) + 0.03 * f
        b.ball((bx * f, by * f, bz), (0.065 + 0.03 * rng.random()) * f, shade(cs, 0.95 + 0.25 * (j % 3) / 2),
               name="Bosse", **SANS)
    # rochers contre la mâchoire (raccord du crâne au plateau, comme sur les références)
    for sx in (-1, 1):
        for k, (dx, hh, dz, yaw) in enumerate(((0.52, 0.20, 0.07, 18), (0.64, 0.13, 0.12, -25))):
            b.part("block", (0.15 * f, hh * f, 0.16 * f), (sx * dx * f, hh * f / 2 - 0.02 * f, zf + dz * f),
                   rot_y(sx * yaw) @ rot_z(-sx * 6), C("ile_pic") if k == 0 else C("ile_roche"), studs=("Top",),
                   name="Rocher")
    return yeux


def _torii(b, cx, cz, H, y0=0.0):
    """Petit torii rouge (piliers, nuki, kasagi noir à bouts relevés), poinçon nu, sans plaque. 10 pièces."""
    S = H / 1.75
    r = 0.08 * S + 0.15
    for sx in (-1, 1):
        b.cyl((cx + sx * S / 2, y0 + 0.2 + (H * 0.86 - 0.2) / 2, cz), r, H * 0.86 - 0.2, C("laque_rouge"),
              name="Torii", **SANS)
        b.cyl((cx + sx * S / 2, y0 + 0.4, cz), r * 1.3, 0.8, C("noir_kasagi"), name="Torii", **SANS)
    b.boxc((cx, y0 + H * 0.70, cz), (S * 1.5, 0.09 * H, 1.4 * r), C("laque_rouge"), name="Torii", **SANS)
    b.boxc((cx, y0 + H * 0.88, cz), (S * 1.7, 0.07 * H, 2.0 * r), C("laque_rouge"), name="Torii", **SANS)
    L = S * 2.1
    for sx in (-1, 1):
        b.bloc_entre((cx, y0 + H * 0.95, cz), (cx + sx * L / 2, y0 + H * 1.0, cz), 2.6 * r, 0.08 * H,
                     C("noir_kasagi"), name="Torii", **SANS)


# ---------------------------------------------------------------------------------------------------------------
# A2 Cornes : croissants noirs lisses (segments + boules aux joints sur une courbe de Bézier), pointe effilée
# ---------------------------------------------------------------------------------------------------------------
def _cornes(b, F, segments=16):
    f = F
    for sx in (-1, 1):
        P0 = (sx * 0.48 * f, 0.58 * f, 0.05 * f)
        P1 = (sx * 1.25 * f, 0.48 * f, -0.05 * f)
        P2 = (sx * 1.54 * f, 1.30 * f, -0.12 * f)
        P3 = (sx * 1.12 * f, 1.555 * f, -0.18 * f)
        prev = None
        for k in range(segments + 1):
            t = k / segments
            p = _bezier(P0, P1, P2, P3, t)
            r = 0.185 * f * (1 - t) ** 0.95 + 0.014 * f
            col = C("corne_base") if k < 3 else (shade(C("corne"), 1.15) if k == 3 else C("corne"))
            if prev is not None:
                b.cyl_entre(prev[0], p, (prev[1] + r) / 2, col, name="Corne", **SANS)
            if 0 < k < segments:
                b.ball(tuple(p), r, col, name="Corne", **SANS)
            prev = (p, r)
        # pointe effilée
        d = prev[0] - _bezier(P0, P1, P2, P3, 1 - 1 / segments)
        d = d / np.linalg.norm(d)
        tip = prev[0] + d * 0.05 * f
        b.part("ellipsoid", (0.11 * f, 2 * prev[1], 2 * prev[1]), tuple((prev[0] + tip) / 2),
               _repere(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)),
               C("corne"), name="Corne_pointe", **SANS)


# ---------------------------------------------------------------------------------------------------------------
# A3 Plateau et falaise striée ; A4 racine en cône inversé ; A5 rangées de lampions
# ---------------------------------------------------------------------------------------------------------------
def _recul(x, F):
    """Recul du front de la falaise derrière le plan du visage (sous le menton : 2 studs)."""
    ax = abs(x) / F
    return 2.0 if ax < 0.40 else 12.0 + 14.0 * ax * ax


def _chochin(b, x, y, z, r=3.0, h=7.0, lum=None):
    """Lampion vu de loin : chapeau sombre accroché au rebord + corps Neon. 2 pièces, 1 Neon."""
    b.cyl((x, y - 0.35, z), r * 0.62, 0.7, CHAPEAU, name="Chapeau", **SANS)
    b.cyl((x, y - 0.7 - h / 2, z), r, h, C("n_lanterne"), name="Lampion", **NEON, **SANS, lumiere=lum)


def _falaise(b, F, rng):
    f = F
    zf = -0.30 * f
    W = 1.55 * f
    R, Rp, Rc = C("ile_roche"), C("ile_pic"), C("ile_claire")
    # plateau (dessus à studs) : dalle centrale + extrémités tournées (contour arrondi vu d'en haut) ; le front du
    # plateau reste derrière celui des colonnes de la falaise
    b.box((-1.32 * f, -0.31 * f, zf + 0.27 * f), (1.32 * f, -0.012 * f, 0.72 * f), R, studs="top", name="Plateau")
    for sx in (-1, 1):
        b.part("block", (0.40 * f, 0.29 * f, 0.56 * f), (sx * 1.24 * f, -0.17 * f, 0.36 * f), rot_y(sx * 24),
               shade(R, 0.94), studs=("Top",), name="Plateau")
    # falaise des côtés : colonnes plaquées sur les bouts tournés du plateau (stries vues de 3/4)
    for sx in (-1, 1):
        with b.at((sx * 1.24 * f, 0, 0.36 * f), yaw=sx * 24):
            zz = -0.272 * f
            j = 0
            while zz < 0.265 * f:
                dz = rng.uniform(0.09, 0.14) * f
                z1 = min(zz + dz, 0.272 * f)
                ep = rng.uniform(0.025, 0.05) * f
                top = -0.02 * f + rng.uniform(-0.03, 0.015) * f
                bot = -0.34 * f - rng.uniform(0, 0.07) * f
                b.box((sx * (0.19 + 0.003 * (j % 2)) * f, bot, zz), (sx * (0.20 * f + ep), top, z1),
                      (Rp, R, shade(Rp, 1.14))[j % 3],
                      studs="top", name="Falaise_cote")
                zz, j = z1, j + 1
    # falaise : colonnes de largeurs et de reculs inégaux, plusieurs teintes, bas déchiquetés, gouttes
    x = -W
    i = 0
    bas = {}
    while x < W - 1:
        w = rng.uniform(0.12, 0.21) * f
        x1 = min(x + w, W)
        if W - x1 < 0.05 * f:
            x1 = W
        xm = (x + x1) / 2
        chin = abs(xm) < 0.40 * f
        front = zf + _recul(xm, f) + (0.4 * (i % 2) if chin else rng.uniform(-3.0, 3.0))
        if chin:
            top, col = -0.03 * f, (C("crane_sommet") if i % 2 else shade(C("crane_sommet"), 1.15))
        else:
            top = -0.012 * f + rng.uniform(-0.045, 0.03) * f
            col = (R, Rp, shade(Rp, 1.14), R, shade(R, 0.9))[i % 5]
        bot = -0.33 * f - rng.uniform(0.0, 0.09) * f - 0.01 * (i % 3)
        b.box((x, bot, front), (x1, top - 0.004 * (i % 3), zf + 0.33 * f + rng.uniform(0, 0.05) * f), col,
              studs="top", name="Falaise")
        bas[i] = (x, x1, bot, front)
        if not chin:
            # strates : corniches en saillie à hauteurs décalées (couches de roche, échelle), dessus clair à studs
            for yl in ([rng.uniform(-0.17, -0.12)] + ([rng.uniform(-0.27, -0.23)] if i % 2 == 0 else [])):
                b.box((x + 0.4, yl * f, front - rng.uniform(1.4, 2.4)), (x1 - 0.4, yl * f + 0.024 * f, front + 4.0),
                      shade(Rc, 0.82 + 0.06 * (i % 3)), studs="top", name="Strate")
        if i % 2 == 1 and not chin:
            dw = (x1 - x) * rng.uniform(0.5, 0.8)
            dh = rng.uniform(0.05, 0.11) * f
            xa = x + rng.uniform(0, (x1 - x) - dw)
            b.wedge_under((xa, bot - dh, front + 2), (xa + dw, bot + 0.01 * f, front + 0.12 * f), shade(col, 0.9),
                          down="-x" if i % 4 == 1 else "+x", name="Goutte")
        x, i = x1, i + 1
    return bas


def _racine(b, F, rng, bas_falaise):
    f = F
    zf = -0.30 * f
    Rd, Rc, R, Rp = C("ile_dessous"), C("ile_claire"), C("ile_roche"), C("ile_pic")
    # gradins : (haut, bas, demi-largeur, recul de l'avant derrière le visage, arrière) ; chaque gradin plus étroit
    # et plus en retrait que celui du dessus (cône inversé), bouts tournés vers l'arrière
    gradins = [(-0.31, -0.50, 1.48, 0.14, 0.66), (-0.49, -0.66, 1.22, 0.18, 0.56),
               (-0.65, -0.78, 0.92, 0.22, 0.44), (-0.77, -0.87, 0.58, 0.27, 0.34),
               (-0.86, -0.925, 0.30, 0.31, 0.24)]
    fronts = []
    for k, (yt, yb, hw, av, ar) in enumerate(gradins):
        yt, yb, hw = yt * f, yb * f, hw * f
        z0, z1 = zf + av * f, ar * f
        nxt = gradins[k + 1][2] * f if k + 1 < len(gradins) else hw * 0.45
        col = shade(Rd, 1.22) if k % 2 == 0 else shade(R, 0.86)
        hi = nxt + 0.03 * f
        b.box((-hi, yb, z0), (hi, yt + 0.003 * f * k, z1), col, name="Gradin")
        # pans du cône inversé (coins retournés), tournés vers l'arrière au bout de l'île
        for sx in (-1, 1):
            with b.at((sx * (hi - 0.01 * f), 0, z0), yaw=-sx * (14 if k < 2 else 8)):
                b.wedge_under((0, yb + 0.02 * f, 0.02 * f), (sx * (hw - hi), yt - 0.002 * f, z1 - z0 - 0.06 * f),
                              shade(col, 1.06), down="+x" if sx > 0 else "-x", name="Pan")
        # facettes en façade : blocs tournés, bas qui débordent (bord déchiqueté)
        nf = (11, 9, 7, 5, 3)[k]
        for j in range(nf):
            u = (j + 0.5) / nf * 2 - 1
            fx = u * hi * 0.90
            fw = rng.uniform(0.15, 0.24) * f
            fh = (yt - yb) * rng.uniform(0.75, 1.0)
            yc = yt - fh / 2 - rng.uniform(0.03, 0.06) * f
            yc = max(yc, -0.92 * f + 0.05 * fw + fh / 2)          # bas tourné au-dessus du plancher des 9°
            b.part("block", (fw, fh, 0.08 * f), (fx, yc, z0 + 0.025 * f - rng.uniform(0, 0.015) * f),
                   rot_y(rng.uniform(-18, 18)) @ rot_z(rng.uniform(-5, 5)), (R, Rp, shade(Rd, 1.25))[j % 3],
                   name="Facette")
            b.wedge_under((fx - fw * 0.3, max(-0.925 * f, yc - fh / 2 - rng.uniform(0.04, 0.08) * f), z0 - 0.012 * f),
                          (fx + fw * 0.3, yc - fh / 2 + 0.01 * f, z0 + 0.045 * f), shade(Rd, 1.18),
                          down="-x" if j % 2 else "+x", name="Goutte")
        # biseau clair le long du bord avant (liseré de lune et de ruban)
        # (gradins 1 et 2, en 3 tronçons de hauteurs inégales : un liseré brisé, pas une étagère)
        if k < 2:
            cuts = [-hi * 0.98, -hi * 0.98 + 2 * hi * 0.98 * rng.uniform(0.28, 0.38),
                    -hi * 0.98 + 2 * hi * 0.98 * rng.uniform(0.62, 0.72), hi * 0.98]
            for j in range(3):
                dy = (0.0, -0.012, 0.006)[(j + k) % 3] * f
                b.wedge((cuts[j] + 0.6 * (j > 0), yt - 0.06 * f + dy, z0 - 0.07 * f - 0.5 * j),
                        (cuts[j + 1] - 0.6 * (j < 2), yt + 0.002 * f + dy, z0 + 0.004 * f),
                        shade(LISERE, 0.85), down="-z", name="Biseau", **NEON, **SANS)
        fronts.append((yt, yb, hw, z0, hi, z1, (14 if k < 2 else 8)))
    # stalactites : chacune pend du dessous réel à son x (fond plat d'un gradin ou pan incliné de son bout)
    def dessous(x):
        ax, best = abs(x), None
        for (yt, yb, hw, z0, hi, z1, yaw) in fronts:
            if ax <= hi:
                y, zc = yb, z0 + 0.06 * f
            elif ax <= hw:
                u = (ax - hi) / (hw - hi)
                y = yb + 0.02 * f + u * (yt - yb - 0.02 * f)
                zc = z0 + 0.06 * f + (ax - hi) * math.tan(math.radians(yaw))
            else:
                continue
            if best is None or y < best[0]:
                best = (y, zc)
        return best
    stal = [(-0.30, 0.07, 0.05), (-0.10, 0.075, 0.045), (0.08, 0.07, 0.05), (0.27, 0.065, 0.04),
            (-0.62, 0.15, 0.045), (0.58, 0.16, 0.045), (-0.74, 0.11, 0.035), (0.76, 0.10, 0.04),
            (-0.86, 0.22, 0.04), (0.88, 0.20, 0.04), (-0.98, 0.32, 0.055), (0.95, 0.34, 0.055),
            (-1.12, 0.26, 0.045), (1.10, 0.28, 0.045), (-1.225, 0.30, 0.04), (1.20, 0.27, 0.04),
            (-1.30, 0.20, 0.04), (1.28, 0.22, 0.04), (-1.40, 0.14, 0.035), (1.40, 0.13, 0.035),
            (-0.45, 0.09, 0.04), (0.46, 0.08, 0.04)]
    for j, (sxp, lg, ww) in enumerate(stal):
        xs = sxp * f
        yb, zc = dessous(xs)
        lg = min(lg, (yb + 0.94 * f) / f)
        b.box((xs - ww * f, yb - lg * f * 0.55, zc - ww * f), (xs + ww * f, yb + 0.015 * f, zc + ww * f * 0.9),
              shade(Rd, 1.05), name="Stalactite")
        b.box((xs - ww * f * 0.45, yb - lg * f, zc - ww * f * 0.45),
              (xs + ww * f * 0.45, yb - lg * f * 0.55 + 0.01 * f, zc + ww * f * 0.45), shade(Rd, 1.2), name="Stalactite")
    # A5 rangées de lampions sous les rebords (falaise, gradins 1 et 2)
    rangs = [(4, 0.62, None), (3, 0.52, 0), (3, 0.36, 1)]
    for (nl, pas, kk) in rangs:
        for j in range(nl):
            xl = (j - (nl - 1) / 2) * pas * f
            if kk is None:
                col = next(v for v in bas_falaise.values() if v[0] <= xl <= v[1])
                yl, zl = col[2], min(col[3] + 0.05 * f, fronts[0][3] - 5.0)
            else:
                yt, yb, hw, z0 = fronts[kk][:4]
                yl, zl = yb, z0 + 5.0
            _chochin(b, xl, yl, zl)
    return fronts


# ---------------------------------------------------------------------------------------------------------------
# A3 épaules : crêtes basses devant, flèches hautes derrière les cornes ; A6 pagodes aux fenêtres allumées
# ---------------------------------------------------------------------------------------------------------------
def _fleche(b, x, z, y0, h, w, rng, couleurs, incl, etages=1):
    """Flèche rocheuse penchée : un ou deux blocs (le second plus étroit, décalé) + pointe en deux pans
    dissymétriques (silhouette aiguë contre le ciel, roche plutôt que cristal)."""
    yaw = rng.uniform(-30, 30)
    R = rot_z(incl) @ rot_y(yaw)
    base = np.array([x, y0, z])
    hs = [h] if etages == 1 else [h * 0.55, h * 0.45]
    ws = [w] if etages == 1 else [w, w * rng.uniform(0.6, 0.72)]
    off = 0.0
    for e, (he, we) in enumerate(zip(hs, ws)):
        dx = 0.0 if e == 0 else rng.uniform(-0.15, 0.15) * w
        ctr = base + R @ np.array([dx, off + he / 2, 0])
        b.part("block", (we, he + (0.02 * w if e == 0 else 0), we * 0.85), tuple(ctr), R,
               couleurs[0] if e == 0 else shade(couleurs[0], 1.1), studs=("Top",), name="Fleche")
        off += he
        top = base + R @ np.array([dx, off, 0])
        w_top = we
    hp = w_top * rng.uniform(1.0, 1.6)
    dec = rng.uniform(-0.25, 0.25) * w_top
    for sgn in (-1, 1):
        larg = w_top / 2 + sgn * dec
        ctr = top + R @ np.array([sgn * (w_top / 2 - larg / 2), hp / 2 - (0.012 if sgn > 0 else 0.01) * w_top, 0])
        b.part("wedge", (w_top * 0.85 * (0.95 if sgn > 0 else 0.97), hp, larg), tuple(ctr), R @ rot_y(-90 * sgn),
               couleurs[1] if sgn > 0 else shade(couleurs[0], 1.08), name="Fleche_pointe", **SANS)


def _epaules(b, F, rng):
    f = F
    zf = -0.30 * f
    R, Rp, Rc = C("ile_roche"), C("ile_pic"), C("ile_claire")
    for sx in (-1, 1):
        # rempart : grosses masses rocheuses qui font la base des épaules (lisible comme une masse, pas des piquets)
        for k, (xa, xb, hh, dz, yaw) in enumerate(((0.60, 0.98, 0.30, 0.10, 8), (0.95, 1.28, 0.22, 0.16, -10),
                                                   (1.22, 1.52, 0.13, 0.24, 14))):
            b.part("block", ((xb - xa) * f, hh * f + 0.03 * f, 0.36 * f),
                   (sx * (xa + xb) / 2 * f, hh * f / 2 - 0.015 * f, zf + _recul(sx * xb * f, f) + dz * f + 0.15 * f),
                   rot_y(sx * yaw) @ rot_z(-sx * 3), (R, Rp, R)[k], studs=("Top",), name="Rempart")
        # rangée avant : crêtes trapues et déchiquetées sous le bras de la corne
        # (3 crêtes larges par côté, hauteurs décroissantes vers l'extérieur : une masse, pas une palissade)
        for k, (xk, hk, wk) in enumerate(((0.76, 0.30, 0.24), (1.02, 0.22, 0.27), (1.30, 0.15, 0.22))):
            x = sx * (xk + rng.uniform(-0.02, 0.02)) * f
            h = (hk + rng.uniform(-0.02, 0.03)) * f
            z = zf + _recul(x, f) + 9 + rng.uniform(0, 8)
            _fleche(b, x, z, -0.03 * f, h, wk * f, rng, (Rp if k % 2 else R, Rc), -sx * rng.uniform(3, 10),
                    etages=2 if k == 0 else 1)
        # rangée arrière : pitons hauts à deux étages, vus dans le creux des cornes
        for k in range(4):
            x = sx * (0.68 + 0.20 * k + rng.uniform(-0.03, 0.03)) * f
            h = (0.74 - 0.09 * k + rng.uniform(-0.05, 0.05)) * f
            z = (0.13 + 0.06 * k) * f + rng.uniform(0, 0.06) * f
            _fleche(b, x, z, -0.03 * f, h, rng.uniform(0.13, 0.18) * f, rng, (R if k % 2 else Rp, Rc),
                    -sx * rng.uniform(4, 12), etages=2)


def _toit_loin(b, x0, x1, z0, z1, y, h, *, releve=0.32, tuile="tuile"):
    """Toit en croupe vu de loin (R1-far de STYLE.md) : jupe en 4 coins à studs, 2 pans raides, cœur, faîtage,
    rive claire à bouts relevés sur l'avant, 2 cornes d'ivoire à l'avant. 15 pièces."""
    W, D = x1 - x0, z1 - z0
    a = min(W, D) * 0.24
    h1, h2 = h * 0.45, h * 0.55
    xi0, xi1, zi0, zi1 = x0 + a, x1 - a, z0 + a, z1 - a
    t, tc = C(tuile), C("tuile_claire")
    b.wedge((x0, y, z0), (x1, y + h1, zi0), t, down="-z", studs="top", name="Jupe")
    b.wedge((x0, y, zi1), (x1, y + h1, z1), t, down="+z", studs="top", name="Jupe")
    b.wedge((x0, y, zi0), (xi0, y + h1, zi1), tc, down="-x", studs="top", name="Jupe")
    b.wedge((xi1, y, zi0), (x1, y + h1, zi1), tc, down="+x", studs="top", name="Jupe")
    ya = y + h1
    zm = (zi0 + zi1) / 2
    b.wedge((xi0 - 0.3, ya, zi0), (xi1 + 0.3, ya + h2, zm), tc, down="-z", studs="top", name="Pan")
    b.wedge((xi0 - 0.3, ya, zm), (xi1 + 0.3, ya + h2, zi1), tc, down="+z", studs="top", name="Pan")
    b.box((xi0 + 0.05, y + 0.02, zi0 + 0.05), (xi1 - 0.05, ya + 0.03, zi1 - 0.05), shade(t, 0.8), name="Coeur")
    b.box((xi0 - 0.9, ya + h2 - 0.7, zm - 0.7), (xi1 + 0.9, ya + h2 + 0.6, zm + 0.7), C("faitage"), studs="top",
          name="Faitage")
    k = W * 0.2
    dy = h * releve
    pts = [(x0 - 0.4, dy), (x0 + k, 0.0), (x1 - k, 0.0), (x1 + 0.4, dy)]
    for i in range(3):
        (ua, ya_), (ub, yb_) = pts[i], pts[i + 1]
        e = 0.3 if i == 1 else 0.0
        b.bloc_entre((ua - e, y + ya_ + 0.15, z0 - 0.2), (ub + e, y + yb_ + 0.15, z0 - 0.2), 0.7 + 0.08 * i,
                     0.8 + 0.04 * (i % 2), C("rive"), haut=(0, 0, -1), name="Rive", **SANS)
    for (cx, sxc) in ((x0 - 0.4, -1), (x1 + 0.4, 1)):
        p0 = np.array([cx, y + dy + 0.4, z0 - 0.2])
        p1 = p0 + np.array([sxc * 0.5, 1.0, -0.15]) * max(1.6, h * 0.42)
        b.cyl_entre(p0, p1, max(0.3, h * 0.07), C("ivoire"), name="Corne_toit", **SANS)
    return ya + h2 + 0.6


def _salle(b, cx, cz, y0, w):
    """Salle basse du plateau (sanctuaire vu d'en haut) : soubassement, corps laqué, bande de fenêtres allumées
    vers l'avant, toit R1-far violet. ≈ 20 pièces, 1 Neon."""
    d = w * 0.62
    h = w * 0.32
    b.box((cx - w / 2 - 1.5, y0 - 2, cz - d / 2 - 1.5), (cx + w / 2 + 1.5, y0 + 2.0, cz + d / 2 + 1.5),
          C("pierre_sombre"), studs="top", name="Soubassement")
    b.box((cx - w / 2, y0 + 2.0, cz - d / 2), (cx + w / 2, y0 + 2.0 + h, cz + d / 2), C("bois_sombre"), name="Corps")
    b.box((cx - w * 0.40, y0 + 2.0 + h * 0.22, cz - d / 2 - 0.4), (cx + w * 0.40, y0 + 2.0 + h * 0.78, cz - d / 2),
          C("n_shoji"), name="Fenetre", **NEON, **SANS)
    a = w * 0.12
    _toit_loin(b, cx - w / 2 - a, cx + w / 2 + a, cz - d / 2 - a, cz + d / 2 + a, y0 + 2.0 + h, w * 0.30)


def _pagode(b, cx, cz, y0, H, base, lum=None):
    """Pagode à cinq toits pour l'île (vue à 1 200 studs) : socle, corps laqués à fenêtre allumée de 6 × 10 au
    moins tournée vers l'avant (-Z), consoles, toits R1-far, flèche à neuf anneaux et joyau. ≈ 110 pièces."""
    b.box((cx - base * 0.85, y0 - 3, cz - base * 0.85), (cx + base * 0.85, y0 + 3.0, cz + base * 0.85),
          C("pierre_sombre"), studs="top", name="Soubassement")
    yb = y0 + 3.0
    corps = base
    toit = base * 2.05
    hs = 0.72 * H / 5
    for i in range(5):
        h_e = hs * (1.0 - 0.05 * i)
        hc = max(12.0, h_e * 0.60)
        b.boxc((cx, yb + hc / 2, cz), (corps, hc, corps), C("laque_rouge") if i % 2 == 0 else C("bois_sombre"),
               name="Corps")
        fw, fh = max(7.0, corps * 0.56), max(10.0, hc * 0.76)
        b.boxc((cx, yb + hc * 0.52, cz - corps / 2 - 0.15), (fw, min(fh, hc - 1.0), 0.6), C("n_shoji"),
               name="Fenetre", **NEON, **SANS, lumiere=lum if i == 1 else None)
        b.boxc((cx, yb + hc + 0.6, cz), (corps + 2.0, 1.2, corps + 2.0), C("bois_sombre"), name="Consoles")
        yt = yb + hc + 1.2
        t = toit / 2
        _toit_loin(b, cx - t, cx + t, cz - t, cz + t, yt, h_e * 0.42)
        yb = yt + h_e * 0.42 * 0.45 + 0.3
        corps *= 0.86
        toit *= 0.88
    sp = 0.27 * H
    b.cyl((cx, yb + 2.0, cz), corps * 0.32, 4.0, C("bois_sombre"), name="Fleche")
    b.cone_etage((cx, yb + 4.0, cz), 2.6, 1.0, sp * 0.78, [C("or"), shade(C("or"), 0.65)], etages=9, profil="bas",
                 name="Sorin", **SANS)
    b.ball((cx, yb + 4.0 + sp * 0.78 + 1.4, cz), 1.9, C("or"), name="Joyau", **SANS)
    return yb + 4.0 + sp * 0.78 + 3.3


# ---------------------------------------------------------------------------------------------------------------
# A7 Rubans-flammes : hélices partielles elliptiques, bande verticale qui enfle, langues inclinées vers l'arrière,
# liseré de cœur sur les arcs avant, bouts en crochet
# ---------------------------------------------------------------------------------------------------------------
def _ruban(b, F, *, cz, Rx, Rz, y0, y1, a0, tours, larg, inclin=0.0, pas=70.0, ep=6.4, phase=0.0, crochet=1.0,
           onde=0.0, vagues=2.5, dos=0.72, nc=2, cles=None, coeur=True):
    """Ruban-flamme : hélice partielle elliptique (centre (0, z = cz), rayons Rx, Rz), de y0 à y1, à partir de
    l'angle a0 (0 = +X, 90 = avant) sur `tours` tours (ou selon `cles` = [(t, y), …], raccords en cosinus).
    Bande verticale (face large vers l'extérieur) qui enfle et
    s'effile, langue de flamme sur le bord haut de chaque segment, pointe rejetée vers l'arrière ; arcs arrière plus
    sombres (profondeur) ; bouts en crochet relevé. Arcs arrière en lavande mate (SmoothPlastic, sans Neon). Renvoie le nombre de pièces."""
    f = F
    c = np.array([0.0, (y0 + y1) / 2, cz])
    Rm = rot_x(inclin)
    per = math.pi * (3 * (Rx + Rz) - math.sqrt((3 * Rx + Rz) * (Rx + 3 * Rz)))     # périmètre (Ramanujan)
    m = max(6, int(round(per * tours / pas)))

    def hauteur(t):
        if not cles:
            return y0 + (y1 - y0) * t
        for (ta, ya), (tb, yb) in zip(cles, cles[1:]):
            if ta <= t <= tb:
                u = (t - ta) / (tb - ta)
                return ya + (yb - ya) * (1 - math.cos(math.pi * u)) / 2
        return cles[-1][1] if t > cles[-1][0] else cles[0][1]

    def P(t):
        a = math.radians(a0 + 360.0 * tours * t)
        y = hauteur(t) + onde * math.sin(2 * math.pi * vagues * tours * t + phase) * min(1.0, t / 0.15)
        p = np.array([Rx * math.cos(a), y, cz - Rz * math.sin(a)])
        return Rm @ (p - c) + c

    def larg_t(t):
        sw = 0.80 + 0.32 * math.sin(2 * math.pi * (2.2 * t) + phase) + 0.12 * math.sin(2 * math.pi * 5.3 * t)
        bout = max(0.0, min(1.0, t / 0.12, (1 - t) / 0.12))
        return larg * sw * (0.35 + 0.65 * bout)

    pts = [P(k / m) for k in range(m + 1)]
    n = 0
    vif, sombre, clair = C("n_ruban"), RUBAN_DOS, C("n_ruban_coeur")
    MAT = {True: {"material": "SmoothPlastic"}, False: NEON}       # arcs arrière : lavande mate, sans Neon
    for k in range(m):
        p0, p1 = pts[k], pts[k + 1]
        tm = (k + 0.5) / m
        d = p1 - p0
        L = float(np.linalg.norm(d))
        d = d / L
        mid = (p0 + p1) / 2
        out = np.array([mid[0] - c[0], 0.0, mid[2] - c[2]])
        out = out / np.linalg.norm(out)
        hb = larg_t(tm)
        arriere = (mid[2] - cz) > 0.25 * Rz
        col = sombre if arriere else vif
        # bande : largeur verticale hb, épaisseur radiale ep (face large tournée vers l'extérieur)
        b.bloc_entre(p0 - d * 1.5, p1 + d * 1.5, hb, ep + 0.12 * (k % 2), col, haut=out, name="Ruban", **MAT[arriere],
                     **SANS)
        n += 1
        up = np.cross(d, out)
        up = up / np.linalg.norm(up)
        if up[1] < 0:
            up = -up
        # liseré de cœur (arcs avant) : bande étroite plus claire, en avant de la bande, dans sa moitié haute
        if not arriere and coeur:
            dc = up * hb * 0.16 + out * (ep / 2 + 0.35)      # en avant de la bande : jamais coplanaire
            b.bloc_entre(p0 + dc, p1 + dc, hb * 0.26, 0.6, clair, haut=out, name="Ruban_coeur", **NEON, **SANS)
            n += 1
        # langue de flamme : dent longue et basse dans le plan de la bande, pointe haute à l'arrière (le bord haut
        # devient une suite de flammèches couchées) ; un segment sur deux devant, un sur quatre derrière
        if k % 2 == (0 if arriere else 1) or (arriere and k % 4 != 1):
            continue
        ht = hb * (0.50 + 0.40 * ((k * 7) % 5) / 4)
        lt = L * (1.00 + 0.40 * ((k * 3) % 4) / 3)
        Rw = np.column_stack([np.cross(up, -d), up, -d])
        centre = mid + up * (hb * 0.42 + ht / 2) - d * L * 0.12
        b.part("wedge", (ep + 0.3, ht, lt), tuple(centre), Rw, sombre if arriere else vif, name="Langue",
               **MAT[arriere], **SANS)
        n += 1
    # crochets aux deux bouts : la bande s'enroule vers le haut dans son plan et s'effile
    for bout in (0, 1):
        if crochet <= 0:
            break
        if bout == 0:
            p, d = pts[0], pts[0] - pts[1]
        else:
            p, d = pts[-1], pts[-1] - pts[-2]
        d = d / np.linalg.norm(d)
        out = np.array([p[0] - c[0], 0.0, p[2] - c[2]])
        out = out / np.linalg.norm(out)
        up = np.cross(d, out)
        up = up / np.linalg.norm(up)
        if up[1] < 0:
            up = -up
        hb = larg_t(0.0 if bout == 0 else 1.0)
        seg = pas * 0.42 * crochet
        arriere = (p[2] - cz) > 0.25 * Rz
        for j in range(nc):
            ang = math.radians(50 * (j + 1))
            dj = math.cos(ang) * d + math.sin(ang) * up
            q = p + dj * seg
            b.bloc_entre(p - dj * 1.2, q, hb * (1.0 - 0.25 * j), ep + 0.2 * j,
                         sombre if arriere else (vif if j < 2 else clair), haut=out, name="Crochet", **MAT[arriere],
                         **SANS)
            n += 1
            p = q
            seg *= 0.8
    return n


# ---------------------------------------------------------------------------------------------------------------
# A8 (variante 1) : katana planté sur l'épaule est, deux éclairs épais
# ---------------------------------------------------------------------------------------------------------------
def _katana_plante(b, F, rng):
    """Katana géant planté pointe en bas dans l'épaule est (gauche de -X local), poignée en haut et vers
    l'extérieur, incliné à 62°. Lame ≥ 0,10 F de large, fil Neon froid sur le tranchant."""
    f = F
    entree = np.array([-0.86 * f, 0.03 * f, -0.12 * f])     # point d'entrée dans la roche
    d = np.array([-math.cos(math.radians(62)), math.sin(math.radians(62)), -0.05])
    d = d / np.linalg.norm(d)                                 # de la pointe (enfoncée) vers la poignée
    L = 1.82 * f
    lame = 0.72 * L
    larg, ep = 0.14 * f, 0.0364 * f
    dos = np.cross(np.array([0, 0, -1.0]), d)
    dos = dos / np.linalg.norm(dos)
    if dos[0] > 0:                                            # le dos regarde l'extérieur (-X)
        dos = -dos
    pointe = entree - d * 0.168 * f                            # pointe enfoncée dans la roche
    garde = entree + d * (lame - 0.168 * f)
    pm = pointe + d * lame * 0.5 + dos * lame * 0.025        # légère courbure (sori) vers le dos
    b.bloc_entre(pointe, pm + d * 0.6, larg * 0.97, ep, C("acier"), haut=(0, 0, -1), name="Lame", **SANS)
    b.bloc_entre(pm, garde, larg, ep * 1.02, C("acier"), haut=(0, 0, -1), name="Lame", **SANS)
    tr = -dos
    b.bloc_entre(pointe + tr * larg * 0.38 + d * 8, pm + tr * larg * 0.38 + d * 0.3, larg * 0.2, ep + 0.8, "#B8C4EC",
                 haut=(0, 0, -1), name="Fil", **NEON, **SANS)
    b.bloc_entre(pm + tr * larg * 0.38, garde + tr * larg * 0.38 - d * 1.5, larg * 0.2, ep + 0.8, "#B8C4EC",
                 haut=(0, 0, -1), name="Fil", **NEON, **SANS)
    # habaki + garde (tsuba) dorée en fleur à 4 lobes (vue de chant depuis l'apparition : un disque suffit)
    b.cyl_entre(garde - d * 3.0, garde, larg * 0.36, C("or"), name="Habaki", **SANS)
    b.cyl_entre(garde, garde + d * 0.0308 * f, 0.119 * f, C("or"), name="Tsuba", **SANS)
    for j, a in enumerate((45, 135)):
        v = math.cos(math.radians(a)) * dos + math.sin(math.radians(a)) * np.array([0, 0, 1.0])
        q0 = garde + v * 0.042 * f + d * (0.3 + 0.4 * j)
        b.cyl_entre(q0, q0 + d * 0.0238 * f, 0.07 * f, shade(C("or"), 0.9), name="Tsuba", **SANS)
    g0 = garde + d * 0.0308 * f
    g1 = g0 + d * 0.22 * L
    b.cyl_entre(g0, g1, 0.0588 * f, C("poignee"), name="Tsuka", **SANS)
    for j in range(3):
        q = g0 + d * (0.22 * L) * (0.22 + 0.28 * j)
        b.cyl_entre(q - d * 2.2, q + d * 2.2, 0.0644 * f, "#5A5236", name="Tsuka_bande", **SANS)
    b.ball(tuple(g1 + d * 0.028 * f), 0.07 * f, C("or"), name="Kashira", **SANS)
    # éclats de roche autour du point d'entrée
    for j, (dx, dz, s) in enumerate(((-0.05, -0.03, 0.09), (0.06, 0.02, 0.07), (-0.01, 0.06, 0.08))):
        b.part("block", (s * f, s * f * 0.7, s * f), entree + np.array([dx * f, -0.014 * f, dz * f]),
               rot_y(25 * j + 10) @ rot_z(12 - 9 * j), C("ile_pic") if j % 2 else C("ile_roche"), studs=("Top",),
               name="Eclat")


def _eclair(b, pts, coeur, halos, effile=0.0):
    """Éclair : cœur Neon épais en blocs droits à coudes (s'effile de `effile` vers le bas), halo translucide
    2,6 × plus large sur les `halos` premiers segments."""
    n = 0
    m = len(pts) - 1
    for i in range(m):
        p, q = np.asarray(pts[i], float), np.asarray(pts[i + 1], float)
        w = coeur * (1.0 - effile * i / max(1, m - 1))
        dd = (q - p) / np.linalg.norm(q - p)
        b.bloc_entre(p - dd * 0.5 * w * (i > 0), q, w, w * 0.8 + 0.3 * (i % 2), C("n_eclair"), haut=(0, 0, -1),
                     name="Eclair", **NEON, **SANS)
        n += 1
        if i < halos:
            b.bloc_entre(p - dd * 1.5, q + dd * 1.5, w * 2.6, w * 2.0 + 0.4 * (i % 2), C("n_eclair_halo"),
                         haut=(0, 0, -1), name="Eclair_halo", transparency=0.62, **NEON, **SANS)
            n += 1
    return n


def _eclairs(b, F):
    """Un grand éclair à coudes courts qui descend du ciel le long du flanc est (hors des rubans, jamais devant le
    visage), deux branches ; halo sur le haut du tronc et de la première branche (5 transparentes)."""
    f = F
    z = -0.10 * f
    tronc = [(-2.02, 2.32), (-2.16, 2.06), (-2.07, 1.84), (-2.28, 1.56), (-2.19, 1.30), (-2.38, 1.02),
             (-2.27, 0.74), (-2.43, 0.44), (-2.34, 0.16), (-2.45, -0.14)]
    br1 = [(-2.19, 1.30), (-2.04, 1.10), (-2.11, 0.92), (-1.99, 0.72)]
    br2 = [(-2.38, 1.02), (-2.52, 0.86), (-2.47, 0.68)]
    _eclair(b, [(x * f, y * f, z) for x, y in tronc], 11.0, 3, effile=0.4)
    _eclair(b, [(x * f, y * f, z - 4) for x, y in br1], 9.0, 2, effile=0.3)
    _eclair(b, [(x * f, y * f, z + 4) for x, y in br2], 8.0, 0, effile=0.3)


def _ombrelle(b, F, cx, cz, y0, lum=None):
    """Ombrelle rouge géante (réf. 3) : mât, cône peu profond de 14 coins laqués (studs dessus), dessous sombre
    éclairé par une lumière (lueur rouge des lampions), bouton crème, 12 lampions aux bouts des baleines.
    ≈ 44 pièces, 12 Neon, 1 lumière."""
    f = F
    r = 0.35 * f
    hmat = 0.86 * f
    b.cyl((cx, y0 + hmat / 2, cz), 2.4, hmat, C("bois_sombre"), name="Mat", **SANS)
    yc = y0 + hmat
    hc = 0.11 * f
    n = 14
    for k in range(n):
        a = 360.0 * k / n
        w = 2 * r * math.sin(math.pi / n) * (1.08 + 0.012 * (k % 2))
        R = rot_y(a)
        ctr = np.array([0.0, yc - hc / 2 + 0.03 * k, 0.0]) + R @ np.array([0, 0, -r / 2])
        b.part("wedge", (w, hc, r), (cx + ctr[0], ctr[1], cz + ctr[2]), R, C("laque_rouge") if k % 2 == 0 else
               shade(C("laque_rouge"), 0.86), studs=("Top",), name="Toile")
    b.cyl((cx, yc - hc - 0.3, cz), r * 0.93, 0.6, C("laque_rouge_ombre"), name="Dessous", **SANS)
    b.ball((cx, yc + 1.5, cz), 3.4, C("papier"), name="Bouton", **SANS)
    if lum:
        b.point_lumineux((cx, yc - hc - 9.0, cz), lum, name="Lueur_ombrelle")
    for k in range(12):
        a = math.radians(360.0 * k / 12 + 7)
        x, z = cx + math.cos(a) * r * 0.96, cz + math.sin(a) * r * 0.96
        _chochin(b, x, yc - hc - 0.2, z, r=2.6, h=6.0)


# ---------------------------------------------------------------------------------------------------------------
# Fonction publique
# ---------------------------------------------------------------------------------------------------------------
def ile_onigashima(b, variant=0, F=170.0, **params):
    """Île du ciel au crâne cornu (STYLE.md § 4.A). Origine = niveau de la bouche sur l'axe du visage ; le visage
    regarde -Z local ; tout est proportionnel à F. Variantes : 0 = A1-A7, 1 = 0 + katana et éclairs (A8),
    2 = 0 avec l'ombrelle géante à la place de la pagode ouest (+X local). Paramètre facultatif : graine (23).

    Enveloppe (F = 170) : corps |x| ≤ 1,58 F, de -0,94 F (gouttes et stalactites) à 1,62 F (pointes des cornes),
    z de -0,46 F à 0,87 F ; rubans |x| ≤ 1,93 F, de -1,0 F à 2,0 F, z ≥ -1,02 F ; éclair (v1) de x = -1,94 F à
    -2,54 F, de y = -0,15 F à 2,37 F. Tout point est à 9° ou plus au-dessus de l'horizon vu de l'œil d'apparition ;
    aucun ruban ne passe devant le visage vu de l'apparition ou de l'esplanade. 5 lumières : deux lueurs d'yeux et
    la lueur de la bouche (posées juste devant le visage pour l'éclairer), une fenêtre par pagode (v2 : fenêtre est
    + dessous de l'ombrelle).

    Renvoie {"emprise", "hauteur", "bas", "haut", "plan_visage_z", "yeux", "pieces", "neon", "lumieres",
    "transparentes"} (repère local de l'île)."""
    f = float(F)
    rng = np.random.default_rng(int(params.get("graine", 23)))
    n0 = len(b.parts)
    zf = -0.30 * f
    with b.group("Ile_Crane"):
        yeux = _crane(b, f, rng)
    with b.group("Cornes"):
        _cornes(b, f)
    with b.group("Falaise"):
        bas = _falaise(b, f, rng)
    with b.group("Racine"):
        _racine(b, f, rng, bas)
    with b.group("Epaules"):
        _epaules(b, f, rng)
    with b.group("Pagodes"):
        for sx in (-1, 1):
            if variant == 2 and sx > 0:
                continue
            _pagode(b, sx * 1.40 * f, 0.16 * f, -0.012 * f, H=(0.98 if sx > 0 else 0.90) * f, base=0.13 * f,
                    lum=lumiere(L_FENETRE, 40, 2.5))
    with b.group("Plateau"):
        for sx, xh, zh, w in ((-1, 0.78, 0.50, 0.20), (1, 0.70, 0.46, 0.17)):
            _salle(b, sx * xh * f, zh * f, -0.012 * f, w * f)
    if variant == 2:
        with b.group("Ombrelle"):
            _ombrelle(b, f, 1.46 * f, 0.08 * f, -0.012 * f, lum=lumiere(L_LANTERNE, 40, 2.5))
    with b.group("Rubans"):
        # bas : descend de l'arrière (haut, au-dessus de la ligne des 9° vue de l'apparition) vers un seul passage
        # devant, en biais sur les gradins (jamais devant le visage), ondulé
        _ruban(b, f, cz=0.18 * f, Rx=1.80 * f, Rz=0.72 * f, y0=-0.40 * f, y1=-0.84 * f, a0=200, tours=0.89,
               larg=0.30 * f, phase=0.3, onde=0.03 * f, vagues=2.2, pas=100.0, coeur=False,
               cles=[(0.0, -0.42 * f), (0.45, -0.68 * f), (0.78, -0.915 * f), (1.0, -0.88 * f)])
        # écharpe : passe derrière la tête, revient devant les deux épaules (bouts à |x| ≥ 0,80 F, hors du visage)
        _ruban(b, f, cz=0.22 * f, Rx=1.45 * f, Rz=0.78 * f, y0=0.16 * f, y1=0.36 * f, a0=134, tours=0.756,
               larg=0.23 * f, phase=2.6, onde=0.035 * f, vagues=2.0, dos=0.80, pas=95.0, nc=2, coeur=False)
        # ceinture : enroule le corps rocheux sous le plateau, ne revient devant qu'aux deux bouts (|x| ≥ 1,3 F)
        _ruban(b, f, cz=0.20 * f, Rx=1.72 * f, Rz=0.74 * f, y0=-0.13 * f, y1=-0.25 * f, a0=142, tours=0.715,
               larg=0.22 * f, phase=1.1, onde=0.03 * f, vagues=2.0, dos=0.80, pas=100.0, nc=2, coeur=False)
        # haut : arc de flamme au-dessus des pointes des cornes
        _ruban(b, f, cz=0.20 * f, Rx=1.92 * f, Rz=1.20 * f, y0=1.32 * f, y1=1.58 * f, a0=340, tours=0.70,
               larg=0.28 * f, inclin=-4.0, phase=1.9, onde=0.04 * f, vagues=2.0, pas=100.0)
    if variant == 1:
        with b.group("Katana"):
            _katana_plante(b, f, rng)
        with b.group("Eclairs"):
            _eclairs(b, f)
    mes = b.parts[n0:]
    for p in mes:
        p.collide = False
    # bornes dans le repère local de l'île
    Rw, tw = b._R[-1], b._t[-1]
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for p in mes:
        Rp = np.asarray(p.rot).reshape(3, 3)
        half = np.asarray(p.size) / 2
        for sgn in ((-1, -1, -1), (-1, -1, 1), (-1, 1, -1), (-1, 1, 1), (1, -1, -1), (1, -1, 1), (1, 1, -1), (1, 1, 1)):
            w = np.asarray(p.pos) + Rp @ (half * np.asarray(sgn))
            loc = Rw.T @ (w - tw)
            lo, hi = np.minimum(lo, loc), np.maximum(hi, loc)
    return {
        "emprise": (round(float(hi[0] - lo[0]), 1), round(float(hi[2] - lo[2]), 1)),
        "hauteur": round(float(hi[1] - lo[1]), 1),
        "bas": round(float(lo[1]), 1), "haut": round(float(hi[1]), 1),
        "plan_visage_z": round(zf, 2),
        "yeux": yeux,
        "pieces": len(mes),
        "neon": sum(1 for p in mes if p.material == "Neon"),
        "lumieres": sum(1 for p in mes if p.lumiere),
        "transparentes": sum(1 for p in mes if 0 < p.transparency < 1),
    }
