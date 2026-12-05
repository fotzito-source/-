"""Mobilier de la carte Onigashima : lanternes de pierre (tōrō), lanternes sur poteau, poteaux à lampions (chōchin),
bancs à ombrelle rouge, tonneaux de saké, clôtures, chiens-lions (komainu), renards et le petit cimetière du coin
hanté (SPECS.md § 8, STYLE.md § 4.G).

Posés par carte.py d'après `plan.MOBILIER` (trottoirs, pelouse, U du centre, esplanade, coins). Conventions : origine
au pied (centre de l'emprise, y = 0), **avant = -Z local** (assise, gueule, face des tombes), largeur le long de X
local. Détails < 2 studs : ni collision ni ombre ; socles, fûts, bancs, tonneaux, clôtures : collision. Neon
toujours `collide=False, shadow=False`. Aucun texte, aucun emblème (tonneaux, sotoba, lampions : unis).

Plafonds par appel (plan.BUDGET_FONCTION) : toro 12 / 1 Neon / 1 lumière ; lanterne_poteau 6 / 1 ; poteau_chochin
8 / 2 ; banc_parasol 22 ; tonneaux 2 + 3 n ; cloture 2 + 0,75 L ; komainu 18 ; renard 18 / 1 ; cimetiere 70 / 6 /
1 lumière. Module « mobilier » : 1 700 pièces, 120 Neon, 20 transparentes, 22 lumières. Chaque fonction renvoie
{"emprise", "hauteur", "pieces", "neon", "lumieres"}.

    python apercu.py assets.mobilier:toro --variant 1 --params '{"lumiere": true}' --res 1200x675 --samples 12
"""

from __future__ import annotations

import math

import numpy as np

from kit import a_lumiere, bornes, lumiere as kit_lumiere, rot_x, rot_y, rot_z, shade, varier
from palette import LUMIERES, c

PETIT = {"collide": False, "shadow": False}                          # détails fins
NEON = {"material": "Neon", "collide": False, "shadow": False}        # tout Neon


def _rng(b):
    """Générateur local tiré de b.rng (une seule valeur consommée par appel)."""
    return np.random.default_rng(int(b.rng.integers(0, 2 ** 31 - 1)))


def _bilan(b, n0: int, emprise, hauteur=None, **extra) -> dict:
    """Résumé de l'appel ; la hauteur est mesurée sur les pièces (dessus le plus haut, repère local)."""
    parts = b.parts[n0:]
    if parts:
        hauteur = float(bornes(parts)[1][1] - b.to_world((0.0, 0.0, 0.0))[1])
    d = {"emprise": (round(float(emprise[0]), 2), round(float(emprise[1]), 2)), "hauteur": round(float(hauteur), 2),
         "pieces": len(parts), "neon": sum(1 for p in parts if p.material == "Neon"),
         "lumieres": sum(1 for p in parts if a_lumiere(p))}
    d.update(extra)
    return d


def _lum(actif, portee: float, luminosite: float, cle: str = "lanterne"):
    """Réglage de PointLight (ou None) ; portée bornée à 4-60."""
    if not actif:
        return None
    return kit_lumiere(LUMIERES[cle], max(4.0, min(60.0, portee)), luminosite)


def _chochin(b, x, y_haut, z, r=0.6, h=1.5, corps="n_lanterne", lum=None):
    """Lampion de papier sans cordon (accroché sous une potence en y_haut) : chapeau noir, corps Neon bombé
    (ellipsoïde), culot noir. 3 pièces, 1 Neon. Renvoie le bas du culot."""
    noir = c("noir_lanterne")
    b.cyl((x, y_haut - 0.12, z), r * 0.66, 0.24, noir, name="Chapeau", **PETIT)
    b.ellipsoid((x, y_haut - 0.18 - h / 2, z), (2 * r, h + 0.12, 2 * r), c(corps), name="Chochin", lumiere=lum,
                **NEON)
    b.cyl((x, y_haut - 0.24 - h - 0.04, z), r * 0.66, 0.2, noir, name="Culot", **PETIT)
    return y_haut - 0.24 - h - 0.2


def _toit_pyramide(b, x0, x1, z0, z1, y0, y1, couleur, **kw):
    """Chapeau en bâtière de deux coins (pente vers l'avant et vers l'arrière, faîte au milieu) : 2 pièces."""
    zm = (z0 + z1) / 2
    b.wedge((x0, y0, z0), (x1, y1, zm), couleur, down="-z", studs="top", name="Kasa", **kw)
    b.wedge((x0, y0, zm), (x1, y1, z1), couleur, down="+z", studs="top", name="Kasa", **kw)


# =====================================================================================================================
# Lanternes
# =====================================================================================================================
def toro(b, variant=0, echelle=1.0, lumiere=False, **params):
    """Lanterne de pierre (tōrō). v0 Kasuga (≈ 5,6 × echelle) : socle rond à studs, fût, plateau, 4 montants, foyer
    Neon `n_papier`, chapeau large à studs + 2 coins, joyau. v1 yukimi (lanterne de neige, ≈ 4 × echelle) : 3 pieds
    écartés, plateau, foyer rond entre 3 montants, très large chapeau rond couvert de neige, joyau. v2 oki-dōrō
    (petite lanterne de sol ≤ 2,5 × echelle). Lumière sur le foyer si `lumiere` (`lanterne`, portée 16 × echelle,
    luminosité 1,3). ≤ 12 pièces, 1 Neon."""
    n0 = len(b.parts)
    k = float(echelle)
    v = variant % 3
    ps = c("pierre")
    pd = shade(ps, 0.82)
    # tōrō allumé : le foyer Neon porte la PointLight (portée 26, luminosité 1,2 par défaut ; `portee` et
    # `luminosite` en paramètres pour la régler pose par pose)
    lum = _lum(lumiere, float(params.get("portee", 26.0)), float(params.get("luminosite", 1.2)))
    if v == 0:
        b.cyl((0, 0.3 * k, 0), 1.1 * k, 0.6 * k, pd, studs="top", name="Socle")
        b.cyl((0, 1.45 * k, 0), 0.42 * k, 1.7 * k, ps, name="Fut")
        b.boxc((0, 2.5 * k, 0), (2.0 * k, 0.4 * k, 2.0 * k), pd, studs="top", name="Plateau")
        yb, hf = 2.7 * k, 1.3 * k
        for dx, dz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            b.boxc((dx * 0.62 * k, yb + hf / 2, dz * 0.62 * k), (0.3 * k, hf, 0.3 * k), ps, name="Montant", **PETIT)
        b.boxc((0, yb + hf / 2, 0), (0.98 * k, hf * 0.96, 0.98 * k), c("n_papier"), name="Foyer", lumiere=lum,
               **NEON)
        yr = yb + hf
        b.boxc((0, yr + 0.175 * k, 0), (2.6 * k, 0.35 * k, 2.6 * k), pd, studs="top", name="Kasa")
        _toit_pyramide(b, -1.2 * k, 1.2 * k, -1.2 * k, 1.2 * k, yr + 0.35 * k, yr + 1.0 * k, ps, **PETIT)
        b.ball((0, yr + 1.22 * k, 0), 0.32 * k, ps, name="Hoju", **PETIT)
        return _bilan(b, n0, (2.6 * k, 2.6 * k), yr + 1.54 * k)
    if v == 1:
        yp = 1.5 * k
        for i in range(3):
            a = math.radians(90 + 120 * i)
            ca, sa = math.cos(a), -math.sin(a)
            b.cyl_entre((1.35 * k * ca, -0.1 * k, 1.35 * k * sa), (0.55 * k * ca, yp + 0.1 * k, 0.55 * k * sa),
                        0.2 * k, pd, name="Pied", **PETIT)
        b.cyl((0, yp + 0.15 * k, 0), 0.85 * k, 0.3 * k, pd, studs="top", name="Plateau")
        yf = yp + 0.3 * k
        hf = 0.9 * k
        b.cyl((0, yf + hf / 2, 0), 0.6 * k, hf, c("n_papier"), name="Foyer", lumiere=lum, **NEON)
        for i in range(3):
            a = math.radians(30 + 120 * i)
            x, z = 0.64 * k * math.cos(a), -0.64 * k * math.sin(a)
            b.cyl((x, yf + hf / 2, z), 0.12 * k, hf + 0.08 * k, ps, name="Montant", **PETIT)
        yc = yf + hf
        b.cyl((0, yc + 0.175 * k, 0), 2.2 * k, 0.35 * k, pd, studs="top", name="Kasa")
        b.cyl((0, yc + 0.35 * k + 0.15 * k, 0), 2.04 * k, 0.3 * k, c("neige"), studs="top", name="Neige")
        b.ellipsoid((0, yc + 0.65 * k, 0), (2.7 * k, 0.9 * k, 2.7 * k), c("neige"), name="Neige", **PETIT)
        b.ball((0, yc + 1.12 * k, 0), 0.26 * k, ps, name="Hoju", **PETIT)
        return _bilan(b, n0, (4.4 * k, 4.4 * k))
    # v2 : oki-dōrō, petite lanterne de sol
    b.boxc((0, 0.15 * k, 0), (1.2 * k, 0.3 * k, 1.2 * k), pd, studs="top", name="Socle")
    hf = 0.8 * k
    for dx, dz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        b.boxc((dx * 0.42 * k, 0.3 * k + hf / 2, dz * 0.42 * k), (0.18 * k, hf, 0.18 * k), ps, name="Montant",
               **PETIT)
    b.boxc((0, 0.3 * k + hf / 2, 0), (0.72 * k, hf * 0.96, 0.72 * k), c("n_papier"), name="Foyer", lumiere=lum,
           **NEON)
    yr = 0.3 * k + hf
    b.boxc((0, yr + 0.125 * k, 0), (1.5 * k, 0.25 * k, 1.5 * k), pd, studs="top", name="Kasa", **PETIT)
    _toit_pyramide(b, -0.68 * k, 0.68 * k, -0.68 * k, 0.68 * k, yr + 0.25 * k, yr + 0.7 * k, ps, **PETIT)
    b.ball((0, yr + 0.84 * k, 0), 0.18 * k, ps, name="Hoju", **PETIT)
    return _bilan(b, n0, (1.5 * k, 1.5 * k), yr + 1.02 * k)


def lanterne_poteau(b, variant=0, hauteur=9.0, **params):
    """Lanterne sur poteau du trottoir extérieur (remplace les lampadaires) : socle de pierre à studs, poteau sombre,
    bague noire, lanterne en œuf Neon `n_doree` (r 0,9, h 2,6), chapeau noir et bouton. 6 pièces, 1 Neon, sans
    lumière. Hauteur `hauteur` (9)."""
    n0 = len(b.parts)
    H = float(hauteur)
    noir = c("noir_lanterne")
    yl = H - 3.2                                     # bas de la lanterne
    b.cyl((0, 0.3, 0), 0.6, 0.6, c("pierre_sombre"), studs="top", name="Socle")
    b.cyl((0, (0.6 + yl) / 2, 0), 0.2, yl - 0.6 + 0.05, c("bois_sombre"), name="Poteau")
    b.cyl((0, yl + 0.12, 0), 0.5, 0.24, noir, name="Bague", **PETIT)
    b.ellipsoid((0, yl + 0.24 + 1.3, 0), (1.8, 2.6, 1.8), c("n_doree"), name="Lanterne", **NEON)
    b.cyl((0, yl + 2.84 - 0.05 + 0.13, 0), 0.72, 0.26, noir, name="Chapeau", **PETIT)
    b.ball((0, H - 0.15, 0), 0.17, noir, name="Bouton", **PETIT)
    return _bilan(b, n0, (1.8, 1.8), H + 0.02)


def poteau_chochin(b, variant=0, hauteur=8.0, **params):
    """Poteau sombre à potence et lampions (chōchin unis, Neon `n_lanterne`) : v0 un lampion sous une potence vers
    l'avant (-Z local), socle de pierre ; v1 deux lampions sous une traverse en T (le long de X local). Sans
    lumière. Hauteur `hauteur` (8). ≤ 8 pièces, ≤ 2 Neon."""
    n0 = len(b.parts)
    H = float(hauteur)
    bs = c("bois_sombre")
    v = variant % 2
    if v == 0:
        b.cyl((0, 0.25, 0), 0.5, 0.5, c("pierre_sombre"), studs="top", name="Socle")
        b.boxc((0, (0.5 + H) / 2, 0), (0.36, H - 0.5 + 0.04, 0.36), bs, name="Poteau")
        b.box((-0.14, H - 0.62, -1.75), (0.14, H - 0.36, 0.0), bs, name="Potence", **PETIT)
        b.boxc((0, H + 0.1, 0), (0.56, 0.2, 0.56), c("noir_kasagi"), studs="top", name="Chapeau", **PETIT)
        _chochin(b, 0.0, H - 0.62, -1.45, r=0.8, h=1.95)
        return _bilan(b, n0, (1.6, 2.8))
    b.boxc((0, H / 2, 0), (0.36, H, 0.36), bs, name="Poteau")
    b.box((-1.7, H - 0.62, -0.14), (1.7, H - 0.36, 0.14), bs, name="Traverse", **PETIT)
    for sx in (-1, 1):
        _chochin(b, sx * 1.4, H - 0.62, 0.0, r=0.7, h=1.75)
    return _bilan(b, n0, (4.2, 1.4))


# =====================================================================================================================
# Bancs, tonneaux, clôtures
# =====================================================================================================================
def banc_parasol(b, variant=0, parasol=True, **params):
    """Banc de maison de thé (5 × 2, assise à 1,5) : 4 pieds et traverse sombres, plateau de bois, drap rouge
    `laque_rouge` à studs qui retombe devant. v0 (et `parasol`) : ombrelle rouge nodate-gasa Ø 7 (8 coins à studs
    en pyramide, dessous sombre, mât incliné planté derrière le banc, bouton), sans collision. v1 : sans ombrelle.
    ≤ 22 pièces."""
    n0 = len(b.parts)
    bs, bo = c("bois_sombre"), c("bois")
    rouge = c("laque_rouge")
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.boxc((sx * 2.15, 0.55, sz * 0.7), (0.3, 1.1, 0.3), bs, name="Pied", **PETIT)
    b.box((-2.15, 0.35, -0.75), (2.15, 0.55, -0.65), bs, name="Traverse", **PETIT)
    b.box((-2.5, 1.1, -1.0), (2.5, 1.38, 1.0), bo, name="Assise")
    b.box((-2.3, 1.38, -1.1), (2.3, 1.5, 0.9), rouge, studs="top", name="Drap")
    b.box((-2.3, 0.82, -1.2), (2.3, 1.5, -1.1), rouge, name="Drap", **PETIT)
    h = 1.5
    if variant % 2 == 0 and parasol:
        R, ym, montee, incl = 3.3, 5.75, 1.35, 13.0
        with b.at((0, 0, 1.55), rot=rot_x(-incl)):
            b.cyl((0, (ym + montee + 0.1) / 2, 0), 0.12, ym + montee + 0.1, bs, name="Mat", **PETIT)
            b.cyl((0, ym - 0.05, 0), 3.0, 0.1, c("laque_rouge_ombre"), name="Ombrelle", **PETIT)
            w = 2 * R * math.tan(math.radians(22.5)) + 0.02
            for i in range(8):
                a = math.radians(45 * i + 22.5)
                dx, dz = math.cos(a), -math.sin(a)
                yaw = math.degrees(math.atan2(-dx, -dz))
                y0 = ym + 0.02 * i
                b.part("wedge", (w, montee, R), (dx * R / 2, y0 + montee / 2, dz * R / 2), rot_y(yaw), rouge,
                       studs="top", name="Ombrelle", **PETIT)
            b.ball((0, ym + montee + 0.12, 0), 0.24, c("noir_kasagi"), name="Bouton", **PETIT)
            b.cyl((0, ym - 0.35, 0), 0.22, 0.5, c("noir_kasagi"), name="Rokuro", **PETIT)
        h = (ym + montee + 0.36) * math.cos(math.radians(incl)) + 0.3
    return _bilan(b, n0, (5.0, 2.4) if h <= 2 else (7.3, 7.3))


def _tonneau(b, rng, x, y, z, r=0.75, hh=1.4, couche=False, rang=0):
    """Tonneau de saké (komodaru) uni : corps `bois_clair` varié, cercle de corde sombre, dessus `papier` (ou face avant
    si couché, axe Z local). 3 pièces."""
    corps = varier(c("bois_clair"), rng, 0.03)
    if not couche:
        b.cyl((x, y + hh / 2, z), r, hh, corps, name="Tonneau")
        b.cyl((x, y + hh * (0.56 + 0.05 * (rang % 3)), z), r + 0.05, 0.22, c("noir_kasagi"), name="Corde", **PETIT)
        b.cyl((x, y + hh + 0.05, z), r - 0.08, 0.1, c("papier"), studs="top", name="Couvercle", **PETIT)
        return y + hh + 0.1
    b.cyl((x, y, z), r, hh, corps, axis="z", name="Tonneau")
    b.cyl((x, y, z + hh * (0.04 + 0.06 * (rang % 3))), r + 0.05, 0.22, c("noir_kasagi"), axis="z", name="Corde",
          **PETIT)
    b.cyl((x, y, z - hh / 2 - 0.05), r - 0.08, 0.1, c("papier"), axis="z", name="Couvercle", **PETIT)
    return y + r


def tonneaux(b, variant=0, n=4, **params):
    """Tonneaux de saké empilés, unis (aucune inscription) : v0 pyramide sur un bât de bois, v1 groupe debout au sol
    avec un couvercle de planches et une louche, v2 couchés sur un berceau (fonds `papier` vers l'avant). Emprise
    ≤ 4 × 4, hauteur ≤ 4. 2 + 3 n pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 3
    n = max(1, min(4, int(n)))
    r, hh = 0.75, 1.4
    htop = 0.0
    if v == 2:
        # berceau, puis couchés : 2 en bas, 1 au-dessus ; au-delà de 3, debout à côté
        b.box((-1.7, 0.0, -0.75), (1.7, 0.35, 0.75), c("bois_sombre"), studs="top", name="Berceau")
        yb = 0.35 + r
        pos = [(-0.78, yb), (0.78, yb), (0.0, yb + math.sqrt((2 * r) ** 2 - 0.78 ** 2))][:n]
        for i, (x, y) in enumerate(pos):
            htop = max(htop, _tonneau(b, rng, x, y, 0.0, r, hh, couche=True, rang=i))
        reste = n - len(pos)
        for i in range(reste):
            htop = max(htop, _tonneau(b, rng, -1.2 + 0.8 * i, 0.0, 1.4, 0.55, 1.1))
        b.boxc((1.35, 0.5, -1.25), (0.6, 0.3, 0.6), c("bois"), name="Masu", **PETIT)
        return _bilan(b, n0, (3.5, 3.6))
    if v == 0:
        b.box((-1.75, 0.0, -1.6), (1.75, 0.3, 1.6), c("bois_sombre"), studs="top", name="Bat")
        y0 = 0.3
        bas = {1: [(0, 0)], 2: [(-0.8, 0), (0.8, 0)], 3: [(-0.8, 0.0), (0.8, 0.0)],
               4: [(-0.8, -0.45), (0.8, -0.45), (0.0, 0.9)], 5: [(-0.8, -0.8), (0.8, -0.8), (-0.8, 0.8), (0.8, 0.8)],
               6: [(-0.8, -0.8), (0.8, -0.8), (-0.8, 0.8), (0.8, 0.8)]}[n]
        haut = {1: [], 2: [], 3: [(0.0, 0.0)], 4: [(0.0, 0.0)], 5: [(0.0, 0.0)], 6: [(0.0, -0.4), (0.0, 0.45)]}[n]
        ytop = y0
        for i, (x, z) in enumerate(bas):
            ytop = _tonneau(b, rng, x, y0, z, r, hh, rang=i)
        htop = ytop
        for (x, z) in haut:
            htop = _tonneau(b, rng, x, ytop, z, r * 0.95, hh * 0.95, rang=2)
        b.boxc((1.25, ytop + 0.25, -1.1), (0.5, 0.5, 0.5), c("bois"), name="Masu", **PETIT) if n >= 3 else \
            b.boxc((0, y0 + 0.25, -1.2), (0.5, 0.5, 0.5), c("bois"), name="Masu", **PETIT)
        return _bilan(b, n0, (3.5, 3.3))
    # v1 : debout au sol, en grappe
    places = ([(-0.8, -0.7), (0.8, -0.7), (0.0, 0.75)] if n <= 3 else
              [(-0.85, -0.78), (0.85, -0.78), (-0.78, 0.85), (0.88, 0.82)])[:n]
    for i, (x, z) in enumerate(places):
        hi = hh * (1.0 if i % 2 == 0 else 0.86)
        htop = max(htop, _tonneau(b, rng, x, 0.0, z, r * (1.0 if i % 2 == 0 else 0.9), hi, rang=i))
    x0, z0 = places[0]
    b.boxc((x0, hh + 0.16, z0), (1.6, 0.12, 1.1), c("bois"), yaw=12, studs="top", name="Planche", **PETIT)
    b.cyl_entre((x0 + 0.2, hh + 0.24, z0 - 0.1), (x0 + 1.3, hh + 0.75, z0 - 0.4), 0.08, c("bois_sombre"),
                name="Louche", **PETIT)
    return _bilan(b, n0, (3.4, 3.4), max(htop, hh + 0.8))


def cloture(b, variant=0, longueur=16.0, **params):
    """Clôture le long de X local, ≤ 3 de haut, emprise `longueur` × 0,6. v0 palissade de bambou (yotsume-gaki) :
    poteaux tous les 4, 3 lisses, une canne au milieu de chaque travée. v1 garde-corps laqué rouge : poteaux tous les
    4, 2 lisses, chapeaux en oignon (giboshi) `or` assombri. ≤ 2 + 0,75 L pièces."""
    n0 = len(b.parts)
    L = max(2.0, float(longueur))
    nb = max(1, int(round(L / 4.0)))
    xs = np.linspace(-L / 2 + 0.25, L / 2 - 0.25, nb + 1)
    if variant % 2 == 1:
        rouge = c("laque_rouge")
        hp = 2.6
        for x in xs:
            b.boxc((x, hp / 2, 0), (0.5, hp, 0.5), rouge, studs="top", name="Poteau")
            b.ball((x, hp + 0.18, 0), 0.25, shade(c("or"), 0.8), name="Giboshi", **PETIT)
        for y, ep in ((2.0, 0.3), (1.0, 0.24)):
            b.box((-L / 2 + 0.3, y - ep / 2, -0.17), (L / 2 - 0.3, y + ep / 2, 0.17), rouge, studs="top",
                  name="Lisse")
        return _bilan(b, n0, (L, 0.6), hp + 0.5)
    vert, clair = c("bambou"), c("bambou_clair")
    hp = 2.6
    for x in xs:
        b.cyl((x, hp / 2, 0), 0.24, hp, shade(c("bois"), 0.9), studs="top", name="Poteau")
    for y in (0.7, 1.45, 2.2):
        b.cyl_entre((-L / 2 + 0.2, y, -0.12), (L / 2 - 0.2, y, -0.12), 0.12, vert, name="Lisse")
    for i in range(nb):
        x = (xs[i] + xs[i + 1]) / 2
        b.cyl((x, 1.25, 0.05), 0.13, 2.4, clair, name="Canne", **PETIT)
    return _bilan(b, n0, (L, 0.6), hp)


# =====================================================================================================================
# Gardiens : chien-lion (komainu) et renard
# =====================================================================================================================
def komainu(b, variant=0, echelle=1.0, **params):
    """Chien-lion de pierre (komainu) assis sur un piédestal à 2 gradins, grosse tête à yeux dorés, crinière en blocs
    (disque rond derrière la tête, trois boucles en boules sur le crâne), queue en flamme. v0 gueule ouverte (« a », intérieur rouge
    sombre), v1 gueule fermée (« un ») : une paire = v0 + v1.
    Emprise ≈ 3 × 4, hauteur ≈ 5 × echelle. ≤ 18 pièces. Gardien générique."""
    n0 = len(b.parts)
    k = float(echelle)
    v = variant % 2
    ps = c("pierre")
    pc = shade(ps, 0.88)
    socle = c("pierre_sombre")

    def bx(cx, cy, cz, sx, sy, sz, col, rot=None, **kw):
        if rot is None:
            return b.boxc((cx * k, cy * k, cz * k), (sx * k, sy * k, sz * k), col, **kw)
        return b.part("block", (sx * k, sy * k, sz * k), (cx * k, cy * k, cz * k), rot, col, **kw)

    bx(0, 0.3, 0, 3.0, 0.6, 4.0, socle, studs="top", name="Socle")
    bx(0, 1.05, 0.1, 2.6, 0.9, 3.5, shade(ps, 0.72), studs="top", name="Socle")
    y0 = 1.5
    bx(0, y0 + 0.7, 0.65, 2.0, 1.4, 1.8, ps, name="Corps")                         # arrière-train assis
    bx(0, y0 + 1.55, 0.0, 1.7, 2.0, 1.2, ps, rot=rot_x(-14), name="Poitrail")
    for sx in (-1, 1):
        bx(sx * 0.55, y0 + 0.85, -0.6, 0.55, 1.7, 0.62, ps, name="Patte")
    bx(0, y0 + 2.75, -0.5, 1.9, 1.4, 1.4, ps, name="Tete")
    # crinière ronde derrière la tête (disque, axe Z local) et trois boucles en boules sur le crâne et les joues
    b.cyl((0, (y0 + 2.8) * k, 0.3 * k), 1.38 * k, 0.7 * k, pc, axis="z", name="Criniere")
    for (x, y, z, r) in ((-0.9, 3.5, -0.45, 0.42), (0.9, 3.5, -0.45, 0.42), (0.0, 3.62, -0.25, 0.46)):
        b.ball((x * k, (y0 + y) * k, z * k), r * k, pc, name="Boucle", collide=False)
    yeux = c("or")
    for sx in (-1, 1):
        bx(sx * 0.45, y0 + 3.08, -1.24, 0.46, 0.32, 0.1, yeux, name="Oeil", **PETIT)
    if v == 0:
        bx(0, y0 + 2.62, -1.45, 1.2, 0.5, 0.6, ps, name="Museau")
        bx(0, y0 + 2.2, -1.32, 1.05, 0.4, 0.55, c("laque_rouge_ombre"), name="Gueule", **PETIT)
        bx(0, y0 + 1.9, -1.32, 1.1, 0.3, 0.62, ps, name="Machoire", collide=False)
    else:
        bx(0, y0 + 2.42, -1.42, 1.2, 0.86, 0.6, ps, name="Museau")
    bx(0, y0 + 1.4, 1.42, 0.8, 1.6, 0.5, pc, rot=rot_x(24), name="Queue", collide=False)
    bx(0, y0 + 2.35, 1.55, 0.62, 0.9, 0.5, pc, rot=rot_x(-22), name="Queue", **PETIT)
    return _bilan(b, n0, (3.0 * k, 4.0 * k))


def renard(b, variant=0, echelle=1.0, **params):
    """Renard blanc de sanctuaire (`ivoire`) assis sur un piédestal de pierre à 3 gradins : oreilles en coins,
    museau en coin, bavoir `laque_rouge`, queue dressée en flamme (3 blocs), yeux rouges, un petit joyau Neon
    `n_coeur` (v0 dans la gueule, v1 sous la patte). Emprise ≈ 3 × 3, hauteur ≈ 5 × echelle. ≤ 18 pièces, 1 Neon.
    Gardien générique."""
    n0 = len(b.parts)
    k = float(echelle)
    v = variant % 2
    iv = c("ivoire")
    ivs = shade(iv, 0.9)

    def bx(cx, cy, cz, sx, sy, sz, col, rot=None, **kw):
        if rot is None:
            return b.boxc((cx * k, cy * k, cz * k), (sx * k, sy * k, sz * k), col, **kw)
        return b.part("block", (sx * k, sy * k, sz * k), (cx * k, cy * k, cz * k), rot, col, **kw)

    bx(0, 0.25, 0, 3.0, 0.5, 3.0, c("pierre_sombre"), studs="top", name="Socle")
    bx(0, 0.725, 0, 2.5, 0.45, 2.5, shade(c("pierre"), 0.72), studs="top", name="Socle")
    bx(0, 1.15, 0, 2.0, 0.4, 2.0, shade(c("pierre"), 0.86), studs="top", name="Socle")
    y0 = 1.35
    bx(0, y0 + 0.5, 0.2, 1.3, 0.9, 1.3, iv, name="Corps")
    bx(0, y0 + 1.35, -0.08, 0.95, 1.7, 0.8, iv, rot=rot_x(-10), name="Poitrail")
    for sx in (-1, 1):
        bx(sx * 0.28, y0 + 0.65, -0.55, 0.28, 1.3, 0.3, iv, name="Patte", collide=False)
    bx(0, y0 + 2.42, -0.22, 1.0, 0.8, 0.95, iv, name="Tete")
    b.part("wedge", (0.56 * k, 0.5 * k, 0.86 * k), (0, (y0 + 2.25) * k, -1.1 * k), None, iv, name="Museau", **PETIT)
    for sx in (-1, 1):
        b.part("wedge", (0.34 * k, 0.5 * k, 0.3 * k), (sx * 0.3 * k, (y0 + 3.07) * k, -0.12 * k), rot_y(180), iv,
               name="Oreille", **PETIT)
        bx(sx * 0.22, y0 + 2.6, -0.73, 0.2, 0.12, 0.1, c("laque_rouge"), name="Oeil", **PETIT)
    bx(0, y0 + 1.8, -0.52, 0.9, 0.55, 0.14, c("laque_rouge"), rot=rot_x(-10), name="Bavoir", **PETIT)
    # queue dressée sur le côté (+X local) : trois blocs en flamme qui montent jusqu'à la tête
    bx(0.62, y0 + 0.75, 0.5, 0.55, 1.1, 0.6, iv, rot=rot_z(-18), name="Queue", collide=False)
    bx(0.8, y0 + 1.75, 0.45, 0.5, 1.15, 0.5, ivs, rot=rot_z(12) @ rot_x(-8), name="Queue", **PETIT)
    bx(0.66, y0 + 2.7, 0.35, 0.34, 0.9, 0.36, ivs, rot=rot_z(28), name="Queue", **PETIT)
    if v == 0:
        b.ball((0, (y0 + 2.16) * k, -1.3 * k), 0.2 * k, c("n_coeur"), name="Joyau", **NEON)
    else:
        b.ball((-0.3 * k, (y0 + 0.22) * k, -0.95 * k), 0.24 * k, c("n_coeur"), name="Joyau", **NEON)
    return _bilan(b, n0, (3.0 * k, 3.0 * k))


# =====================================================================================================================
# Coin hanté (NO) : petit cimetière
# =====================================================================================================================
def cimetiere(b, variant=0, largeur=14.0, profondeur=10.0, **params):
    """Petit cimetière du coin hanté NO (≤ 5 de haut) : terre-plein de gravier sombre à studs et bordure de pierre ;
    4 tombes de pierre empilées (dont une penchée) et une stèle à cinq éléments (gorintō) ; 4 sotoba vierges à
    sommet cranté sur un râtelier ; 3 feux follets Neon `n_onibi` (boule + flamme en coin) qui flottent, celui du
    milieu porte la lumière `onibi` (portée 20, luminosité 1,2) ; lys rouges (coins minces `laque_rouge`). Avant
    = -Z local. ≤ 70 pièces, 6 Neon, 1 lumière."""
    n0 = len(b.parts)
    rng = _rng(b)
    W, D = float(largeur), float(profondeur)
    sx, sz = W / 14.0, D / 10.0
    # Terre-plein et bordure (bas de la bordure 0,05 au-dessus du bas du terre-plein : pas de face confondue)
    b.box((-W / 2 + 0.1, 0, -D / 2 + 0.1), (W / 2 - 0.1, 0.25, D / 2 - 0.1), shade(c("gravier"), 0.7), studs="top",
          name="Terre")
    bord = c("pierre_sombre")
    b.box((-W / 2, 0.05, -D / 2), (W / 2, 0.5, -D / 2 + 0.5), bord, studs="top", name="Bordure")
    b.box((-W / 2, 0.05, D / 2 - 0.5), (W / 2, 0.5, D / 2), bord, studs="top", name="Bordure")
    for s in (-1, 1):
        b.box((s * (W / 2 - 0.25) - 0.25, 0.05, -D / 2 + 0.52), (s * (W / 2 - 0.25) + 0.25, 0.46, D / 2 - 0.52),
              bord, studs="top", name="Bordure")
    y0 = 0.25
    # Tombes empilées : (x, z, yaw, inclinaison)
    tons = (c("pierre"), shade(c("pierre"), 0.85), c("roche_claire"))
    for i, (x, z, yaw, inc) in enumerate(((-4.6, 0.6, 6, 0), (-1.7, 0.9, -8, 4), (1.3, 0.5, 4, 0), (4.6, 1.1, -14, 13))):
        with b.at((x * sx, y0, z * sz), yaw=yaw, rot=rot_z(inc) if inc else None):
            b.box((-0.8, 0, -0.65), (0.8, 0.45, 0.65), c("pierre_sombre"), studs="top", name="Tombe")
            b.box((-0.6, 0.45, -0.47), (0.6, 0.8, 0.47), tons[i % 3], studs="top", name="Tombe")
            hs = 1.5 + 0.25 * (i % 2)
            b.box((-0.36, 0.8, -0.23), (0.36, 0.8 + hs, 0.23), tons[(i + 1) % 3], studs="top", name="Stele")
    # Gorintō (cube, sphère, chapeau, croissant, joyau)
    with b.at((-3.1 * sx, y0, -1.6 * sz), yaw=20):
        p = shade(c("pierre"), 0.78)
        b.box((-0.45, 0, -0.45), (0.45, 0.9, 0.45), p, studs="top", name="Gorinto")
        b.ball((0, 1.3, 0), 0.48, p, name="Gorinto", **PETIT)
        b.box((-0.62, 1.72, -0.62), (0.62, 2.02, 0.62), p, studs="top", name="Gorinto", **PETIT)
        b.cyl((0, 2.14, 0), 0.3, 0.24, p, name="Gorinto", **PETIT)
        b.ball((0, 2.45, 0), 0.24, p, name="Gorinto", **PETIT)
    # Sotoba (planches vierges, sommet cranté : planche, col étroit, pointe en losange) sur un râtelier
    zr = (D / 2 - 1.3)
    b.box((-3.6 * sx, 2.2, zr + 0.12), (3.6 * sx, 2.45, zr + 0.32), c("bois_sombre"), name="Ratelier", **PETIT)
    for s in (-1, 1):
        b.box((s * 3.4 * sx - 0.15, 0.25, zr + 0.1), (s * 3.4 * sx + 0.15, 2.5, zr + 0.34), c("bois_sombre"),
              name="Ratelier")
    bc = c("bois_clair")
    for i, x in enumerate((-2.4, -0.9, 0.7, 2.3)):
        hs = 3.6 + 0.35 * ((i * 3) % 4) * 0.5
        inc = (-6, 3, -2, 8)[i]
        with b.at((x * sx, y0, zr), rot=rot_z(inc)):
            b.box((-0.27, 0, -0.06), (0.27, hs, 0.06), varier(bc, rng, 0.04), name="Sotoba", collide=False)
            b.box((-0.17, hs, -0.05), (0.17, hs + 0.16, 0.05), bc, name="Sotoba", **PETIT)
            b.part("block", (0.36, 0.36, 0.11), (0, hs + 0.3, 0), rot_z(45), bc, name="Sotoba", **PETIT)
    # Feux follets : boule + flamme en coin, flottants (voulu) ; le milieu porte la lumière
    for i, (x, y, z) in enumerate(((-3.6, 2.7, -0.9), (0.1, 3.55, -0.2), (3.4, 3.05, -1.2))):
        r = 0.36 + 0.06 * (i == 1)
        lum = _lum(i == 1, 20.0, 1.2, "onibi")
        b.ball((x * sx, y, z * sz), r, c("n_onibi"), name="FeuFollet", lumiere=lum, **NEON)
        b.part("wedge", (0.32, 0.95, 0.5), (x * sx, y + r + 0.3, z * sz + 0.05),
               rot_y(rng.uniform(-30, 30)) @ rot_x(-12), c("n_onibi"), name="Flamme", **NEON)
    # Lys rouges (higanbana) : tige + 2 pétales en coins croisés
    for i, (x, z) in enumerate(((-5.6, -3.4), (-4.4, -3.9), (-1.2, -3.6), (2.2, -3.8), (5.5, -3.3), (6.0, -0.6))):
        hx, hz = x * sx, z * sz
        ht = 0.75 + 0.15 * (i % 3)
        b.cyl_entre((hx, y0 - 0.05, hz), (hx, y0 + ht, hz), 0.06, c("bambou"), name="Lys", **PETIT)
        for j in range(2):
            b.part("wedge", (0.12, 0.34, 0.62), (hx, y0 + ht + 0.12 + 0.04 * j, hz),
                   rot_y(90 * j + rng.uniform(-20, 20)) @ rot_x(180), c("laque_rouge"), name="Lys", **PETIT)
    return _bilan(b, n0, (W, D))
