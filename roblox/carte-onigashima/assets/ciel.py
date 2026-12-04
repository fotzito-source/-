"""Ciel de la carte Onigashima (CarteOnigashima) : nuages en volutes, bandes de brume à crochet, lanternes volantes,
couronne de falaises lointaines et guirlandes de lampions. Fiche : SPECS.md § 3 ; recettes : STYLE.md § 4.B (B2 à
B6). La lune est celle du moteur (B1, aucune pièce) ; l'île au crâne est dans assets/onigashima.py.

    python apercu.py assets.ciel:nuage_volute --variant 0 --no-ground --res 1200x675 --samples 12
    python apercu.py assets.ciel:bande_brume --variant 1 --params '{"longueur": 240, "hauteur": 8}'
    python apercu.py assets.ciel:bande_brume --params '{"longueur": 76, "hauteur": 6, "courbe": 30}'
    python apercu.py assets.ciel:lanternes_volantes --params '{"n": 6, "graine": 3}'
    python apercu.py assets.ciel:couronne_lointaine --no-ground
    python apercu.py assets.ciel:guirlande --params '{"depart": [0, 60, 0], "arrivee": [56, 64, 10]}'

Règles du ciel (STYLE § 2.1 R5, § 4.B) : la vapeur est en Neon atténué (`brume`, `brume_claire`) ; un nuage est un
corps sombre (`nuage_ombre`, `nuage`, SmoothPlastic) cerné d'un liseré Neon `brume_claire` : de nuit, il se lit comme
une estampe (aplats sombres, contours clairs), jamais comme une corde noire. Aucune lumière (PointLight) : tout est en
Neon. Tout est `collide=False` et sans ombre (la carte met aussi `shadow=False` sur tout le ciel). Aucune studs (ni
nuages, ni brume, ni falaises lointaines : STYLE § 6.1). Rien de tout cela ne passe devant le visage du crâne vu de
l'apparition ou de l'esplanade : les poses (plan.NUAGES, BRUMES, LANTERNES_VOLANTES, GUIRLANDES) en tiennent compte.

Astuce du liseré (1 seul Neon par contour) : un disque ou un ellipsoïde Neon un peu plus grand est pris « en
sandwich » dans le corps sombre ; de face comme de dos, on n'en voit que le bord, net et lisse, quelle que soit sa
taille (un anneau Neon de 9 segments coûterait 9 Neon).

N'importe que kit, palette, plan, numpy, math (et `random.Random(graine)`, déterministe, pour les lanternes).
"""

from __future__ import annotations

import math

import numpy as np

from kit import mix, rot_x, rot_y, rot_z, shade
from palette import c

CIEL = dict(collide=False, shadow=False)          # tout le ciel : ni collision, ni ombre portée
NEON = dict(material="Neon", collide=False, shadow=False)


def _yaw_vers(x: float, z: float, cx: float, cz: float) -> float:
    """yaw qui tourne l'avant (-Z local) de (x, z) vers (cx, cz)."""
    return math.degrees(math.atan2(-(cx - x), -(cz - z))) % 360


# =====================================================================================================================
# B2 — nuage en volute (estampe, réf. 5)
# =====================================================================================================================
# Repère : origine au centre du corps ; le nuage est une plaque verticale dans le plan XY local, face vers -Z local
# (vers l'apparition). Vu de face (depuis -Z), +X local est à GAUCHE du spectateur.
# Cotes en fractions de la largeur W.
VOLUTE = {
    "rayon": 0.155,         # rayon de la volute principale (diamètre ≈ 0,31 W)
    "centre": (0.33, 0.14),  # centre de la volute principale (x vers son côté, y)
    "liseré": 0.032,        # largeur du liseré Neon autour de la volute (≥ 4 vu à 500, ≈ 6 à W 200)
    "cap": 0.032,           # dépassement du liseré Neon au-dessus du corps
}
# Corps (ellipsoïdes plates, épaisses de 0,09-0,11 W) : (x, y, z, dx, dy, dz, couleur) ; x vers la volute (× k)
CORPS = (
    (0.24, 0.000, -0.015, 0.34, 0.25, 0.110, "nuage"),        # lobe sous la volute (elle en sort)
    (0.02, 0.010, 0.000, 0.40, 0.21, 0.100, "nuage"),         # lobe principal
    (-0.20, -0.015, 0.010, 0.30, 0.16, 0.090, "nuage"),       # lobe côté queue
    (0.05, -0.080, -0.020, 0.50, 0.10, 0.085, "nuage_ombre"),  # dessous plat
)
# Queue : (x, y, dx, dy, dz) ; elle file à l'opposé de la volute (× -k) en descendant un peu, plate et longue
QUEUE = (
    (0.33, -0.050, 0.22, 0.068, 0.065),
    (0.43, -0.065, 0.18, 0.050, 0.050),
    (0.52, -0.075, 0.14, 0.036, 0.040),
    (0.59, -0.080, 0.10, 0.026, 0.030),
)


def _volute(b, cx: float, cy: float, R: float, W: float, ouverture: float, *, anneaux: int = 2, n: int = 10,
            sens: float = 1.0, trait: bool = True) -> int:
    """Volute vue de face : disque Neon `brume_claire` un peu plus grand pris entre deux disques sombres
    (`nuage_ombre`) : seul son bord brille (liseré lisse, 1 Neon) ; devant, des anneaux plats plus clairs (`nuage`
    → `nuage` éclairci) sur un arc de 280-300° dont les ouvertures tournent : la spirale se lit en aplats (estampe).
    `ouverture` = angle (plan XY local, 0 = +X, 90 = +Y) de l'ouverture de l'anneau extérieur ; celle de l'anneau
    suivant tourne de -125° × `sens`. `trait` : un trait Neon de 2 segments part de l'ouverture extérieure et
    s'enroule vers le cœur (la spirale se lit aussi de nuit, de loin). Renvoie le nombre de Neon."""
    t = max(1.2, 0.011 * W)                         # épaisseur des disques
    rim = max(3.0, VOLUTE["liseré"] * W)
    # liseré : disque Neon plus grand, z ∈ [0,2 t ; 0,6 t]
    b.disque((cx, cy, 0.4 * t), R + rim, 0.4 * t, c("brume_claire"), axe="z", name="Volute_liseré", **NEON)
    # dos sombre (cache le Neon vu de derrière), z ∈ [0,5 t ; 1,1 t] ; face sombre devant, z ∈ [-0,2 t ; 0,3 t]
    b.disque((cx, cy, 0.8 * t), R, 0.6 * t, c("nuage_ombre"), axe="z", name="Volute_dos", **CIEL)
    b.disque((cx, cy, 0.05 * t), R, 0.5 * t, c("nuage_ombre"), axe="z", name="Volute_face", **CIEL)
    z0 = -0.2 * t                                   # face avant du disque sombre
    # anneaux : (rayon médian, largeur radiale, couleur) ; jours sombres entre eux = traits de la spirale
    bandes = [(0.74, 0.36, shade(c("nuage"), 1.08)), (0.36, 0.24, shade(c("nuage"), 1.2))][:anneaux]
    ouv = ouverture
    for i, (rm, lg, col) in enumerate(bandes):
        e = 0.45 + 0.2 * i                          # 0,2 d'écart en profondeur d'un anneau au suivant
        gap = 62.0 if i == 0 else 78.0
        b.anneau((cx, cy, z0 + 0.05 - e / 2), rm * R, e, col, n, axe="z", arc=360.0 - gap,
                 depart=ouv + gap / 2, section="plat", largeur=lg * R, name="Volute_anneau", **CIEL)
        ouv -= 125.0 * sens
    # cœur : disque clair (jamais sombre : un rond sombre cerclé de clair se lirait comme un œil)
    e = 0.45 + 0.2 * len(bandes)
    rc = 0.17 * R if anneaux >= 2 else 0.30 * R
    b.disque((cx, cy, z0 + 0.05 - e / 2), rc, e, shade(c("nuage"), 1.2), axe="z", name="Volute_coeur", **CIEL)
    if not trait:
        return 1
    # trait de spirale : de l'ouverture de l'anneau extérieur (près du liseré) vers le cœur, 150° en 2 segments
    zt = z0 + 0.05 - e - 0.35
    pts = []
    for j, (da, rr) in enumerate(((0.0, 0.90), (-78.0, 0.60), (-150.0, 0.36))):
        a = math.radians(ouverture + da * sens)
        pts.append(np.array([cx + rr * R * math.cos(a), cy + rr * R * math.sin(a), zt]))
    w = max(2.2, 0.55 * rim)
    for j in range(2):
        d = (pts[j + 1] - pts[j]) / np.linalg.norm(pts[j + 1] - pts[j])
        b.bloc_entre(pts[j] - d * (0.0 if j == 0 else 0.5 * w), pts[j + 1] + d * 0.5 * w, w * (1.0 - 0.25 * j),
                     0.4 + 0.04 * j, c("brume_claire"), haut=(0, 0, -1), name="Volute_trait", **NEON)
    return 3


def _lentille(b, x, y, z, dx, dy, dz, col, name="Nuage"):
    b.ellipsoid((x, y, z), (dx, dy, dz), c(col) if isinstance(col, str) and not col.startswith("#") else col,
                name=name, **CIEL)


def _cap_neon(b, x, y, dx, dy, dz, W):
    """Liseré Neon du bord haut d'une lentille de corps (x, y, dx, dy, dz) : ellipsoïde Neon plus mince, monté, qui
    ne dépasse qu'en haut (de VOLUTE["cap"] × W) et un peu sur les côtés hauts."""
    cap = max(2.5, VOLUTE["cap"] * W)
    hy = 0.62 * dy
    yc = y + dy / 2 + cap - hy / 2
    b.ellipsoid((x, yc, 0.0), (0.84 * dx, hy, 0.62 * dz), c("brume_claire"), name="Nuage_liseré", **NEON)


def nuage_volute(b, variant: int = 0, largeur: float = 150.0, **params) -> dict:
    """Nuage en volute (STYLE § 4.B2, réf. 5) : volute ronde à anneaux plats en spirale cernée d'un liseré Neon,
    corps de lentilles plates à bord haut lumineux, queue de lentilles décroissantes.

    Variantes : 0 = volute à gauche du spectateur (+X local), 1 = à droite (-X local), 2 = double (grande volute à
    gauche, petite à droite). Origine au centre du corps ; face vers -Z local. Emprise ≈ largeur × 0,12 largeur,
    hauteur ≈ 0,45 largeur. Budget : ≤ 40 pièces, ≤ 6 Neon (SPECS § 3)."""
    W = float(largeur)
    v = variant % 3
    k = -1.0 if v == 1 else 1.0                     # côté de la volute principale (+X local = gauche du spectateur)
    n0 = len(b.parts)
    R = VOLUTE["rayon"] * W
    vx, vy = VOLUTE["centre"]
    with b.group("Volute"):
        # ouverture de l'anneau extérieur : vers le haut, côté corps (le corps entre dans la volute par là)
        _volute(b, k * vx * W, vy * W, R, W, 125.0 if k > 0 else 55.0, n=10, sens=k)
        if v == 2:
            R2 = 0.68 * R
            _volute(b, -k * 0.30 * W, 0.10 * W, R2, W, 55.0 if k > 0 else 125.0, anneaux=1, n=7, sens=-k,
                    trait=False)
    with b.group("Corps"):
        corps = CORPS if v != 2 else (CORPS[0], CORPS[1], CORPS[3])
        for (x, y, z, dx, dy, dz, col) in corps:
            _lentille(b, k * x * W, y * W, z * W, dx * W, dy * W, dz * W, col)
        # bord haut lumineux (festonné) : sur les lobes hauts
        for i in ((0, 1, 2) if v != 2 else (0, 1)):
            x, y, z, dx, dy, dz, _ = corps[i]
            _cap_neon(b, k * x * W, y * W, dx * W, dy * W, dz * W, W)
    with b.group("Queue"):
        queue = QUEUE if v != 2 else QUEUE[1:]
        for j, (x, y, dx, dy, dz) in enumerate(queue):
            if v == 2:          # la queue part sous la petite volute et descend plus
                y -= 0.02
            col = mix(c("nuage"), c("nuage_ombre"), 0.25 * j)
            _lentille(b, -k * x * W, y * W, 0.004 * W * (j % 2), dx * W, dy * W, dz * W, col, name="Queue")
    parts = b.parts[n0:]
    lo, hi = _bornes_locales(b, parts)
    return {"emprise": (round(hi[0] - lo[0], 1), round(hi[2] - lo[2], 1)), "hauteur": round(hi[1] - lo[1], 1),
            "bas": round(lo[1], 1), "haut": round(hi[1], 1), "pieces": len(parts),
            "neon": sum(1 for p in parts if p.material == "Neon")}


def _bornes_locales(b, parts):
    """Boîte englobante des pièces dans le repère courant du Builder (celui de la pose), à partir des 8 coins de la
    boîte monde de chaque pièce : renvoie (lo, hi) en flottants simples."""
    from kit import bornes_part
    R, t = np.asarray(b._R[-1], float), np.asarray(b._t[-1], float)
    pts = []
    for p in parts:
        lo, hi = bornes_part(p)
        for cx in (lo[0], hi[0]):
            for cy in (lo[1], hi[1]):
                for cz in (lo[2], hi[2]):
                    pts.append(R.T @ (np.array([cx, cy, cz]) - t))
    pts = np.array(pts) if pts else np.zeros((1, 3))
    return [float(v) for v in pts.min(axis=0)], [float(v) for v in pts.max(axis=0)]


# =====================================================================================================================
# B3 — bande de brume à crochet (réf. 2)
# =====================================================================================================================
# Rythmes de hauteur par variante : h(s) = H × (a + b sin(f u + p)) avec u ∈ [0, 1] le long de la bande, bornée
# 0,6-1,2 ; et une ondulation verticale douce de la ligne médiane (amplitude en fractions de H).
RYTHMES = (
    {"a": 0.92, "b": 0.26, "f": 2.2 * math.pi, "p": 0.3, "onde": 0.30, "fo": 1.3 * math.pi},
    {"a": 0.90, "b": 0.30, "f": 3.4 * math.pi, "p": 1.9, "onde": 0.22, "fo": 2.1 * math.pi},
    {"a": 0.95, "b": 0.24, "f": 1.4 * math.pi, "p": 4.0, "onde": 0.38, "fo": 0.9 * math.pi},
)


def bande_brume(b, variant: int = 0, longueur: float = 120.0, hauteur: float = 6.0, courbe: float = 0.0,
                crochet: int = 1, **params) -> dict:
    """Bande de brume (STYLE § 4.B3, réf. 2), tout en Neon : ruban vertical de segments `bloc_entre` de 30-60
    (épaisseur 1 ; hauteur 0,6-1,2 × `hauteur` le long de la bande), en `brume` ; un bout en crochet (6 segments sur
    un arc serré qui s'enroule vers le haut, rayon 2,5 → 1,6 hauteurs), en `brume_claire`.

    La bande passe par l'origine, tangente à X local. `courbe` > 0 : arc horizontal de ce rayon centré en
    (0, 0, +courbe) (elle s'enroule vers l'arrière autour d'une pièce de la couronne ; segments tangents au cercle,
    jamais dedans). `crochet` : +1 au bout +X, -1 au bout -X, 0 sans. Variantes 0-2 : rythmes de hauteur.
    Budget : ≤ 16 pièces, toutes Neon."""
    L, H, Rc = float(longueur), float(hauteur), float(courbe)
    ry = RYTHMES[variant % 3]
    n0 = len(b.parts)
    crochet = int(np.sign(crochet)) if crochet else 0
    # nombre de segments : 30-60 de long ; en courbe, au plus 32° d'arc par segment ; impair en courbe (le segment
    # du milieu touche l'origine)
    nseg = max(2, math.ceil(L / 60.0))
    if Rc > 0:
        nseg = max(nseg, math.ceil((L / Rc) / math.radians(32.0)))
        if nseg % 2 == 0:
            nseg += 1
    nseg = min(nseg, 10 if crochet else 16)

    def centre(s):                      # point de la ligne médiane (abscisse curviligne s ∈ [-L/2, L/2])
        u = (s + L / 2) / L
        y = ry["onde"] * H * (math.sin(ry["fo"] * (u - 0.5)))
        if Rc > 0:
            ph = s / Rc
            return np.array([Rc * math.sin(ph), y, Rc - Rc * math.cos(ph)])
        return np.array([s, y, 0.0])

    def tangente(s):
        if Rc > 0:
            ph = s / Rc
            return np.array([math.cos(ph), 0.0, math.sin(ph)])
        return np.array([1.0, 0.0, 0.0])

    def haut_de(s):                     # hauteur de la bande en s ; pointe effilée au bout libre
        u = (s + L / 2) / L
        h = ry["a"] + ry["b"] * math.sin(ry["f"] * u + ry["p"])
        libre = (1 - u) if crochet > 0 else (u if crochet < 0 else min(u, 1 - u))
        if libre < 0.18:                 # dernier cinquième vers le bout libre : s'effile jusqu'à 0,6
            h = min(h, 0.6 + (h - 0.6) * libre / 0.18)
        return H * float(np.clip(h, 0.6, 1.2))

    with b.group("Bande"):
        ds = L / nseg
        dphi = (ds / Rc) if Rc > 0 else 0.0
        for i in range(nseg):
            s0, s1 = -L / 2 + i * ds, -L / 2 + (i + 1) * ds
            sm = (s0 + s1) / 2
            if Rc > 0:
                # segment tangent au cercle en sm, de longueur ds × (tan(φ/2)/(φ/2)) (polygone extérieur)
                p = centre(sm)
                d = tangente(sm)
                demi = Rc * math.tan(dphi / 2)
                p0, p1 = p - d * demi, p + d * demi
                y0, y1 = centre(s0)[1], centre(s1)[1]
                p0[1], p1[1] = y0, y1
            else:
                p0, p1 = centre(s0), centre(s1)
            d = (p1 - p0) / np.linalg.norm(p1 - p0)
            ext = 0.35 + 0.5 * math.tan(dphi / 2)              # recouvrement des joints
            a = p0 - d * (ext if i > 0 else 0.0)
            z = p1 + d * (ext if i < nseg - 1 else 0.0)
            nrm = np.cross(d, [0.0, 1.0, 0.0])                   # normale horizontale (épaisseur)
            ep = 1.0 + 0.06 * (i % 2)                            # paliers : faces jamais confondues aux joints
            b.bloc_entre(a, z, haut_de(sm), ep, c("brume"), haut=tuple(nrm), name="Brume", **NEON)
        if crochet:
            s_end = crochet * L / 2
            E = centre(s_end)
            d = tangente(s_end) * crochet                        # sortie de la bande
            up = np.array([0.0, 1.0, 0.0])
            nrm = np.cross(d, up)
            h0 = haut_de(s_end)
            r0 = 2.5 * H                                          # rayon de départ (2-4 hauteurs)
            Cc = E + up * r0
            m = 5 if Rc > 0 else 6                               # crochet des bandes de taille : 5 segments
            tour = math.radians(270.0 if Rc > 0 else 300.0)
            pts = []
            for j in range(m + 1):
                f = j / m
                th = -math.pi / 2 + tour * f
                r = r0 * (1 - 0.36 * f)
                # le centre glisse pour que le rayon décroissant garde un départ tangent (spirale)
                Cj = Cc + up * (0 - 0.36 * r0 * f) * 0.0
                pts.append(Cj + r * (math.cos(th) * d + math.sin(th) * up))
            for j in range(m):
                q0, q1 = pts[j], pts[j + 1]
                dd = (q1 - q0) / np.linalg.norm(q1 - q0)
                q0 = q0 - dd * (0.6 if j > 0 else 0.4)
                q1 = q1 + dd * 0.6
                lg = h0 * (0.95 - 0.45 * j / max(1, m - 1))     # s'effile
                ep = 1.03 + 0.05 * (j % 2)
                b.bloc_entre(q0, q1, max(0.6, lg), ep, c("brume_claire"), haut=tuple(nrm), name="Crochet", **NEON)
    parts = b.parts[n0:]
    lo, hi = _bornes_locales(b, parts)
    return {"emprise": (round(L, 1), 1.0), "hauteur": round(H, 1), "boite": ([round(v, 1) for v in lo],
                                                                             [round(v, 1) for v in hi]),
            "segments": nseg, "pieces": len(parts)}


# =====================================================================================================================
# B4 — lanternes volantes
# =====================================================================================================================

def lanternes_volantes(b, variant: int = 0, n: int = 6, rayon: float = 40.0, hauteur: float = 30.0, graine: int = 0,
                       **params) -> dict:
    """Groupe lâche de n lanternes volantes (STYLE § 4.B4) tirées par `random.Random(graine)` dans un cylindre
    (rayon, hauteur) centré sur l'origine, écart mini 8 : corps Neon `n_coeur` ou `n_lanterne` (ellipsoïde plus haute
    que large, r 1,6-2,5), fond sombre `noir_lanterne` (anneau du brûleur), chapeau sombre sur une sur deux ; légère
    inclinaison de dérive. Budget : ≤ 3 n pièces, ≤ n Neon."""
    import random
    rng = random.Random(graine)
    n = int(n)
    pts: list[np.ndarray] = []
    essais = 0
    while len(pts) < n and essais < 4000:
        essais += 1
        a = rng.uniform(0.0, 2 * math.pi)
        r = rayon * math.sqrt(rng.random())
        p = np.array([r * math.cos(a), rng.uniform(-hauteur / 2, hauteur / 2), r * math.sin(a)])
        if all(np.linalg.norm(p - q) >= 8.0 for q in pts):
            pts.append(p)
    with b.group("Lanternes"):
        for i, p in enumerate(pts):
            rl = rng.uniform(1.6, 2.5)
            col = c("n_coeur") if rng.random() < 0.55 else c("n_lanterne")
            R = rot_z(rng.uniform(-9, 9)) @ rot_x(rng.uniform(-9, 9))
            with b.at(tuple(p), rot=R):
                b.ellipsoid((0, 0, 0), (1.7 * rl, 2.3 * rl, 1.7 * rl), col, name="Lanterne", **NEON)
                b.cyl((0, -1.05 * rl, 0), 0.62 * rl, 0.3 * rl, c("noir_lanterne"), name="Lanterne_fond", **CIEL)
                if i % 2 == 0:
                    b.cyl((0, 1.08 * rl, 0), 0.45 * rl, 0.25 * rl, c("noir_lanterne"), name="Lanterne_chapeau",
                          **CIEL)
    return {"emprise": (2 * rayon, 2 * rayon), "hauteur": hauteur, "lanternes": [tuple(round(float(v), 2) for v in p)
                                                                                 for p in pts]}


# =====================================================================================================================
# B5 — couronne de falaises lointaines (remplace la skyline C07)
# =====================================================================================================================
# Massifs posés en coordonnées monde (origine de la carte), face vers le centre de la carte. SmoothPlastic, sans
# studs, sans collision. Bas enfoncé jusqu'à y PIED (jamais de dessous visible depuis les vues hautes).
PIED = -120.0
_PIEDS = iter(np.linspace(0.0, 9.0, 997) % 9.0)


def _pied() -> float:
    """Bas d'une pièce de la couronne : PIED moins un petit décalage toujours différent (aucun dessous confondu)."""
    global _PIEDS
    try:
        return PIED - float(next(_PIEDS))
    except StopIteration:
        _PIEDS = iter(np.linspace(0.0, 9.0, 997) % 9.0)
        return PIED - float(next(_PIEDS))


def _prisme(b, x, z, w, d, y1, col, yaw=0.0, tilt=0.0, name="Falaise"):
    """Prisme rocheux vertical (falaise karstique) de y PIED à y1, centré en (x, z) local, tourné et un peu penché.
    Renvoie le centre de sa face du haut (repère local)."""
    R = rot_y(yaw) @ rot_z(tilt)
    y0 = _pied()
    ctr = np.array([x, (y0 + y1) / 2, z])
    b.part("block", (w, y1 - y0, d), tuple(ctr), R, col, name=name, **CIEL)
    return ctr + R @ np.array([0.0, (y1 - y0) / 2, 0.0])


def _pointe(b, x, y, z, s, col, yaw=0.0, name="Pointe"):
    """Pointe en losange (bloc tourné de 45° autour de Z) posée au sommet d'un prisme : sommet aigu vu de face."""
    b.part("block", (s, s, 0.8 * s), (x, y, z), rot_y(yaw) @ rot_z(45), col, name=name, **CIEL)


def _epaule(b, x, z, w, d, y1, col, sens, yaw=0.0):
    """Épaule rocheuse : coin haut et étroit dont la pente descend vers l'extérieur (`sens` +1 : vers +X local) ;
    sa face verticale est cachée dans le prisme voisin. Silhouette de flanc raide (éboulis), pas de toit plat."""
    y0 = _pied()
    b.part("wedge", (d, y1 - y0, w), (x, (y0 + y1) / 2, z), rot_y(yaw - 90.0 * sens), col, name="Epaule", **CIEL)


def _mesa(b, W, D, h, col, neige, cascades, rng):
    """Mesa (forme 0) : prisme de falaise central (tourné), chapeau plus étroit et tourné (dalle éclairée par la
    lune, ou neige), deux épaules en coin dont les pentes raides descendent vers l'extérieur (silhouette de butte,
    jamais de toit plat de tour) ; 1-2 filets de cascade Neon `n_cascade_lune` sur la face avant (vers la carte).
    4-6 pièces."""
    corps = shade(col, 0.84)
    yaw0 = rng.uniform(-6, 6)
    y0 = _pied()
    b.part("block", (0.56 * W, 0.80 * h - y0, D), (0, (0.80 * h + y0) / 2, 0), rot_y(yaw0), corps,
           name="Falaise", **CIEL)
    with b.at((rng.uniform(-0.06, 0.06) * W, 0, rng.uniform(0.0, 0.1) * D), yaw=yaw0 + rng.uniform(-14, 14)):
        b.box((-0.21 * W, 0.78 * h, -0.36 * D), (0.21 * W, h, 0.36 * D),
              c("lointain_neige") if neige else shade(col, 1.12), name="Falaise_sommet", **CIEL)
    for sx in (-1, 1):
        hh = rng.uniform(0.62, 0.78) * h
        _epaule(b, sx * rng.uniform(0.38, 0.42) * W, rng.uniform(0.0, 0.15) * D, rng.uniform(0.26, 0.34) * W,
                rng.uniform(0.7, 0.9) * D, hh, shade(col, rng.uniform(0.74, 0.9)), sx, yaw=yaw0 + rng.uniform(-10, 10))
    for j in range(int(cascades)):
        w = max(4.0, 0.05 * W)
        x = (-0.12 + 0.24 * j) * W if cascades > 1 else rng.uniform(-0.12, 0.12) * W
        with b.at((0, 0, 0), yaw=yaw0):
            b.box((x - w / 2, -4.0, -D / 2 - 0.9), (x + w / 2, 0.78 * h, -D / 2 + 0.4), c("n_cascade_lune"),
                  name="Cascade", **NEON)


def _pic(b, W, D, h, col, neige, rng):
    """Pic (forme 1) : socle rocheux à épaule en coin et 3 aiguilles karstiques de hauteurs 1 / 0,72 / 0,5,
    tournées et penchées, pointes en losange sur les deux plus hautes (en neige si `neige`). 7 pièces."""
    s = min(W, 1.4 * D)
    _prisme(b, 0.0, 0.0, 0.6 * s, 0.75 * s, 0.36 * h, shade(col, 0.82), yaw=rng.uniform(-10, 10))
    sx0 = 1 if rng.random() < 0.5 else -1
    _epaule(b, sx0 * 0.38 * s, 0.0, 0.32 * s, 0.7 * s, 0.30 * h, shade(col, 0.78), sx0, yaw=rng.uniform(-10, 10))
    xs = [rng.uniform(-0.08, 0.08), 0.0, 0.0]
    sx = 1 if rng.random() < 0.5 else -1
    xs[1], xs[2] = sx * rng.uniform(0.24, 0.30), -sx * rng.uniform(0.22, 0.30)
    for i, (f, w) in enumerate(((1.0, 0.30), (0.72, 0.24), (0.50, 0.20))):
        yaw = rng.uniform(-25, 25)
        y1 = f * h - (0.10 * h if i < 2 else 0.0)
        top = _prisme(b, xs[i] * s, rng.uniform(-0.1, 0.1) * s, w * s, 0.8 * w * s, y1, shade(col, 0.84 + 0.06 * i),
                      yaw=yaw, tilt=rng.uniform(-6, 6), name="Aiguille")
        if i < 2:                       # pointe en losange centrée sur le haut de l'aiguille (moitié basse dedans)
            _pointe(b, top[0], top[1], top[2], 0.62 * w * s, c("lointain_neige") if neige else shade(col, 1.22),
                    yaw=yaw)


# Bandes de brume au pied de la couronne lointaine (kasumi des estampes) : Neon `brume`, 2 segments chacune, entre le
# premier et le second rang ; au nord, jamais derrière l'île vue de l'apparition (|x| ≥ 380). (x0, z0, x1, z1, y, h)
BRUMES_COURONNE = (
    (-560.0, -520.0, -585.0, 420.0, 48.0, 16.0),
    (560.0, -480.0, 575.0, 440.0, 56.0, 16.0),
    (-470.0, 700.0, 480.0, 690.0, 52.0, 18.0),
    (-720.0, -690.0, -400.0, -770.0, 64.0, 14.0),
    (720.0, -700.0, 410.0, -760.0, 58.0, 14.0),
)


def _cone(b, R, h, rng):
    """Cône enneigé (forme 2, « Fuji ») : 8 tambours à profil concave, les 3 du haut en neige, cratère plat. 8 pièces."""
    m = 8
    ys = [PIED * 0.5] + [h * (i / m) for i in range(1, m + 1)]
    for i in range(m):
        y0, y1 = ys[i], ys[i + 1]
        f = max(0.0, (y0 + y1) / 2 / h)
        r = R * (1 - f) ** 1.75 + 0.05 * R
        neige = i >= m - 3
        col = c("lointain_neige") if neige else shade(c("lointain_2"), 1.0 + 0.04 * i)
        b.cyl((0, (y0 + y1) / 2, 0), r, y1 - y0 + (0.6 if i < m - 1 else 0.0), col, name="Cone", **CIEL)


def couronne_lointaine(b, variant: int = 0, massifs=None, **params) -> dict:
    """Couronne de falaises lointaines (STYLE § 4.B5, l'anneau de falaises du pays) : mesas (forme 0 : grappes de
    prismes de falaise à sommet éclairé) et pics (forme 1 : aiguilles karstiques à pointes) en deux rangs de teinte
    (`lointain_1` devant, `lointain_2` derrière, corps assombris, sommets clairs), neige `lointain_neige`, filets de
    cascade Neon `n_cascade_lune` sur les mesas du premier rang ; un cône enneigé (forme 2) ; 5 bandes de brume Neon
    au pied (kasumi : la couronne se lit en plans successifs dans la brume ; `brumes=False` pour les retirer). Posée
    à l'origine de la carte, coordonnées monde ; `massifs` = plan.COURONNE_LOINTAINE (par défaut). Budget : ≤ 300
    pièces, ≤ 30 Neon."""
    if massifs is None:
        try:
            import plan
            massifs = plan.COURONNE_LOINTAINE
        except Exception:                       # plan.py en cours de modification : petite couronne d'essai
            massifs = [{"x": 0.0, "z": 0.0, "h": 120, "largeur": 120, "profondeur": 70, "forme": 0, "teinte": 0,
                        "neige": False, "cascades": 2}]
    global _PIEDS
    _PIEDS = iter(np.linspace(0.0, 9.0, 997) % 9.0)
    rng = np.random.default_rng(1863 + int(variant))
    xs, zs, hmax = [], [], 0.0
    with b.group("Falaises"):
        for i, m in enumerate(massifs):
            x, z, h = float(m["x"]), float(m["z"]), float(m["h"])
            W, D = float(m["largeur"]), float(m["profondeur"])
            forme = int(m.get("forme", 0))
            col = c("lointain_1") if int(m.get("teinte", 0)) == 0 else c("lointain_2")
            yaw = _yaw_vers(x, z, 0.0, 0.0) + float(rng.uniform(-8, 8))
            with b.at((x, 0.0, z), yaw=yaw, group=f"Massif_{i:02d}"):
                if forme == 2:
                    _cone(b, W / 2, h, rng)
                elif forme == 1:
                    _pic(b, W, D, h, col, bool(m.get("neige")), rng)
                else:
                    _mesa(b, W, D, h, col, bool(m.get("neige")), int(m.get("cascades", 0)), rng)
            xs += [x - W / 2, x + W / 2]
            zs += [z - D / 2, z + D / 2]
            hmax = max(hmax, h)
    if params.get("brumes", True):
        with b.group("Brumes"):
            for j, (x0, z0, x1, z1, y, hb) in enumerate(BRUMES_COURONNE):
                p0, p1 = np.array([x0, y, z0]), np.array([x1, y, z1])
                m = (p0 + p1) / 2 + np.array([0.0, 6.0 * (1 if j % 2 else -1), 0.0])
                for k, (a_, b_) in enumerate(((p0, m), (m, p1))):
                    d = (b_ - a_) / np.linalg.norm(b_ - a_)
                    nrm = np.cross(d, [0.0, 1.0, 0.0])
                    b.bloc_entre(a_ - d * (0.0 if k == 0 else 2.0), b_ + d * (2.0 if k == 0 else 0.0),
                                 hb * (1.0 if k == 0 else 0.75), 1.0 + 0.06 * k, c("brume"), haut=tuple(nrm),
                                 name="Brume_lointaine", **NEON)
    return {"emprise": (round(max(xs) - min(xs), 1), round(max(zs) - min(zs), 1)), "hauteur": hmax,
            "massifs": len(massifs)}


# =====================================================================================================================
# B6 — guirlande de lampions (remplace les tubes de verre d'Egghead)
# =====================================================================================================================

def guirlande(b, variant: int = 0, depart=(0, 0, 0), arrivee=(10, 0, 0), fleche: float = 0.1, **params) -> dict:
    """Chaînette de lampions (STYLE § 4.B6) posée à l'origine, `depart` et `arrivee` en coordonnées monde (la carte
    les calcule dans l'âme des pièces) : 6-10 segments de cordon (`cyl_entre` r 0,25, `cordon`) sur une parabole de
    flèche `fleche` × portée, une boule Neon r 1 tous les 6-8 studs environ (au plus 8), `n_coeur` et `n_lanterne`
    alternées, enfilées sur le cordon, loin des bouts (cachés dans les pièces). Budget : ≤ 32 pièces, ≤ 14 Neon."""
    p0, p1 = np.asarray(depart, float), np.asarray(arrivee, float)
    L = float(np.linalg.norm(p1 - p0))
    if L < 1.0:
        return {"emprise": (0.0, 0.0), "hauteur": 0.0}
    sag = float(fleche) * L

    def P(t):
        return p0 + (p1 - p0) * t - np.array([0.0, 4.0 * sag * t * (1 - t), 0.0])

    nseg = int(np.clip(round(L / 8.0), 6, 10))
    nb = int(np.clip(round(L * 0.80 / 8.0), 2, 8))
    with b.group("Guirlande"):
        for i in range(nseg):
            b.cyl_entre(tuple(P(i / nseg)), tuple(P((i + 1) / nseg)), 0.25, c("cordon"), name="Cordon", **CIEL)
        for j in range(nb):
            t = 0.10 + 0.80 * (j + 0.5) / nb
            col = c("n_coeur") if (j + variant) % 2 == 0 else c("n_lanterne")
            b.ball(tuple(P(t) - np.array([0.0, 0.35, 0.0])), 1.0, col, name="Lampion", **NEON)
    pts = np.array([P(t) for t in np.linspace(0, 1, 11)])
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    return {"emprise": (round(float(hi[0] - lo[0]), 1), round(float(hi[2] - lo[2]), 1)),
            "hauteur": round(float(hi[1] - lo[1]) + 2.0, 1), "portee": round(L, 1), "lampions": nb}
