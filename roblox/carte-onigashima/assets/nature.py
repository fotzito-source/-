"""Nature de la carte Onigashima : cerisiers, pins enneigés, pruniers en fleurs, érables, bambous, arbres morts et
rochers (SPECS.md § 8, STYLE.md § 4.G).

Posés par carte.py d'après `plan.MOBILIER` (marges de la pelouse, écarts entre rangées, angles, trottoir extérieur,
esplanade, coin hanté NO). Conventions : origine au pied (centre de l'emprise, y = 0), avant = -Z local ; aucune
pièce hors du disque Ø 2 rayon (arbres) ou du rectangle largeur × profondeur (bambous, rochers). Feuilles, fleurs et
neige : `collide=False` ; troncs, bacs et rochers : collision. Studs seulement sur les dessus plats en Plastic
(plateaux de pin, calottes de neige, bacs, rochers), jamais sur les boules ni les ellipsoïdes. Aucun Neon, aucune
lumière (module « nature » : 1 300 pièces, 10 Neon, 10 transparentes, 0 lumière).

Plafonds par appel (plan.BUDGET_FONCTION) : sakura 20, pin 25, prunier 30, erable 14, bambou 20, arbre_mort 14,
rocher 10. Chaque fonction renvoie {"emprise", "hauteur", "pieces", "neon"}.

    python apercu.py assets.nature:pin --variant 1 --ambiance jour --res 1200x675 --samples 12
"""

from __future__ import annotations

import math

import numpy as np

from kit import bornes, rot_x, rot_y, rot_z, shade, varier
from palette import c

PETIT = {"collide": False, "shadow": False}      # détails fins : ni collision ni ombre
FEUILLE = {"collide": False}
SAKURA_HAUT = ("#FF9FCB", "#FFD0E6")              # boules du haut des cerisiers : roses vifs, lisibles de nuit
NEIGE_VIVE = "#EEF2FF"                             # neige des pins : blanc franc, lisible à 100 studs et plus                      # feuillage, fleurs, neige : sans collision (ombre gardée)


def _rng(b):
    """Générateur local tiré de b.rng (une seule valeur consommée par appel : la carte se reconstruit à l'identique)."""
    return np.random.default_rng(int(b.rng.integers(0, 2 ** 31 - 1)))


def _bilan(b, n0: int, emprise, hauteur=None, **extra) -> dict:
    """Résumé de l'appel ; la hauteur est mesurée sur les pièces (dessus le plus haut, repère local)."""
    parts = b.parts[n0:]
    if parts:
        hauteur = float(bornes(parts)[1][1] - b.to_world((0.0, 0.0, 0.0))[1])
    d = {"emprise": (round(float(emprise[0]), 2), round(float(emprise[1]), 2)), "hauteur": round(float(hauteur), 2),
         "pieces": len(parts), "neon": sum(1 for p in parts if p.material == "Neon")}
    d.update(extra)
    return d


def _pol(a_deg: float, d: float) -> tuple[float, float]:
    """Angle (0 = +X, 90 = -Z, sens trigonométrique vu de dessus) et distance → (x, z) local."""
    a = math.radians(a_deg)
    return d * math.cos(a), -d * math.sin(a)


def _le_long(chemin, y: float) -> np.ndarray:
    """Point d'une polyligne (croissante en y) à la hauteur y (interpolation linéaire, bornée)."""
    pts = [np.asarray(p, float) for p in chemin]
    if y <= pts[0][1]:
        return pts[0].copy()
    for p, q in zip(pts, pts[1:]):
        if y <= q[1]:
            t = (y - p[1]) / max(1e-6, q[1] - p[1])
            return p + (q - p) * t
    return pts[-1].copy()


# =====================================================================================================================
# Couronnes en boules (cerisier, érable)
# =====================================================================================================================
# Motifs : (angle°, distance 0-1 du centre de la couronne, niveau 0-1 du bas au haut de la couronne, rayon relatif)
_MOTIFS_SAKURA = {
    0: [(0, 0.0, 1.0, 1.0), (60, 0.42, 0.92, 0.92), (240, 0.42, 0.9, 0.9),        # coupole large en nuage
        (150, 0.62, 0.74, 0.9), (330, 0.62, 0.72, 0.9),
        (0, 1.0, 0.50, 1.0), (60, 1.0, 0.44, 0.92), (120, 1.0, 0.52, 0.96), (180, 1.0, 0.46, 1.0),
        (240, 1.0, 0.50, 0.94), (300, 1.0, 0.42, 0.98),
        (90, 0.45, 0.06, 0.86), (270, 0.45, 0.10, 0.84)],
    1: [(20, 0.3, 1.0, 1.0), (80, 0.6, 0.86, 0.9), (330, 0.6, 0.84, 0.92), (200, 0.4, 0.80, 0.88),   # penché
        (0, 1.0, 0.45, 1.0), (60, 0.95, 0.40, 0.9), (300, 0.95, 0.42, 0.92), (120, 0.8, 0.50, 0.86),
        (240, 0.8, 0.48, 0.86), (30, 0.55, 0.08, 0.84)],
    2: [(0, 0.0, 1.0, 0.9), (45, 0.5, 0.9, 0.86), (165, 0.5, 0.86, 0.88), (285, 0.5, 0.88, 0.86),  # large, plat
        (0, 1.0, 0.30, 0.86), (51, 1.0, 0.36, 0.9), (103, 1.0, 0.30, 0.86), (154, 1.0, 0.34, 0.88),
        (206, 1.0, 0.31, 0.9), (257, 1.0, 0.35, 0.86), (309, 1.0, 0.30, 0.88),
        (90, 0.4, 0.04, 0.8)],
}
# Crochet de la branche basse du cerisier v1 (deux boules sur une branche qui sort à -X)
_SAKURA_BRANCHE_BASSE = 1


def _couronne(b, rng, h, R, yb, motif, rb, couleurs, decalage=(0.0, 0.0), nom="Fleurs"):
    """Boules d'une couronne : rayon rb × facteur ; centres dans le cylindre (R - rayon) autour du décalage, du bas
    (yb + rayon) au haut (h - rayon). Couleurs (ombre, milieu, clair) selon le niveau. Renvoie les centres."""
    ox, oz = decalage
    centres = []
    for (a, d, w, f) in motif:
        r = rb * f * rng.uniform(0.95, 1.05)
        portee = max(0.0, R - r - math.hypot(ox, oz))
        dx, dz = _pol(a + rng.uniform(-8, 8), d * portee)
        y = yb + r + w * max(0.0, (h - yb - 2 * r))
        y = min(y, h - r)
        col = couleurs[2] if w >= 0.7 else (couleurs[1] if w >= 0.38 else couleurs[0])
        if len(couleurs) > 3 and w >= 0.85:          # tout en haut : le rose le plus clair (lu la nuit)
            col = couleurs[3]
        p = (ox + dx, y, oz + dz)
        b.ball(p, r, varier(col, rng, 0.03), name=nom, **FEUILLE)
        centres.append((p, r))
    return centres


def sakura(b, variant=0, hauteur=14.0, rayon=7.0, **params):
    """Cerisier en fleurs (STYLE § 4.G, `_sakura`) : tronc sombre coudé en 2 tronçons, 3 branches, couronne de
    9-12 boules en trois roses (`sakura_ombre` dessous, `sakura`, `sakura_claire` dessus), tapis de pétales au pied.
    Variantes : 0 coupole ronde, 1 penché (couronne décalée vers +X local, branche basse à -X), 2 large et plat.
    Hauteur `hauteur` (12-18), emprise Ø 2 `rayon`. ≤ 20 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 3
    h, R = float(hauteur), float(rayon)
    tr = c("tronc")
    rb = min(0.37 * R, 0.26 * h)
    yb = h * (0.38 if v != 2 else 0.44)                      # bas de la couronne
    dec = (0.2 * R, 0.0) if v == 1 else (0.0, 0.0)
    # Tronc en deux tronçons (léger coude), fourche juste sous la couronne
    rt = 0.045 * h + 0.25
    k = (0.06 * R * (1 if v != 1 else -0.5), 0.24 * h, 0.04 * R)
    f = (dec[0] * 0.6, yb - 0.05 * h, dec[1] * 0.6)
    b.cyl_entre((0, -0.3, 0), k, rt, tr, name="Tronc")
    b.cyl_entre(k, f, rt * 0.85, tr, name="Tronc")
    # Couronne
    motif = _MOTIFS_SAKURA[v]
    couleurs = (c("sakura_ombre"), c("sakura"), SAKURA_HAUT[0], SAKURA_HAUT[1])   # dessus plus vif (nuit)
    centres = _couronne(b, rng, h, R, yb, motif, rb, couleurs, dec)
    # Branches : de la fourche vers les boules basses de la couronne (on les voit sous les fleurs)
    rbr = 0.016 * h + 0.2
    hc = h - yb
    for i in range(3):
        a = 90 + 120 * i + 25 * v
        dx, dz = _pol(a, 0.5 * (R - rb))
        b.cyl_entre(f, (dec[0] + dx, yb + 0.28 * hc, dec[1] + dz), rbr, tr, name="Branche", collide=False)
    if v == 1:
        # Branche basse à -X : une branche et deux boules d'ombre (silhouette d'estampe)
        q = (-0.62 * R + 0.3 * rb, yb - 0.02 * h, 0.1 * R)
        b.cyl_entre(k, q, rbr * 0.9, tr, name="Branche", collide=False)
        rb2 = rb * 0.62
        b.ball((q[0] - 0.1 * rb2, q[1] + 0.55 * rb2, q[2]), rb2, varier(c("sakura"), rng, 0.03), name="Fleurs",
               **FEUILLE)
        b.ball((q[0] + 0.9 * rb2, q[1] + 0.25 * rb2, q[2] - 0.4 * rb2), rb2 * 0.85,
               varier(c("sakura_ombre"), rng, 0.03), name="Fleurs", **FEUILLE)
    # Tapis de pétales tombés (disque mince, sans collision)
    b.cyl((dec[0] * 0.5, 0.06, dec[1] * 0.5), 0.36 * R, 0.12, shade(c("sakura_claire"), 0.92), name="Petales",
          **PETIT)
    htop = max(p[1] + r for p, r in centres)
    return _bilan(b, n0, (2 * R, 2 * R), htop)


def erable(b, variant=0, hauteur=12.0, rayon=5.0, **params):
    """Érable d'automne (momiji) : tronc, 3 branches, 9 boules `momiji` en trois tons. Variantes 0-1 : coupole
    ronde ou large. Hauteur 11-12, emprise Ø 2 `rayon`. ≤ 14 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 2
    h, R = float(hauteur), float(rayon)
    tr = shade(c("tronc"), 0.92)
    rb = min(0.44 * R, 0.3 * h)
    yb = h * 0.42
    rt = 0.035 * h + 0.18
    f = (0.0, yb - 0.04 * h, 0.0)
    b.cyl_entre((0, -0.3, 0), f, rt, tr, name="Tronc")
    motif = ([(0, 0.0, 1.0, 1.0), (60, 0.5, 0.78, 0.9), (180, 0.5, 0.8, 0.88), (300, 0.5, 0.76, 0.9),
              (20, 1.0, 0.42, 0.9), (110, 1.0, 0.48, 0.92), (200, 1.0, 0.40, 0.9), (290, 1.0, 0.46, 0.88),
              (150, 0.4, 0.08, 0.8)] if v == 0 else
             [(0, 0.0, 1.0, 0.9), (90, 0.5, 0.8, 0.85), (270, 0.5, 0.78, 0.85),
              (0, 1.0, 0.35, 0.86), (72, 1.0, 0.4, 0.84), (144, 1.0, 0.33, 0.86), (216, 1.0, 0.38, 0.84),
              (288, 1.0, 0.36, 0.86), (40, 0.3, 0.06, 0.8)])
    couleurs = (shade(c("momiji"), 0.78), c("momiji"), shade(c("momiji"), 1.18))
    centres = _couronne(b, rng, h, R, yb, motif, rb, couleurs, nom="Feuilles")
    rbr = 0.015 * h + 0.18
    for i in range(3):
        dx, dz = _pol(30 + 120 * i, 0.45 * (R - rb))
        b.cyl_entre(f, (dx, yb + 0.25 * (h - yb), dz), rbr, tr, name="Branche", collide=False)
    htop = max(p[1] + r for p, r in centres)
    return _bilan(b, n0, (2 * R, 2 * R), htop)


# =====================================================================================================================
# Pin enneigé (matsu) : tronc en S, plateaux plats à dessous sombre, calottes de neige bosselées
# =====================================================================================================================
# (niveau 0-1 de la hauteur, angle°, distance relative au rayon, rayon relatif du plateau, bosse de neige)
_PLATEAUX_PIN = {
    0: [(0.36, 200, 0.29, 0.66, True), (0.54, 20, 0.30, 0.58, True), (0.70, 120, 0.26, 0.50, True)],
    1: [(0.34, 0, 0.38, 0.60, True), (0.50, 180, 0.24, 0.46, True), (0.65, 20, 0.36, 0.58, True)],
    2: [(0.38, 90, 0.30, 0.56, True), (0.54, 270, 0.30, 0.54, True), (0.70, 30, 0.26, 0.50, True)],
}
_SOMMET_PIN = {0: (0.0, 0.0, 0.52), 1: (0.24, 0.0, 0.44), 2: (0.0, 0.0, 0.44)}   # (x, z) relatifs, rayon relatif


def _plateau_pin(b, rng, centre, rp, dirx, dirz, neige: bool, bosse: bool, clair: bool):
    """Un plateau en coussin : dessous `pin_ombre` (ellipsoïde plus large que le plateau, qui fait la silhouette en
    nuage), dessus plat `pin` / `pin_clair` à studs, calotte `neige` à studs décalée vers l'extérieur (un liseré vert
    reste visible côté tronc et sur les flancs) et une grosse bosse de neige qui déborde et retombe du bord
    extérieur. 2 à 4 pièces."""
    x, y, z = centre
    b.ellipsoid((x, y - 0.45, z), (2.1 * rp, 2.4, 2.1 * rp), varier(c("pin_ombre"), rng, 0.03),
                name="Aiguilles", **FEUILLE)
    b.cyl((x, y, z), 0.95 * rp, 1.1, varier(c("pin_clair" if clair else "pin"), rng, 0.03), studs="top",
          name="Plateau", **FEUILLE)
    if neige:
        ex, ez = (dirx, dirz) if (dirx or dirz) else _pol(rng.uniform(0, 360), 1.0)
        ox, oz = 0.2 * rp * ex, 0.2 * rp * ez
        b.cyl((x + ox, y + 0.55 + 0.4, z + oz), 0.74 * rp, 0.8, NEIGE_VIVE, studs="top", name="Neige", **FEUILLE)
        if bosse:
            b.ellipsoid((x + 0.58 * rp * ex, y + 0.15, z + 0.58 * rp * ez), (0.95 * rp, 1.8, 0.82 * rp),
                        NEIGE_VIVE, rot=math.degrees(math.atan2(-ex, -ez)) + 90, name="Neige", **PETIT)


def pin(b, variant=0, hauteur=16.0, rayon=6.0, neige=True, **params):
    """Pin japonais (matsu) enneigé (STYLE § 4.G, réf. 3) : tronc en S de 3 `cyl_entre`, 4-5 plateaux plats en
    nuages (dessous `pin_ombre`, dessus `pin` / `pin_clair` à studs), calottes de neige à studs et bosses qui
    débordent si `neige`. Variantes : 0 étagé, 1 couché par le vent (plateaux vers +X local), 2 haut et étroit.
    Hauteur `hauteur` (13-20), emprise Ø 2 `rayon`. ≤ 25 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 3
    h, R = float(hauteur), float(rayon)
    tr = c("tronc")
    sx, sz, sf = _SOMMET_PIN[v]
    rp_top = sf * R
    y_top = h - (1.05 if neige else 0.55)
    top = (sx * R, y_top, sz * R)
    # Tronc en S (trois tronçons) jusqu'au plateau du sommet
    s = 1 if v != 1 else 0.6
    chemin = [(0.0, -0.3, 0.0), (0.13 * R * s, 0.30 * h, 0.05 * R), (-0.10 * R * s + (0.18 * R if v == 1 else 0),
                                                                    0.58 * h, -0.04 * R),
              (top[0], y_top - 0.5, top[2])]
    rt = 0.045 * h + 0.2
    for i in range(3):
        b.cyl_entre(chemin[i], chemin[i + 1], rt * (1 - 0.18 * i), tr, name="Tronc")
        if i:
            b.ball(chemin[i], rt * (1 - 0.18 * i) * 1.04, tr, name="Tronc")
    # Plateaux latéraux et leurs bras
    for i, (w, a, d, f, bosse) in enumerate(_PLATEAUX_PIN[v]):
        rp = f * R
        dx, dz = _pol(a + rng.uniform(-10, 10), d * R)
        y = w * h
        centre = (dx, y, dz)
        racine = _le_long(chemin, y - 0.9)
        b.cyl_entre(racine, (dx * 0.8, y - 0.5, dz * 0.8), 0.13 * rt + 0.18, tr, name="Branche", collide=False)
        n = math.hypot(dx, dz) or 1.0
        _plateau_pin(b, rng, centre, rp, dx / n, dz / n, bool(neige), bosse, clair=(i % 2 == 1))
    # Plateau du sommet
    _plateau_pin(b, rng, top, rp_top, 0.0, 0.0, bool(neige), v != 2, clair=True)
    return _bilan(b, n0, (2 * R, 2 * R), h)


# =====================================================================================================================
# Prunier en fleurs : branches nues tordues, disques de fleurs séparés coiffés de neige
# =====================================================================================================================
_BRANCHES_PRUNIER = {
    # trois branches en zigzag : (angle°, coude (distance, niveau), bout (distance, niveau)) en fractions de R et h
    0: [(20, (0.35, 0.62), (0.85, 0.80)), (150, (0.40, 0.58), (0.80, 0.92)), (260, (0.30, 0.70), (0.70, 0.97))],
    1: [(340, (0.45, 0.50), (0.88, 0.66)), (100, (0.30, 0.66), (0.75, 0.86)), (200, (0.40, 0.60), (0.85, 0.95))],
}


def prunier(b, variant=0, hauteur=10.0, rayon=5.0, **params):
    """Prunier en fleurs sous la neige (réf. 3) : tronc noueux en 2 tronçons, 3 branches nues en zigzag (2 tronçons
    chacune), 7 disques de fleurs séparés (`prunier`, cœur `prunier_clair`) coiffés chacun d'une petite calotte de
    neige. Variantes 0-1 : ports différents. Hauteur 10-11, emprise Ø 2 `rayon`. ≤ 30 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 2
    h, R = float(hauteur), float(rayon)
    tr = shade(c("tronc"), 0.85)
    rt = 0.06 * h + 0.22
    fourche = np.array([0.12 * R, 0.42 * h, -0.05 * R])
    coude = np.array([-0.1 * R, 0.2 * h, 0.06 * R])
    b.cyl_entre((0, -0.3, 0), coude, rt, tr, name="Tronc")
    b.cyl_entre(coude, fourche, rt * 0.85, tr, name="Tronc")
    rf = 0.26 * R + 0.42                       # rayon d'un disque de fleurs (≈ 1,7 pour R = 5)
    points = []
    for (a, (d1, w1), (d2, w2)) in _BRANCHES_PRUNIER[v]:
        a += rng.uniform(-8, 8)
        x1, z1 = _pol(a + 12, d1 * R)
        x2, z2 = _pol(a - 10, d2 * (R - rf * 1.1))
        p1 = np.array([x1, w1 * h, z1])
        p2 = np.array([x2, min(w2 * h, h - rf * 1.05), z2])
        b.cyl_entre(fourche, p1, rt * 0.55, tr, name="Branche")
        b.cyl_entre(p1, p2, rt * 0.38, tr, name="Branche", collide=False)
        points += [p1, p2]
    # Un rameau court qui part du tronc vers l'avant (-Z) : fleurs basses visibles du joueur
    x3, z3 = _pol(270 + 30 * (1 if v else -1), 0.6 * (R - rf))
    p3 = np.array([x3, 0.48 * h, z3])
    b.cyl_entre(coude * 0.5 + fourche * 0.5, p3, rt * 0.35, tr, name="Branche", collide=False)
    points.append(p3)
    # Disques de fleurs : aux coudes, aux bouts et au rameau (7) ; normale vers l'extérieur et le haut
    htop = 0.0
    for i, p in enumerate(points):
        r = rf * (1.0 if i % 2 else 0.85) * rng.uniform(0.92, 1.08)
        out = np.array([p[0], 0.0, p[2]])
        n = out / (np.linalg.norm(out) or 1.0)
        nrm = n * 0.9 + np.array([0.0, 0.42, 0.0])
        nrm = nrm / np.linalg.norm(nrm)
        q = p + n * 0.25
        b.cyl_entre(q - nrm * 0.15, q + nrm * 0.15, r, varier(c("prunier"), rng, 0.03), name="Fleur", **FEUILLE)
        b.ball(q + nrm * 0.18, 0.32 * r, c("prunier_clair"), name="Coeur", **PETIT)
        # calotte de neige posée sur le bord haut du disque
        haut = np.array([0.0, 1.0, 0.0]) - nrm * nrm[1]
        haut = haut / (np.linalg.norm(haut) or 1.0)
        pn = q + haut * r * 0.72 + np.array([0.0, 0.12, 0.0])
        b.ellipsoid(tuple(pn), (1.1 * r, 0.42, 0.75 * r), c("neige"),
                    rot=math.degrees(math.atan2(-n[0], -n[2])) + 90, name="Neige", **PETIT)
        htop = max(htop, pn[1] + 0.21, q[1] + r)
    return _bilan(b, n0, (2 * R, 2 * R), htop)


# =====================================================================================================================
# Bambous en bac
# =====================================================================================================================
def bambou(b, variant=0, largeur=8.0, profondeur=4.0, hauteur=14.0, **params):
    """Bosquet de bambous en bac bas (STYLE § 4.G) : bac de pierre à rebord et terre à studs, 5-7 cannes en deux
    tronçons (deux verts : le changement de teinte et de diamètre fait le nœud), une feuille en coin au bout de
    chaque canne (et une de plus sur les plus hautes). Variantes : 0 droit, 1 penché vers +X local, 2 en éventail.
    Emprise `largeur` × `profondeur`, hauteur `hauteur` (14-16). ≤ 20 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 3
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    hb = 0.8
    b.box((-L / 2 + 0.05, 0, -P / 2 + 0.05), (L / 2 - 0.05, hb, P / 2 - 0.05), c("pierre_sombre"), studs="top",
          name="Bac")
    b.box((-L / 2 + 0.45, 0.05, -P / 2 + 0.45), (L / 2 - 0.45, hb + 0.12, P / 2 - 0.45),
          shade(c("tronc"), 0.7), studs="top", name="Terre")
    n = max(4, min(6, int(round(L / 1.6))))
    if L < 7:
        n = 5
    # budget : bac 2 + n cannes × 2 + touffes (ellipsoïdes de feuillage au sommet, la masse verte qui fait le
    # bosquet de loin) + feuilles en coins (les pointes qui dessinent la silhouette de près) ≤ 20
    reste = 18 - 2 * n
    n_touffes = min(3, max(2, reste // 2))
    n_feuilles = reste - n_touffes
    xs = np.linspace(-L / 2 + 1.1, L / 2 - 1.1, n)
    vert = (c("bambou"), c("bambou_clair"))
    htop = 0.0
    bouts = []
    for i, x in enumerate(xs):
        z = rng.uniform(-0.25, 0.25) * (P - 1.6)
        hc = H * (0.74 + 0.26 * ((i * 37 + 11 * v) % 5) / 4) - 1.0 * (i % 2)
        if i == int(n * 0.5):
            hc = H - 0.6
        hc = min(hc, H - 0.6)
        if v == 0:
            pente = (rng.uniform(-0.04, 0.04), rng.uniform(-0.03, 0.03))
        elif v == 1:
            pente = (0.10 + rng.uniform(-0.02, 0.03), rng.uniform(-0.03, 0.03))
        else:
            pente = (0.12 * x / max(1.0, L / 2), rng.uniform(-0.04, 0.04))
        # la pente ne sort pas de l'emprise
        dx = max(-L / 2 + 0.8 - x, min(L / 2 - 0.8 - x, pente[0] * hc))
        dz = max(-P / 2 + 0.8 - z, min(P / 2 - 0.8 - z, pente[1] * hc))
        r = 0.5 - 0.06 * (i % 2)
        p0 = np.array([x, 0.3, z])
        p1 = np.array([x + dx * 0.5, 0.3 + hc * 0.52, z + dz * 0.5])
        p2 = np.array([x + dx, 0.3 + hc, z + dz])
        b.cyl_entre(p0, p1, r, vert[i % 2], name="Canne")
        b.cyl_entre(p1, p2, r * 0.86, vert[(i + 1) % 2], name="Canne", collide=False)
        bouts.append(p2)
        htop = max(htop, p2[1] + r)
    # Touffes : ellipsoïdes allongés, penchés, posés sur les bouts des cannes (gauche, milieu, droite), sous le sommet
    ordre = sorted(range(n), key=lambda i: -bouts[i][1])
    choix = sorted(ordre[:n_touffes], key=lambda i: bouts[i][0])
    for j, i in enumerate(choix):
        p = bouts[i]
        lt = min(0.42 * L, 4.2)
        mx = 0.49 * 0.85 * lt + 0.62                    # demi-largeur de la boîte de l'ellipsoïde penché de 12°
        cx = max(-L / 2 + mx, min(L / 2 - mx, p[0] + (j - (n_touffes - 1) / 2) * 0.6))
        cz = max(-P / 2 + 1.3, min(P / 2 - 1.3, p[2]))
        yt = p[1] - 3.4
        b.ellipsoid((cx, yt, cz), (0.85 * lt, 5.6, min(P - 0.3, 2.8)), varier(c("bambou_clair" if j % 2 else "bambou"),
                    rng, 0.04), rot=rot_z((-1) ** j * 12), name="Feuillage", **PETIT)
        htop = max(htop, yt + 2.8)
    # Feuilles en coins aux bouts des autres cannes : pointes vers le bas et l'extérieur
    autres = [i for i in range(n) if i not in choix] + choix
    for j in range(n_feuilles):
        p2 = bouts[autres[j % n]]
        sens = (-1 if j % 2 else 1)
        lf = 3.0 + 0.4 * (j % 2)
        if abs(p2[0] + sens * 0.95 * lf) > L / 2 - 0.1:
            sens = -sens
        centre = p2 + np.array([sens * lf * 0.4, -0.45 - 0.9 * (j // n), 0.15 * sens])
        rot = rot_y(rng.uniform(-25, 25) + (0 if sens > 0 else 180)) @ rot_z(-22) @ rot_y(90)
        b.part("wedge", (0.26, 1.4, lf), centre, rot, c("pin_clair") if j % 3 == 2 else c("bambou_clair"),
               name="Feuille", **PETIT)
    return _bilan(b, n0, (L, P), max(htop, hb + 0.12))


# =====================================================================================================================
# Arbre mort (coin hanté NO) et rocher
# =====================================================================================================================
def arbre_mort(b, variant=0, hauteur=14.0, **params):
    """Arbre mort du coin hanté : tronc tordu en 3 tronçons, 2 racines, 6-7 branches nues crochues
    (`tronc` assombri). Variantes 0-1 : silhouettes. Hauteur `hauteur` (13-16), emprise ≈ 0,7 hauteur. ≤ 14
    pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    v = variant % 2
    h = float(hauteur)
    tr = shade(c("tronc"), 0.72)
    rt = 0.045 * h + 0.25
    s = 1 if v == 0 else -1
    chemin = [np.array([0.0, -0.3, 0.0]), np.array([0.6 * s, 0.32 * h, 0.3]), np.array([-0.4 * s, 0.62 * h, -0.2]),
              np.array([0.5 * s, 0.86 * h, 0.2])]
    for i in range(3):
        b.cyl_entre(chemin[i], chemin[i + 1], rt * (1 - 0.25 * i), tr, name="Tronc")
    for a in (30 + 40 * v, 200 + 30 * v):        # racines
        x, z = _pol(a, 1.4)
        b.cyl_entre((0, 0.9, 0), (x, -0.2, z), rt * 0.55, tr, name="Racine")
    # branches : (niveau, angle, longueur relative, montée) ; chacune finit par un crochet (2e tronçon) pour 2 d'entre
    # elles
    specs = ([(0.45, 160, 0.30, 0.10), (0.6, 20, 0.34, 0.16), (0.74, 210, 0.28, 0.2), (0.84, 60, 0.26, 0.12)]
             if v == 0 else
             [(0.5, 10, 0.32, 0.08), (0.62, 190, 0.3, 0.18), (0.76, 120, 0.26, 0.14), (0.86, 300, 0.24, 0.16)])
    emax = 0.0
    htop = chemin[-1][1]
    for k, (w, a, lg, mt) in enumerate(specs):
        p = _le_long(chemin, w * h)
        x, z = _pol(a + rng.uniform(-10, 10), lg * h)
        q = p + np.array([x, mt * h, z])
        b.cyl_entre(p, q, rt * 0.32, tr, name="Branche", collide=False)
        if k < 3:
            x2, z2 = _pol(a + 50 * (1 if k % 2 else -1), 0.1 * h)
            q2 = q + np.array([x2, (-0.05 if k == 1 else 0.07) * h, z2])
            b.cyl_entre(q, q2, rt * 0.2, tr, name="Branche", **PETIT)
            emax = max(emax, abs(q2[0]), abs(q2[2]))
            htop = max(htop, q2[1])
        emax = max(emax, abs(q[0]), abs(q[2]))
        htop = max(htop, q[1])
    e = 2 * (emax + 0.3)
    return _bilan(b, n0, (e, e), htop + 0.2)


def rocher(b, variant=0, largeur=6.0, hauteur=4.0, **params):
    """Rocher de jardin : 3 blocs empilés et tournés (`roche`, `roche_ombre`, liseré `roche_claire`) à studs, dessus
    moussu (`mousse` à studs), une petite pierre posée au pied. Emprise `largeur` × ≈ 0,7 `largeur`, hauteur
    `hauteur`. ≤ 10 pièces."""
    n0 = len(b.parts)
    rng = _rng(b)
    L, H = float(largeur), float(hauteur)
    P = 0.7 * L
    # blocs : (largeur, profondeur, bas, haut, yaw) ; tournés de moins de 18° pour rester dans l'emprise
    vv = variant % 3
    blocs = [(0.80 * L, 0.76 * P, 0.0, 0.42 * H, 6), (0.64 * L, 0.66 * P, 0.40 * H, 0.74 * H, -14 + 7 * vv),
             (0.40 * L, 0.42 * P, 0.72 * H, 0.94 * H, 20 + 9 * vv)]
    cols = (c("roche"), c("roche_ombre"), c("roche_claire"))
    for i, (w, d, y0, y1, yaw) in enumerate(blocs):
        b.boxc((rng.uniform(-0.05, 0.05) * L, (y0 + y1) / 2, rng.uniform(-0.05, 0.05) * P), (w, y1 - y0, d),
               varier(cols[i % 3], rng, 0.03), yaw=yaw, studs="top", name="Roche")
    b.boxc((0.02 * L, 0.94 * H + 0.03 * H, 0.0), (0.30 * L, 0.06 * H + 0.12, 0.30 * P), c("mousse"),
           yaw=33, studs="top", name="Mousse", **PETIT)
    b.boxc((0.3 * L, 0.18 * H + 0.03, -0.3 * P), (0.2 * L, 0.36 * H, 0.2 * P), varier(c("roche_claire"), rng, 0.03),
           yaw=40, studs="top", name="Pierre")
    return _bilan(b, n0, (L, P), H + 0.03 * H + 0.06)
