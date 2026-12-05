"""Pièces du centre (dans le U du tapis) : échoppe (yatai) et demi-disque de vente, tronc à offrandes sous sa cloche,
masque d'oni de pierre, tableau d'ema des quêtes, podium octogonal, plaque d'apparition, torii (et grand torii de
l'esplanade), kiosques hexagonaux. STYLE.md § 4.F et § 4.0, SPECS.md § 7.

    python apercu.py assets.centre:stand_vente --res 1200x675 --samples 12
    python apercu.py assets.centre:portail --variant 1 --params '{"hauteur": 46, "ecart": 26, "lumiere": false}'

Poses : `plan.CENTRE` (carte.py : `with b.at((x, 0, z), yaw, group="Centre/<nom>")`) ; le grand torii est posé par
plan.MOBILIER (« Grand_Torii », centre.portail variante 1). Origine au centre de l'emprise, y = 0 sur la pelouse,
avant vers -Z local. Tout est vu de près : échelle d'un personnage de 5 studs (portes 7-8), formes franches, aucun
texte (noren, plaquettes d'ema, montant des torii : unis), aucun emblème.
- Studs sur les dessus praticables ou visibles des pièces Plastic (socles, dalles, gradins, toits, kasagi) ; jamais
  sur le Neon, les boules, les ellipsoïdes ni les petites pièces décoratives.
- Neon : `collide=False`, `shadow=False` ; une lumière (PointLight) au plus par lanterne qui « émet », et seulement
  si le paramètre `lumiere` n'est pas False (plafonds : plan.LUMIERES_FONCTION).
- Collisions franches pour ce que l'on touche (socles, comptoir, poteaux, piliers) ; détails < 2 studs sans
  collision ni ombre.
- Aucune face confondue (contrôle kit.faces_confondues sur chaque pièce posée) : chaque détail posé sur une face
  dépasse de 0,02 à 0,1, deux dalles voisines n'ont jamais le même dessus.
"""

from __future__ import annotations

import math

import numpy as np

import plan
from kit import lumiere, rot_z, shade
from palette import LUMIERES, c

PETIT = {"collide": False, "shadow": False}
NEON = {"material": "Neon", "collide": False, "shadow": False}


# =====================================================================================================================
# Outils communs
# =====================================================================================================================

def _lum(params, nom="lanterne", portee=16.0, luminosite=1.3):
    """Réglage de lumière (palette.LUMIERES[nom]) ou None si le paramètre `lumiere` vaut False."""
    if params.get("lumiere", True) is False:
        return None
    return lumiere(LUMIERES[nom], portee, luminosite)


def _u(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _tri_droit(b, V, u1, L1, u2, L2, n, t, couleur, *, studs=True, **kw):
    """Triangle rectangle plein (WedgePart) d'orientation quelconque : angle droit en V, côtés V → V + u1·L1 et
    V → V + u2·L2 (u1 ⟂ u2), face triangulaire « Right » dans le plan (V, u1, u2) tournée vers `n` (studs), épaisseur
    `t` vers -n. 1 pièce."""
    V, u1, u2, n = np.asarray(V, float), _u(u1), _u(u2), _u(n)
    assert abs(u1 @ u2) < 1e-6 and abs(n @ u1) < 1e-6 and abs(n @ u2) < 1e-6, (u1, u2, n)
    if np.cross(n, u1) @ (-u2) < 0:          # repère direct : X = n, Y = u1, Z = -u2 avec X × Y = Z
        u1, u2, L1, L2 = u2, u1, L2, L1
    R = np.column_stack([n, u1, -u2])
    ctr = V + u1 * L1 / 2 + u2 * L2 / 2 - n * t / 2
    return b.part("wedge", (t, L1, L2), ctr, R, couleur, studs=("Right",) if studs else (),
                  name=kw.pop("name", "Pan"), **kw)


def _triangle(b, A, B, C, n, t, couleur, **kw) -> list:
    """Triangle quelconque plein (face vers n) : 2 triangles rectangles de part et d'autre de la hauteur issue du
    sommet opposé au plus long côté. 2 pièces."""
    P = [np.asarray(A, float), np.asarray(B, float), np.asarray(C, float)]
    _, i = max((np.linalg.norm(P[(k + 1) % 3] - P[k]), k) for k in range(3))
    U, W, S = P[i], P[(i + 1) % 3], P[(i + 2) % 3]
    base = W - U
    Lb = float(np.linalg.norm(base))
    tt = float((S - U) @ base) / Lb
    H = U + base / Lb * tt
    h = float(np.linalg.norm(S - H))
    out = []
    for (Q, L) in ((U, tt), (W, Lb - tt)):
        if L >= 0.1 and h >= 0.1:
            out.append(_tri_droit(b, H, Q - H, L, S - H, h, n, t, couleur, **dict(kw)))
    return out


def _trapeze(b, O0, O1, I1, I0, n, t, couleur, *, decal=0.02, **kw) -> list:
    """Trapèze plan symétrique plein (bord long O0-O1, bord court I0-I1 parallèle) : bloc rectangulaire au milieu et
    deux triangles rectangles aux bouts, posés `decal` plus haut le long de n (aucune face confondue). Face vers n
    (studs), épaisseur t. 3 pièces."""
    O0, O1, I0, I1, n = (np.asarray(p, float) for p in (O0, O1, I0, I1, n))
    n = _u(n)
    e = _u(O1 - O0)
    Q0 = O0 + e * float((I0 - O0) @ e)
    Q1 = O0 + e * float((I1 - O0) @ e)
    larg = float(np.linalg.norm(I1 - I0))
    prof = float(np.linalg.norm(I0 - Q0))
    R = np.column_stack([e, n, np.cross(e, n)])
    ctr = (I0 + I1 + Q0 + Q1) / 4 - n * t / 2
    nom = kw.pop("name", "Pan")
    out = [b.part("block", (larg, t, prof), ctr, R, couleur, studs=("Top",), name=nom, **dict(kw))]
    for (Q, O, I) in ((Q0, O0, I0), (Q1, O1, I1)):
        L1 = float(np.linalg.norm(O - Q))
        if L1 >= 0.1:
            out.append(_tri_droit(b, Q + n * decal, O - Q, L1, I - Q, prof, n, t, couleur, name=nom, **dict(kw)))
    return out


def _corne(b, base, sens, taille=2.0, couleur=None, n=2, rayon=None):
    """Corne d'ivoire recourbée (coin d'avant-toit, STYLE § 4.0) : n segments qui sortent en diagonale puis se
    relèvent (15°, puis +32° par segment), une boule à chaque joint. 2 n pièces."""
    couleur = couleur or c("ivoire")
    sx, sz = sens
    d = np.array([sx, 0.0, sz], float)
    d /= np.linalg.norm(d)
    p = np.asarray(base, float)
    r = rayon or max(0.22, taille * 0.16)
    for i in range(n):
        a = math.radians(15 + 32 * i)
        v = d * math.cos(a) + np.array([0, 1.0, 0]) * math.sin(a)
        q = p + v * taille * (0.55 - 0.1 * i)
        b.cyl_entre(p, q, r, couleur, name="Corne", **PETIT)
        b.ball(q, r, couleur, name="Corne", **PETIT)
        p, r = q, max(0.12, r * 0.72)


def _toit_r1(b, x0, x1, z0, z1, y, h, *, tuile=None, tuile_cote=None, faitage=None, rive=None, releve=0.22,
             jupe=0.45, n_corne=2, cornes_arriere=False):
    """Toit R1-rue (STYLE § 4.0) : croupe à coins relevés, jupe douce (4 coins à studs, deux tons), pans raides
    jusqu'au faîtage, cœur, faîtage à studs ; planche de rive claire à bouts relevés sur la face avant seulement ;
    2 cornes d'ivoire à l'avant (n_corne segments). ≈ 19 pièces. Renvoie le dessus du faîtage."""
    t = tuile or c("tuile")
    tc = tuile_cote or c("tuile_claire")
    ft = faitage or c("faitage")
    rv = rive or c("rive")
    W, D = x1 - x0, z1 - z0
    a = min(W, D) * 0.22
    h1, h2 = h * jupe, h * (1 - jupe)
    xi0, xi1, zi0, zi1 = x0 + a, x1 - a, z0 + a, z1 - a
    with b.group("Toit"):
        b.wedge((x0, y, z0), (x1, y + h1, zi0), t, down="-z", studs="top", name="Jupe")
        b.wedge((x0, y, zi1), (x1, y + h1, z1), t, down="+z", studs="top", name="Jupe")
        b.wedge((x0, y, zi0), (xi0, y + h1, zi1), tc, down="-x", studs="top", name="Jupe")
        b.wedge((xi1, y, zi0), (x1, y + h1, zi1), tc, down="+x", studs="top", name="Jupe")
        ya = y + h1
        zm = (zi0 + zi1) / 2
        b.wedge((xi0 - 0.6, ya, zi0), (xi1 + 0.6, ya + h2, zm), tc, down="-z", studs="top", name="Pan")
        b.wedge((xi0 - 0.6, ya, zm), (xi1 + 0.6, ya + h2, zi1), tc, down="+z", studs="top", name="Pan")
        b.box((xi0 + 0.05, y + 0.05, zi0 + 0.05), (xi1 - 0.05, ya + 0.02, zi1 - 0.05), shade(t, 0.8), name="Coeur")
        b.box((xi0 - 1.2, ya + h2 - 0.9, zm - 0.8), (xi1 + 1.2, ya + h2 + 0.7, zm + 0.8), ft, studs="top",
              name="Faitage")
        # rive avant : 3 morceaux, bouts relevés de releve × h
        dy = h * releve
        k = W * 0.2
        pts = [(x0 - 0.3, dy), (x0 + k, 0.0), (x1 - k, 0.0), (x1 + 0.3, dy)]
        for i in range(3):
            (ua, ya_), (ub, yb_) = pts[i], pts[i + 1]
            ext = 0.25 if i == 1 else 0.0
            b.bloc_entre((ua - ext, y + ya_ + 0.1, z0 - 0.15), (ub + ext, y + yb_ + 0.1, z0 - 0.15),
                         0.5 + 0.06 * i, 0.6 + 0.02 * (i % 2), rv, haut=(0, 0, -1), studs="none", name="Rive",
                         **PETIT)
        coins = [(x0, z0, -1, -1), (x1, z0, 1, -1)]
        if cornes_arriere:
            coins += [(x0, z1, -1, 1), (x1, z1, 1, 1)]
        for (cx, cz, sx, sz) in coins:
            _corne(b, (cx, y + dy + 0.3, cz), (sx, sz), taille=max(1.4, h * 0.42), n=n_corne)
    return ya + h2 + 0.7


def _auvent_r2(b, x0, x1, z0, z1, y, h, *, tuile=None, dessous=None, releve=0.9, ep=0.45):
    """Auvent à un pan (R2, hisashi) : coin à studs qui descend vers l'avant (-Z), dessous sombre, rive claire en 3
    morceaux à bouts relevés. 5 pièces."""
    t = tuile or c("tuile")
    with b.group("Auvent"):
        b.wedge((x0, y, z0), (x1, y + h, z1), t, down="-z", studs="top", name="Hisashi")
        b.box((x0 + 0.2, y - ep, z0 + 0.15), (x1 - 0.2, y + 0.02, z1 - 0.06), dessous or shade(c("bois_sombre"), 0.9),
              name="Sous_face")
        k = (x1 - x0) * 0.16
        pts = [(x0 - 0.2, releve), (x0 + k, 0.0), (x1 - k, 0.0), (x1 + 0.2, releve)]
        for i in range(3):
            (ua, ya_), (ub, yb_) = pts[i], pts[i + 1]
            b.bloc_entre((ua, y + ya_ + 0.05, z0 - 0.12), (ub, y + yb_ + 0.05, z0 - 0.12), 0.45 + 0.05 * i,
                         0.5 + 0.02 * (i % 2), c("rive"), haut=(0, 0, -1), studs="none", name="Rive", **PETIT)
    return y + h


def _chochin(b, pos, r=0.8, h=1.8, corps=None, lum=None, cordon=0.0, name="Chochin"):
    """Lampion de papier (chōchin) suspendu au point `pos` : (cordon), chapeau et culot noirs, corps Neon (porte la
    lumière). 3 pièces (+1 avec cordon). Renvoie le bas du culot."""
    x, y, z = pos
    noir = c("noir_lanterne")
    if cordon > 0:
        b.boxc((x, y - cordon / 2, z), (0.14, cordon, 0.14), c("cordon"), name="Cordon", **PETIT)
    yt = y - cordon
    b.cyl((x, yt - 0.15, z), r * 0.62, 0.3, noir, name="Chapeau", **PETIT)
    b.cyl((x, yt - 0.3 - h / 2, z), r, h, corps or c("n_lanterne"), name=name, lumiere=lum, **NEON)
    b.cyl((x, yt - 0.3 - h - 0.15, z), r * 0.62, 0.3, noir, name="Culot", **PETIT)
    return yt - 0.6 - h


def _poteau_lampion(b, x, z, y0=0.0, hauteur=6.4, bras=1.3, sens=(0.0, -1.0), r=0.62, h=1.4, lum=None,
                    poteau=None):
    """Poteau à potence et lampion pendu (4 pièces) : poteau sombre, bras, lampion (chapeau, corps Neon, culot)
    accroché au bout du bras, côté `sens`."""
    pc = poteau or c("bois_sombre")
    b.cyl((x, y0 + hauteur / 2, z), 0.26, hauteur, pc, name="Poteau")
    sx, sz = sens
    xb, zb = x + sx * bras, z + sz * bras
    b.bloc_entre((x - sx * 0.2, y0 + hauteur - 0.35, z - sz * 0.2), (xb + sx * 0.15, y0 + hauteur - 0.35, zb + sz * 0.15),
                 0.28, 0.28, pc, name="Bras", **PETIT)
    _chochin(b, (xb, y0 + hauteur - 0.5, zb), r=r, h=h, lum=lum)


def _boite_octogone(b, apo, y0, y1, couleur, *, studs=True, name="Octogone", **kw) -> list:
    """Octogone régulier plein (côtés face à ±X, ±Z et aux diagonales ; entre plats = 2 apo) : un bloc sur toute la
    largeur en X, deux blocs qui le prolongent en Z (sans recouvrement), 4 coins posés à plat. 7 pièces."""
    A = float(apo)
    h = A * math.tan(math.pi / 8)
    st = "top" if studs else ()
    out = [b.box((-A, y0, -h), (A, y1, h), couleur, studs=st, name=name, **kw),
           b.box((-h, y0 + 0.01, h), (h, y1 - 0.01, A), couleur, studs=st, name=name, **kw),
           b.box((-h, y0 + 0.01, -A), (h, y1 - 0.01, -h), couleur, studs=st, name=name, **kw)]
    haut = np.array([0.0, 1.0, 0.0])
    for sx in (-1, 1):
        for sz in (-1, 1):
            V = np.array([sx * h, y1 + 0.01, sz * h])
            out.append(_tri_droit(b, V, (sx, 0, 0), A - h, (0, 0, sz), A - h, haut, y1 - y0 + 0.02, couleur, studs=studs,
                                  name=name, **kw))
    return out


def _zone_locale():
    """Centre de la zone de vente dans le repère du stand (plan.ZONE_VENTE moins la pose du stand, yaw compris)."""
    v, zv = plan.CENTRE["Vente"], plan.ZONE_VENTE
    dx, dz = zv["x"] - v["x"], zv["z"] - v["z"]
    y = math.radians(v.get("yaw", 0))
    return (dx * math.cos(y) - dz * math.sin(y), dx * math.sin(y) + dz * math.cos(y))


# =====================================================================================================================
# Stand de vente (yatai) et demi-disque de vente
# =====================================================================================================================

def stand_vente(b, variant=0, **params):
    """Échoppe ambulante (yatai) : charrette de bois à deux roues, comptoir, toit violet R1-rue à cornes, noren unis,
    3 chōchin (les deux du bord portent les lumières) ; derrière, un pan de rangement ; devant (nord), demi-disque de
    vente (plan.ZONE_VENTE) en secteurs de gravier à bordure de laque rouge, 4 poteaux à lampion. Emprise
    28 × 24 (+ le demi-disque), ≤ 16 de haut. ≤ 100 pièces, ≤ 8 Neon, 2 lumières."""
    W = float(params.get("largeur", plan.CENTRE["Vente"]["emprise"][0]))
    D = float(params.get("profondeur", plan.CENTRE["Vente"]["emprise"][1]))
    rz = float(params.get("rayon_zone", plan.ZONE_VENTE["rayon"]))
    zx, zz = params.get("centre_zone", _zone_locale())
    bois, bois_s, bois_c = c("bois"), c("bois_sombre"), c("bois_clair")
    rouge = c("laque_rouge")
    # -- demi-disque de vente : 8 secteurs de dalles (2 triangles rectangles chacun), deux tons alternés, dessus
    #    0,20 / 0,22 (+0,01 pour la seconde moitié d'un secteur) ; bordure de laque rouge (8 segments, dessus ≤ 0,3)
    n_s = 8
    with b.group("ZoneVente"):
        C0 = np.array([zx, 0.0, zz])
        for k in range(n_s):
            a0, a1 = math.pi * k / n_s, math.pi * (k + 1) / n_s
            P0 = C0 + np.array([rz * math.cos(a0), 0, -rz * math.sin(a0)])
            P1 = C0 + np.array([rz * math.cos(a1), 0, -rz * math.sin(a1)])
            M = (P0 + P1) / 2
            col = shade(c("gravier"), 1.08) if k % 2 else c("gravier")
            for j, P in enumerate((P0, P1)):
                y1 = 0.20 + 0.02 * (k % 2) + 0.01 * j
                _tri_droit(b, M + np.array([0, y1, 0]), P - M, float(np.linalg.norm(P - M)), C0 - M,
                           float(np.linalg.norm(C0 - M)), (0, 1, 0), y1 + 0.05, col, name="Dalle")
        b.anneau((zx, 0.12, zz), rz + 0.55, 0.32, rouge, 2 * n_s, axe="y", arc=180, depart=0, section="plat",
                 largeur=1.1, studs="top", name="Bordure")
        # 4 poteaux à lampion sur la bordure (20°, 70°, 110°, 160°), lampion pendu vers l'intérieur du demi-disque
        for k, deg in enumerate((20, 70, 110, 160)):
            a = math.radians(deg)
            x, z = zx + (rz + 0.55) * math.cos(a), zz - (rz + 0.55) * math.sin(a)
            _poteau_lampion(b, x, z, y0=0.25, hauteur=7.4, bras=1.35, sens=(-math.cos(a), math.sin(a)), r=0.88,
                            h=2.0)
    # -- dalle sombre sous la charrette (derrière le diamètre du demi-disque)
    zc0, zc1 = zz + 0.1, min(D / 2 - 0.7, zz + 10.8)          # arrière hors des joints de la pelouse (z 256)
    with b.group("Socle"):
        b.box((-W / 2 + 1.0, -0.05, zc0), (W / 2 - 1.0, 0.27, zc1), c("pierre_sombre"), studs="top", name="Socle")
    y_sol = 0.27
    # -- charrette : caisse, bande laquée, plinthe sombre, comptoir à studs (débord avant), pan de rangement arrière
    xc = 6.0                                   # demi-largeur de la caisse
    zf = zc0 + 2.0                             # face avant de la caisse
    zb = zc0 + 7.6                             # face arrière
    y_cpt = 3.4                                # dessus du comptoir (hauteur d'appui d'un personnage de 5)
    with b.group("Charrette"):
        b.box((-xc, 1.0, zf), (xc, y_cpt - 0.4, zb), bois, name="Caisse")
        b.box((-xc - 0.08, 0.97, zf - 0.08), (xc + 0.08, 1.6, zb + 0.08), bois_s, name="Plinthe")
        b.box((-xc - 0.1, 2.25, zf - 0.1), (xc + 0.1, 2.7, zf + 0.3), rouge, name="Bande", **PETIT)
        b.box((-xc - 0.8, y_cpt - 0.4, zf - 0.7), (xc + 0.8, y_cpt, zb + 0.4), bois_c, studs="top", name="Comptoir")
        # pan de rangement arrière (ferme l'échoppe vers le sud) et son étagère
        b.box((-xc - 0.2, y_cpt, zb - 0.35), (xc + 0.2, 8.6, zb + 0.05), bois_s, name="Fond")
        b.box((-xc + 0.3, 5.9, zb - 1.3), (xc - 0.3, 6.25, zb - 0.33), bois_c, studs="top", name="Etagere")
        # roues (jante sombre, moyeu laiton) et brancards vers l'arrière
        xr = xc + 1.3
        b.cyl((0, 2.25, zf + 3.4), 0.32, 2 * xr + 0.5, bois_s, axis="x", name="Essieu", **PETIT)
        for sx in (-1, 1):
            b.cyl((sx * xr, 2.25, zf + 3.4), 2.15, 0.55, bois_s, axis="x", name="Roue")
            b.cyl((sx * xr, 2.25, zf + 3.4), 0.62, 0.9, c("or"), axis="x", name="Moyeu", **PETIT)
            b.cyl_entre((sx * 4.2, 2.0, zb), (sx * 4.2, 1.1, min(zb + 3.4, D / 2 - 0.3)), 0.24, bois, name="Brancard",
                        **PETIT)
        # marchandises sur le comptoir : marmite, pile de bols laqués, petit tonneau
        b.cyl((-3.4, y_cpt + 0.5, zf + 1.6), 1.05, 1.0, c("noir_kasagi"), name="Marmite", **PETIT)
        b.cyl((-0.6, y_cpt + 0.32, zf + 1.2), 0.62, 0.64, rouge, name="Bols", **PETIT)
        b.cyl((3.3, y_cpt + 0.62, zf + 2.4), 0.75, 1.24, bois_c, name="Tonneau", **PETIT)
    # -- poteaux, toit R1-rue violet à cornes, traverse et noren unis, 3 chōchin devant les noren
    y_toit = 9.0
    xp = xc + 0.35
    zp0, zp1 = zf - 0.35, zb - 0.6
    with b.group("Poteaux"):
        for x in (-xp, xp):
            for z in (zp0, zp1):
                b.box((x - 0.25, y_sol, z - 0.25), (x + 0.25, y_toit + 0.1, z + 0.25), bois_s, name="Poteau")
        b.box((-xp - 0.3, y_toit - 0.55, zp0 - 0.3), (xp + 0.3, y_toit + 0.05, zp0 + 0.3), bois_s, name="Traverse")
    x0t, x1t = -xc - 2.4, xc + 2.4
    z0t, z1t = zf - 2.4, zb + 1.6
    haut = _toit_r1(b, x0t, x1t, z0t, z1t, y_toit + 0.05, 4.4, faitage=c("rive"))   # faîtage clair : silhouette
    with b.group("Noren"):
        for k in range(3):
            xa = -xp + 0.35 + k * (2 * xp - 0.7) / 3
            xb_ = xa + (2 * xp - 0.7) / 3 - 0.25
            b.box((xa, 6.5, zp0 - 0.08), (xb_, y_toit - 0.55, zp0 + 0.07), c("noren"), name="Noren", **PETIT)
    with b.group("Lampions"):
        for k, x in enumerate((-xc + 0.6, 0.0, xc - 0.6)):
            lum = _lum(params, "lanterne", 16, 1.3) if k != 1 else None
            _chochin(b, (x, y_toit + 0.1, z0t + 1.15), r=0.78, h=1.6, lum=lum)
    return {"emprise": (W, D), "hauteur": round(haut + 1.8, 2),
            "zone_vente": {"centre": (round(zx, 2), round(zz, 2)), "rayon": rz}}


# =====================================================================================================================
# Machine : tronc à offrandes (saisen-bako) sous la cloche et sa corde, portique couvert
# =====================================================================================================================

def machine(b, variant=0, **params):
    """Petit portique couvert (2 poteaux laqués sur pieds noirs, traverse, auvent R2 violet à rive claire) : cloche de
    bronze et sa corde rouge et blanche au-dessus d'un tronc à offrandes à lattes, sur un socle de pierre à deux
    gradins ; lanterne de bois sur poteau à côté (porte la lumière), shimenawa et papiers en zigzag unis. 12 × 10,
    ≤ 15. ≤ 50 pièces, ≤ 2 Neon, 1 lumière."""
    rouge, noir = c("laque_rouge"), c("noir_kasagi")
    bronze = shade(c("or"), 0.75)
    with b.group("Socle"):
        b.box((-5.5, 0.0, -4.5), (5.5, 0.5, 4.5), c("pierre_sombre"), studs="top", name="Socle")
        b.box((-4.3, 0.5, -2.4), (4.3, 1.0, 3.7), c("pierre"), studs="top", name="Gradin")
    y0 = 1.0
    xp, zp = 3.7, 1.9
    y_haut = 10.0
    with b.group("Portique"):
        for sx in (-1, 1):
            b.cyl((sx * xp, y0 + 0.35, zp), 0.62, 0.7, noir, studs="top", name="Pied")
            b.cyl((sx * xp, (y0 + 0.7 + y_haut) / 2, zp), 0.45, y_haut - y0 - 0.7, rouge, name="Poteau")
        b.box((-xp - 0.9, 7.4, zp - 0.3), (xp + 0.9, 8.0, zp + 0.3), rouge, name="Nuki")
        b.box((-xp - 1.1, y_haut - 0.02, zp - 0.75), (xp + 1.1, y_haut + 0.5, zp + 0.75), noir, name="Poutre")
    _auvent_r2(b, -5.6, 5.6, -1.9, 4.3, y_haut + 0.5, 1.6, dessous=c("laque_rouge_ombre"), releve=0.45)
    with b.group("Auvent"):
        b.box((-5.75, y_haut + 1.95, 3.75), (5.75, y_haut + 2.45, 4.45), c("rive"), studs="top", name="Faitage")
    # -- cloche (bronze) pendue sous l'auvent, corde torsadée rouge et blanche, gland
    zc = -0.6
    with b.group("Cloche"):
        b.boxc((0, y_haut + 0.0, zc), (0.18, 0.95, 0.18), c("cordon"), name="Attache", **PETIT)
        b.ball((0, 8.75, zc), 0.95, bronze, name="Cloche", **PETIT)
        b.cyl((0, 8.05, zc), 1.08, 0.42, shade(bronze, 0.85), name="Levre", **PETIT)
        pts = [(0, 7.85, zc), (0.12, 6.6, zc - 0.05), (-0.08, 5.3, zc), (0.1, 4.05, zc - 0.05), (0.0, 2.8, zc)]
        for k in range(4):
            b.cyl_entre(pts[k], pts[k + 1], 0.24, rouge if k % 2 == 0 else c("papier"), name="Corde", **PETIT)
        b.ball((0.0, 2.55, zc), 0.42, rouge, name="Gland", **PETIT)
    # -- tronc à offrandes : caisse, dessus sombre à 5 lattes claires, 2 bandes sombres devant
    with b.group("Tronc"):
        zt0, zt1 = 0.3, 3.0
        b.box((-2.6, y0, zt0), (2.6, 3.2, zt1), c("bois"), name="Tronc")
        b.box((-2.75, y0 - 0.03, zt0 - 0.1), (2.75, 1.45, zt1 + 0.1), c("bois_sombre"), name="Plinthe")
        b.box((-2.7, 2.55, zt0 - 0.12), (2.7, 2.85, zt0 + 0.1), c("bois_sombre"), name="Bande", **PETIT)
        for k in range(5):
            z = zt0 + 0.3 + k * (zt1 - zt0 - 0.6) / 4
            b.box((-2.45, 3.2, z - 0.17), (2.45, 3.48 + 0.03 * (k % 2), z + 0.17), c("bois_clair"), studs="top",
                  name="Latte", **PETIT)
    # -- shimenawa unie sur le nuki, deux papiers en zigzag (vierges)
    with b.group("Shimenawa"):
        b.cyl_entre((-xp - 0.6, 7.3, zp - 0.45), (xp + 0.6, 7.3, zp - 0.45), 0.26, shade(c("poignee"), 0.95),
                    name="Corde", **PETIT)
        for sx in (-1, 1):
            x = sx * 1.9
            b.box((x - 0.35, 6.2, zp - 0.55), (x + 0.35, 7.05, zp - 0.4), c("papier"), name="Shide", **PETIT)
            b.box((x - 0.05, 5.4, zp - 0.53), (x + 0.65, 6.25, zp - 0.38), c("papier"), name="Shide", **PETIT)
    # -- lanterne de bois (andon) sur poteau, devant à droite : porte la lumière
    xl, zl = 4.4, -3.4
    with b.group("Lanterne"):
        b.cyl((xl, 0.5 + 2.4, zl), 0.28, 4.8, c("bois_sombre"), name="Poteau")
        b.box((xl - 0.7, 5.1, zl - 0.7), (xl + 0.7, 5.35, zl + 0.7), c("bois_sombre"), name="Plateau", **PETIT)
        b.box((xl - 0.55, 5.35, zl - 0.55), (xl + 0.55, 6.75, zl + 0.55), c("n_papier"), name="Foyer",
              lumiere=_lum(params, "lanterne", 16, 1.3), **NEON)
        for dx in (-0.55, 0.55):
            for dz in (-0.55, 0.55):
                b.box((xl + dx - 0.12, 5.3, zl + dz - 0.12), (xl + dx + 0.12, 6.8, zl + dz + 0.12), c("bois_sombre"),
                      name="Montant", **PETIT)
        b.box((xl - 0.9, 6.75, zl - 0.9), (xl + 0.9, 7.05, zl + 0.9), noir, studs="top", name="Chapeau", **PETIT)
        b.wedge((xl - 0.9, 7.05, zl - 0.9), (xl + 0.9, 7.55, zl), noir, down="-z", name="Chapeau", **PETIT)
        b.wedge((xl - 0.9, 7.05, zl), (xl + 0.9, 7.55, zl + 0.9), noir, down="+z", name="Chapeau", **PETIT)
    return {"emprise": (12.0, 10.0), "hauteur": round(y_haut + 2.45, 2)}


# =====================================================================================================================
# Monument : masque d'oni de pierre sur socle à gradins (écho du crâne de l'île à l'échelle humaine)
# =====================================================================================================================

def _bezier(p0, p1, p2, p3, t):
    p0, p1, p2, p3 = (np.asarray(p, float) for p in (p0, p1, p2, p3))
    s = 1 - t
    return s ** 3 * p0 + 3 * s * s * t * p1 + 3 * s * t * t * p2 + t ** 3 * p3


def _croc(b, x, y_base, y_pointe, demi, z_avant, ep, couleur):
    """Croc pointu dans le plan de la face (triangle isocèle de base 2·demi, vers le haut ou vers le bas) : 2
    triangles rectangles. Face avant en z_avant (vers -Z), épaisseur ep vers +Z."""
    n = (0, 0, -1)
    V = (x, y_base, z_avant)
    up = (0, 1 if y_pointe > y_base else -1, 0)
    L2 = abs(y_pointe - y_base)
    for sx in (-1, 1):
        _tri_droit(b, V, (sx, 0, 0), demi, up, L2, n, ep, couleur, studs=False, name="Croc", **PETIT)


def monument(b, variant=0, hauteur=19.0, **params):
    """Masque d'oni de pierre (face `crane` rouge, pommettes, nez et lèvre `crane_eclaire`, sourcils froncés sombres,
    petits yeux peints #C8401E en SmoothPlastic, jamais Neon, défenses et crocs `dent`, cornes noires à pointe d'ivoire)
    sur un socle à 3 gradins de pierre à studs ; brasero bas devant (lumière, éclaire le masque d'en bas), shimenawa et
    papiers unis devant le gradin du haut. Avant vers -Z local (la carte le tourne vers l'apparition). 22 × 22, ≤ 20
    (hauteur ≤ 20 imposée). ≤ 110 pièces, ≤ 2 Neon (brasero), 1 lumière."""
    H = min(float(hauteur), 20.0)
    k = min(1.0, (H - 3.0) / 16.27)                 # échelle du masque : pointe des cornes = hauteur (≤ 20)
    cr, ce, cs = c("crane"), c("crane_eclaire"), c("crane_sommet")
    ps, pc, pi = c("pierre_sombre"), c("pierre"), c("pierre_inlay")
    with b.group("Socle"):
        b.box((-11, 0.0, -11), (11, 1.0, 11), ps, studs="top", name="Gradin")
        b.box((-8, 1.0, -8), (8, 2.0, 7.5), pc, studs="top", name="Gradin")
        b.box((-6.6, 2.0, -4.6), (6.6, 3.0, 4.4), ps, studs="top", name="Gradin")
        b.box((-10.4, 0.96, -11.08), (10.4, 1.06, -10.35), pi, studs="top", name="Nez", **PETIT)
        b.box((-7.4, 1.96, -8.08), (7.4, 2.06, -7.35), pi, studs="top", name="Nez", **PETIT)
    y0 = 3.0

    def Y(v):
        return y0 + v * k

    def S(v):
        return v * k
    zf = -S(3.2)                               # plan de la face
    with b.group("Masque"):
        b.box((-S(5.0), y0, -S(2.4)), (S(5.0), Y(11.6), S(3.4)), cs, studs="top", name="Noyau")
        b.box((-S(3.7), Y(2.3), -S(2.55)), (S(3.7), Y(4.5), -S(2.3)), c("bouche_fond"), name="Bouche")
        b.box((-S(4.4), y0 - 0.03, -S(3.6)), (S(4.4), Y(2.4), S(3.0)), cr, studs="top", name="Machoire")
        b.box((-S(5.6), Y(4.4), zf), (S(5.6), Y(10.4), S(3.2)), cr, studs="top", name="Face")
        for sx in (-1, 1):
            b.wedge((sx * S(5.6), Y(4.9), -S(2.6)), (sx * S(6.6), Y(10.4), S(3.0)), shade(cr, 0.9),
                    down="+x" if sx > 0 else "-x", studs="top", name="Tempe")
        b.box((-S(4.95), Y(10.4), -S(2.8)), (S(4.95), Y(11.8), S(3.0)), cr, studs="top", name="Front")
        b.box((-S(3.8), Y(11.8), -S(2.0)), (S(3.8), Y(12.6), S(2.6)), cs, studs="top", name="Crane")
        b.box((-S(2.4), Y(12.6), -S(1.2)), (S(2.4), Y(13.3), S(1.9)), shade(cs, 1.1), studs="top", name="Crane")
        # sourcils froncés (bouts intérieurs plus bas), sombres
        for sx in (-1, 1):
            b.part("block", (S(4.6), S(1.1), S(0.9)), (sx * S(2.75), Y(9.45), zf - S(0.25)), rot_z(sx * 16), cs,
                   studs=("Top",), name="Sourcil")
        # yeux : orbite sombre, halo et œil Neon (bouts extérieurs relevés)
        for sx in (-1, 1):
            R = rot_z(sx * 14)
            ex, ey = sx * S(2.55), Y(8.15)
            b.part("ellipsoid", (S(3.2), S(2.0), S(0.6)), (ex, ey, zf - S(0.05)), R, c("bouche_fond"), name="Orbite",
                   **PETIT)
            # yeux PEINTS (SmoothPlastic, pas de Neon) : le crâne du ciel reste le seul visage aux yeux qui brillent
            b.part("ellipsoid", (S(2.5), S(1.45), S(0.6)), (ex, ey, zf - S(0.14)), R, c("laque_rouge_ombre"),
                   name="Halo", material="SmoothPlastic", **PETIT)
            b.part("ellipsoid", (S(1.5), S(0.8), S(0.6)), (ex, ey + S(0.05), zf - S(0.24)), R, "#C8401E",
                   name="Oeil", material="SmoothPlastic", **PETIT)
        # pommettes, nez camus, narines, lèvre supérieure (lueur peinte : crane_eclaire)
        for sx in (-1, 1):
            b.ellipsoid((sx * S(3.5), Y(6.1), zf - S(0.05)), (S(3.4), S(2.0), S(1.4)), ce, name="Pommette", **PETIT)
        b.wedge((-S(1.15), Y(5.0), zf - S(1.25)), (S(1.15), Y(7.9), zf + S(0.1)), ce, down="-z", name="Nez")
        for sx in (-1, 1):
            b.ball((sx * S(1.2), Y(5.45), zf - S(0.55)), S(0.72), ce, name="Narine", **PETIT)
        b.box((-S(3.0), Y(4.2), zf - S(0.3)), (S(3.0), Y(5.0), -S(2.4)), ce, studs="top", name="Levre")
        # dents : rangée haute, rangée basse, crocs du haut, défenses du bas (hors de la lèvre)
        b.box((-S(1.15), Y(3.65), zf - S(0.05)), (S(1.15), Y(4.22), -S(2.5)), c("dent"), name="Dents", **PETIT)
        b.box((-S(2.6), Y(2.38), -S(3.5)), (S(2.6), Y(2.9), -S(2.9)), c("dent"), name="Dents", **PETIT)
        for sx in (-1, 1):
            _croc(b, sx * S(1.75), Y(4.21), Y(2.95), S(0.48), zf - S(0.12), S(0.6), c("dent"))
            _croc(b, sx * S(3.55), Y(2.38), Y(5.35), S(0.58), -S(3.95), S(0.7), c("dent"))
        # cornes en croissant : 5 segments (base brune, noir, pointe d'ivoire), boule à chaque joint
        for sx in (-1, 1):
            P0 = (sx * S(3.6), Y(10.6), S(0.3))
            P1 = (sx * S(8.2), Y(10.9), S(0.1))
            P2 = (sx * S(9.2), Y(15.2), -S(0.3))
            P3 = (sx * S(6.9), Y(16.05), -S(0.7))
            m = 5
            prev = None
            for i in range(m + 1):
                t = i / m
                p = _bezier(P0, P1, P2, P3, t)
                r = S(1.3 * (1 - t) ** 0.8 + 0.22)
                col = c("corne_base") if i <= 1 else (c("corne") if i <= 2 else c("ivoire"))
                if prev is not None:
                    b.cyl_entre(prev[0], p, (prev[1] + r) / 2, col, name="Corne", **PETIT)
                    if i < m:
                        b.ball(tuple(p), r, col, name="Corne", **PETIT)
                prev = (p, r)
    # -- brasero de pierre devant le socle (lumière basse : éclaire le masque d'en bas)
    with b.group("Brasero"):
        zb = -9.4
        b.cyl((0, 1.35, zb), 0.55, 0.7, ps, name="Pied")
        b.cyl((0, 1.95, zb), 1.25, 0.5, pc, studs="top", name="Vasque")
        b.cyl((0, 2.25, zb), 0.95, 0.2, c("n_coeur"), name="Braise", lumiere=_lum(params, "lanterne", 20, 2.0),
              **NEON)
        b.ellipsoid((0, 2.85, zb), (1.1, 1.5, 1.1), c("n_lanterne"), name="Flamme", **NEON)
    # -- shimenawa unie devant le gradin du haut, 3 papiers en zigzag vierges
    with b.group("Shimenawa"):
        corde = shade(c("poignee"), 0.95)
        pts = [(-6.75, 3.0, -4.85), (0.0, 2.78, -4.95), (6.75, 3.0, -4.85)]
        for i in range(2):
            b.cyl_entre(pts[i], pts[i + 1], 0.28, corde, name="Corde", **PETIT)
        for x in (-3.6, 0.0, 3.6):
            yb = 2.62 if x == 0 else 2.7
            b.box((x - 0.42, yb - 0.5, -5.1), (x + 0.42, yb + 0.02, -4.96), c("papier"), name="Shide", **PETIT)
            b.box((x + 0.02, yb - 1.0, -5.12), (x + 0.84, yb - 0.48, -4.98), c("papier"), name="Shide", **PETIT)
    return {"emprise": (22.0, 22.0), "hauteur": round(Y(16.05) + S(0.22), 2)}


# =====================================================================================================================
# Tableau d'ema (quêtes) : cadre de bois à auvent, plaquettes vierges
# =====================================================================================================================

def panneau_quetes(b, variant=0, **params):
    """Tableau d'ema : cadre de laque rouge (deux poteaux sur dés de pierre, deux lisses, traverse basse), face de
    papier clair `papier` (lisible de nuit), 12 plaquettes de bois VIERGES pendues en 2 rangées (légèrement de
    travers), auvent R2 violet à rive claire. 12 × 4, ≤ 12. ≤ 27 pièces."""
    bs_, bc = c("bois_sombre"), c("bois_clair")
    with b.group("Cadre"):
        for sx in (-1, 1):
            b.box((sx * 5.4 - 0.65, 0.0, -0.8), (sx * 5.4 + 0.65, 0.7, 0.8), c("pierre_sombre"), studs="top",
                  name="De")
            b.box((sx * 5.4 - 0.3, 0.7, -0.3), (sx * 5.4 + 0.3, 9.25, 0.3), c("laque_rouge"), name="Poteau")
        b.box((-5.1, 2.6, 0.12), (5.1, 8.7, 0.42), c("papier"), name="Fond")
        b.box((-5.25, 2.25, -0.32), (5.25, 2.6, 0.5), c("laque_rouge"), name="Traverse")
        for y in (5.25, 7.95):
            b.box((-5.25, y, -0.32), (5.25, y + 0.32, 0.12), c("laque_rouge"), name="Lisse")
    rng = np.random.default_rng(int(params.get("graine", 5)) + variant)
    with b.group("Plaquettes"):
        for row, y_haut in enumerate((8.15, 5.45)):          # haut des plaquettes : au milieu de la lisse
            for i in range(6):
                x = -4.1 + i * 1.64
                ang = float(rng.uniform(-6, 6))
                col = bc if (i + row) % 2 == 0 else shade(bc, 1.2)         # bois clair sur le papier : lisibles
                b.part("block", (1.32, 1.05, 0.16), (x, y_haut - 0.525, -0.42), rot_z(ang), col, name="Ema", **PETIT)
    _auvent_r2(b, -6.4, 6.4, -1.7, 1.3, 9.25, 1.2, dessous=shade(bs_, 0.9), releve=0.8)
    return {"emprise": (12.8, 3.0), "hauteur": round(9.25 + 1.2 + 0.05, 2)}


# =====================================================================================================================
# Podium octogonal (vitrine du jeu) : centre Ø 20 libre
# =====================================================================================================================

def podium(b, variant=0, diametre=38.0, **params):
    """Podium octogonal de pierre à deux gradins (entre plats = diametre ; studs), liseré de pierre claire sur le bord
    du gradin haut, 8 poteaux de garde-corps laqués rouges coiffés d'une petite lanterne Neon `n_papier`, lisses
    rouges sur 6 côtés (passages au nord et au sud). Rien au-dessus du dessus (2,0) dans r 10
    (plan.VITRINE_RAYON_LIBRE). ≤ 70 pièces, 8 Neon, 0 lumière."""
    A = float(diametre) / 2
    A2 = A - 2.0
    libre = float(plan.VITRINE_RAYON_LIBRE)
    with b.group("Gradins"):
        _boite_octogone(b, A, 0.0, 1.0, c("pierre_sombre"), name="Gradin")
        _boite_octogone(b, A2, 0.98, 2.0, c("pierre"), name="Plateau")
    # bandeau de laque rouge sur le chant du plateau (8 barres, 0,03 hors du chant) : l'anneau rouge se lit de loin
    with b.group("Bandeau"):
        Rb = (A2 + 0.16) / math.cos(math.pi / 8)
        cb = [(Rb * math.cos(math.radians(22.5 + 45 * i)), -Rb * math.sin(math.radians(22.5 + 45 * i)))
              for i in range(8)]
        for i in range(8):
            (xa, za), (xb, zb) = cb[i], cb[(i + 1) % 8]
            b.bloc_entre((xa, 1.5 + 0.02 * (i % 2), za), (xb, 1.5 + 0.02 * (i % 2), zb), 0.26, 0.62,
                         c("laque_rouge"), haut=(0, 1, 0), name="Bandeau", **PETIT)
    # liseré octogonal de pierre claire (bord du plateau, hors du centre libre) : 8 barres, dessus alternés
    with b.group("Lisere"):
        Rl = (A2 - 1.3) / math.cos(math.pi / 8)
        coins = [(Rl * math.cos(math.radians(22.5 + 45 * i)), -Rl * math.sin(math.radians(22.5 + 45 * i)))
                 for i in range(8)]
        for i in range(8):
            (xa, za), (xb, zb) = coins[i], coins[(i + 1) % 8]
            y = 2.06 + 0.03 * (i % 2)
            b.bloc_entre((xa, y - 0.05, za), (xb, y - 0.05, zb), 0.7, 0.12 + 0.03 * (i % 2), c("pierre_inlay"),
                         studs="top", name="Lisere", **PETIT)
    # poteaux aux 8 coins (rayon des coins du plateau - 1), lanternes Neon ; lisses sauf au nord et au sud
    Rp = A2 / math.cos(math.pi / 8) - 1.1
    pts = []
    with b.group("GardeCorps"):
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            x, z = Rp * math.cos(a), -Rp * math.sin(a)
            pts.append((x, z))
            b.box((x - 0.45, 2.0, z - 0.45), (x + 0.45, 4.3, z + 0.45), c("laque_rouge"), name="Poteau")
            b.box((x - 0.62, 4.3, z - 0.62), (x + 0.62, 5.75, z + 0.62), c("n_papier"), name="Lanterne", **NEON)
            b.box((x - 0.9, 5.75, z - 0.9), (x + 0.9, 6.1, z + 0.9), c("noir_kasagi"), studs="top",
                  name="Chapeau", **PETIT)
            b.ball((x, 6.4, z), 0.36, c("or"), name="Giboshi", **PETIT)
        for i in range(8):
            if i in (1, 5):                      # côtés nord et sud (normales -Z et +Z) : passages
                continue
            (xa, za), (xb, zb) = pts[i], pts[(i + 1) % 8]
            ua = np.array([xb - xa, 0, zb - za])
            ua /= np.linalg.norm(ua)
            pa = np.array([xa, 3.35, za]) + ua * 0.4
            pb = np.array([xb, 3.35, zb]) - ua * 0.4
            b.bloc_entre(pa, pb, 0.35, 0.35, c("laque_rouge"), name="Lisse", **PETIT)
    assert Rl - 0.35 > libre
    return {"emprise": (2 * A, 2 * A), "hauteur": 2.0, "hauteur_poteaux": 6.76, "rayon_libre": libre}


# =====================================================================================================================
# Plaque d'apparition
# =====================================================================================================================

def apparition(b, variant=0, rayon=4.0, **params):
    """Disque de pierre (r `rayon`) sur un anneau de laque rouge et un liseré sombre, anneau intérieur d'or autour
    d'un centre de pierre (sans motif), 4 lanternes de sol (oki-dōrō, ≤ 1,9) sur l'anneau ; une lumière au centre (portée 16,
    1,2). Ø 2 rayon + 2, ≤ 3. ≤ 40 pièces, 4 Neon, 1 lumière."""
    r = float(rayon)
    with b.group("Plaque"):
        for k, (rr, y1, col, nom) in enumerate(((r + 1.0, 0.2, "pierre_sombre", "Lisere"),
                                                 (r + 0.6, 0.3, "laque_rouge", "Anneau"),
                                                 (r, 0.42, "pierre", "Disque"),
                                                 (r * 0.62, 0.46, "or", "Cercle"),            # anneau d'or
                                                 (r * 0.36, 0.5, "pierre", "Centre"))):
            y0 = -0.02 * k                     # dessous décalés : aucun disque du dessous dans le même plan
            b.cyl((0, (y0 + y1) / 2, 0), rr, y1 - y0, c(col), studs="top", name=nom)
    with b.group("Lanternes"):
        for i in range(4):
            a = math.radians(45 + 90 * i)
            x, z = (r + 0.3) * math.cos(a), -(r + 0.3) * math.sin(a)
            b.cyl((x, 0.45, z), 0.42, 0.3, c("pierre"), studs="top", name="Base")
            b.box((x - 0.36, 0.6, z - 0.36), (x + 0.36, 1.28, z + 0.36), c("n_papier"), name="Foyer", **NEON)
            b.box((x - 0.58, 1.28, z - 0.58), (x + 0.58, 1.52, z + 0.58), c("pierre_sombre"), studs="top",
                  name="Chapeau", **PETIT)
            b.ball((x, 1.66, z), 0.2, c("pierre"), name="Hoju", **PETIT)
    if params.get("lumiere", True) is not False:
        b.point_lumineux((0, 2.4, 0), lumiere(LUMIERES["lanterne"], 16, 1.2), name="Lumiere")
    return {"emprise": (2 * r + 2, 2 * r + 2), "hauteur": 1.86}


# =====================================================================================================================
# Torii (myōjin) : portail du centre (v0) et grand torii de l'esplanade (v1)
# =====================================================================================================================

def portail(b, variant=0, hauteur=26.0, ecart=14.0, lumiere=True, **params):
    """Torii myōjin (STYLE § 4.0) : piliers ronds `laque_rouge` sur pieds `noir_kasagi`, bagues noires en tête,
    nuki à 0,70 H qui traverse les piliers, montant central court et VIERGE, shimaki rouge sous un kasagi noir de 3
    pièces aux bouts relevés (studs dessus). v0 : deux lampions sur poteaux au pied, devant (2 lumières si
    `lumiere`). v1 (grand torii, H 46, écart 26, lumiere=False) : + shimenawa unie (corde épaisse en segments) et 4
    papiers en zigzag vierges ; mêmes lampions, sans lumière. Emprise au sol (ecart + 6) × 4 (le kasagi déborde en
    hauteur). Paramètres en plus : `lampions` (True), `corde` (défaut : v1), `chochin_nuki` (défaut : v0 : deux
    grands chōchin pendus sous le nuki, 2 lumières de plus). v0 ≤ 32 pièces et 4 Neon, v1 ≤ 40 et 2 Neon."""
    H, S = float(hauteur), float(ecart)
    lum_ok = lumiere is not False and params.get("lumiere", True) is not False
    lampions = params.get("lampions", True)
    chochin_nuki = params.get("chochin_nuki", variant == 0)
    corde = params.get("corde", variant == 1)
    rouge, noir = c("laque_rouge"), c("noir_kasagi")
    r = 0.08 * S + 0.15
    hp = max(1.0, 0.045 * H)                   # pieds (kamebara)
    y_sh = 0.80 * H                            # dessous du shimaki = tête des piliers
    with b.group("Torii"):
        for sx in (-1, 1):
            x = sx * S / 2
            b.cyl((x, hp / 2, 0), r * 1.28, hp, noir, studs="top", name="Pied")
            b.cyl((x, (hp + y_sh) / 2, 0), r, y_sh - hp + 0.04, rouge, name="Pilier")
            b.cyl((x, y_sh - 0.026 * H, 0), r * 1.1, 0.04 * H, noir, name="Bague", **PETIT)
        yn = 0.70 * H
        en = 0.075 * H
        b.boxc((0, yn, 0), (S * 1.5, en, 1.45 * r), rouge, name="Nuki")
        b.boxc((0, (yn + en / 2 + y_sh) / 2, 0), (0.95 * r, y_sh - yn - en / 2 + 0.04, 1.1 * r), rouge,
               name="Montant")
        es = 0.065 * H
        b.boxc((0, y_sh + es / 2, 0), (S * 1.62, es, 2.2 * r), rouge, name="Shimaki")
        yk = y_sh + es
        ek = 0.065 * H
        L = S * 1.95
        lm = L * 0.6
        b.boxc((0, yk + ek / 2, 0), (lm, ek, 2.7 * r), noir, studs="top", name="Kasagi")
        for sx in (-1, 1):
            p0 = np.array([sx * (lm / 2 - 0.4), yk + ek / 2, 0])
            p1 = np.array([sx * L / 2, yk + ek / 2 + 0.065 * H, 0])
            b.bloc_entre(p0, p1, 2.7 * r + 0.08, ek + 0.06, noir, studs="top", name="Kasagi")
    if corde:
        with b.group("Shimenawa"):
            rc = max(0.35, 0.065 * S)
            yc = yn - en / 2 - rc * 0.9
            fl = 0.045 * H
            n = 6
            prev = None
            for i in range(n + 1):
                x = -S / 2 + r * 0.6 + (S - 1.2 * r) * i / n
                u = (x + S / 2 - 0.6 * r) / (S - 1.2 * r)
                p = np.array([x, yc - fl * 4 * u * (1 - u), -0.2 * r])
                if prev is not None:
                    b.cyl_entre(prev, p, rc, shade(c("poignee"), 0.95), name="Corde", **PETIT)
                prev = p
            for x in (-0.3 * S, -0.1 * S, 0.1 * S, 0.3 * S):
                u = (x + S / 2 - 0.6 * r) / (S - 1.2 * r)
                yb = yc - fl * 4 * u * (1 - u) - rc * 0.8
                w, hh = 0.045 * S, 0.06 * H
                b.box((x - w, yb - hh, -0.2 * r - 0.08), (x + w, yb, -0.2 * r + 0.08), c("papier"), name="Shide",
                      **PETIT)
                b.box((x - 0.2 * w, yb - 2 * hh, -0.2 * r - 0.1), (x + 1.8 * w, yb - hh + 0.05, -0.2 * r + 0.06),
                      c("papier"), name="Shide", **PETIT)
    if chochin_nuki:
        # deux grands chōchin pendus sous le nuki, entre les piliers : le torii du centre se lit de loin (point
        # focal du fond de la vue d'apparition)
        with b.group("Chochin"):
            for sx in (-1, 1):
                lum = lumiere_lanterne_centre(22, 1.5) if lum_ok else None
                _chochin(b, (sx * S / 4, yn - en / 2, 0.0), r=0.055 * H, h=0.1 * H, lum=lum, cordon=0.06 * H)
    if lampions:
        with b.group("Lampions"):
            ech = max(1.0, H / 30.0)                 # lampions à l'échelle du torii (grand torii : × 1,5)
            ht = min(8.2 * ech, 0.3 * H + 0.4)
            for sx in (-1, 1):
                xl = sx * (S / 2 + 1.28 * r + 1.4 * ech)
                lum = lumiere_lanterne_centre(18, 1.4) if lum_ok else None
                _poteau_lampion(b, xl, 0.4, y0=-0.03, hauteur=ht, bras=1.35 * ech, sens=(0.0, -1.0), r=0.9 * ech,
                                h=1.95 * ech, lum=lum, poteau=c("bois_sombre"))
    return {"emprise": (S + 6.0, 4.0), "hauteur": round(yk + ek + 0.065 * H + 0.03, 2), "ecart": S}


def lumiere_lanterne_centre(portee, luminosite):
    return lumiere(LUMIERES["lanterne"], portee, luminosite)


# =====================================================================================================================
# Kiosque hexagonal (deux, au nord du U)
# =====================================================================================================================

def kiosque(b, variant=0, largeur=20.0, hauteur=24.0, **params):
    """Pavillon hexagonal : socle rond de pierre à studs, plancher de planches, 6 poteaux laqués rouges ; toit
    hexagonal à profil creux (jupe douce de 6 trapèzes à studs + pyramide raide de 6 triangles lisses), 6 rives
    claires, 6 cornes d'ivoire aux coins, fleuron d'or ; une lanterne pendue au centre (lumière). Un côté plat face à
    -Z (entrée). v0 toit `laque_rouge`, v1 `tuile`. Hexagone dans largeur², hauteur. ≤ 60 pièces, ≤ 4 Neon,
    1 lumière."""
    Wd, H = float(largeur), float(hauteur)
    kh = H / 24.0
    if variant % 2 == 0:
        jupe, pyr = c("laque_rouge"), shade(c("laque_rouge"), 0.86)
    else:
        jupe, pyr = c("tuile"), c("tuile_claire")
    Re = 0.45 * Wd                              # rayon des coins de l'avant-toit
    Ri = 0.30 * Wd                              # rayon des coins du haut de la jupe
    Rp = 0.34 * Wd                              # rayon des poteaux
    y_e, y_i, y_a = 10.6 * kh, 12.6 * kh, 21.4 * kh
    t = 0.5
    phis = [math.radians(60 * i) for i in range(6)]

    def coin(R, phi, y):
        return np.array([R * math.cos(phi), y, -R * math.sin(phi)])
    with b.group("Socle"):
        b.cyl((0, 0.6, 0), 0.41 * Wd, 1.2, c("pierre_sombre"), studs="top", name="Socle")
    y_pl = 1.2
    with b.group("Poteaux"):
        for phi in phis:
            P = coin(Rp, phi, 0)
            y_top = y_e + (Re - Rp) / (Re - Ri) * (y_i - y_e) - 0.25
            b.cyl((P[0], (y_pl + y_top) / 2, P[2]), 0.42, y_top - y_pl, c("laque_rouge"), name="Poteau")
    A = np.array([0.0, y_a, 0.0])
    with b.group("Toit"):
        for i in range(6):
            p0, p1 = phis[i], phis[(i + 1) % 6]
            O0, O1 = coin(Re, p0, y_e), coin(Re, p1, y_e)
            I0, I1 = coin(Ri, p0, y_i), coin(Ri, p1, y_i)
            n = np.cross(O1 - O0, I0 - O0)
            n = n / np.linalg.norm(n) * (1 if n[1] > 0 else -1)
            _trapeze(b, O0, O1, I1, I0, n, t, jupe, name="Jupe")
            m = np.cross(I1 - I0, A - I0)
            m = m / np.linalg.norm(m) * (1 if m[1] > 0 else -1)
            M = (I0 + I1) / 2 + m * 0.04            # 0,04 au-dessus du bord haut de la jupe (aucune face confondue)
            pente = (A - (I0 + I1) / 2) / np.linalg.norm(A - (I0 + I1) / 2)
            # seconde moitié décalée de 0,03 vers le haut et de 0,05 vers la première (elles se recouvrent : leurs
            # faces de la médiane ne sont plus dans le même plan) ; pentes raides sans studs
            e_b = (I1 - I0) / np.linalg.norm(I1 - I0)
            for j, Q in enumerate((I0, I1)):
                _tri_droit(b, M + ((m + pente) * 0.03 - e_b * 0.05) * j, Q - (I0 + I1) / 2,
                           float(np.linalg.norm(Q - (I0 + I1) / 2)) + 0.05 * j, A - (I0 + I1) / 2,
                           float(np.linalg.norm(A - (I0 + I1) / 2)), m, t, pyr, studs=False, name="Pyramide")
            # rive claire le long de l'avant-toit (dessus alternés de 0,03), cornes d'ivoire aux coins
            h_out = np.array([n[0], 0, n[2]])
            h_out /= np.linalg.norm(h_out)
            e = (O1 - O0) / np.linalg.norm(O1 - O0)
            dy = 0.03 * (i % 2)
            b.bloc_entre(O0 - e * 0.35 + h_out * 0.12 + np.array([0, -0.25 + dy, 0]),
                         O1 + e * 0.35 + h_out * 0.12 + np.array([0, -0.25 + dy, 0]), 0.75, 0.32, c("rive"),
                         haut=tuple(h_out), studs="none", name="Rive", **PETIT)
            d = np.array([math.cos(p0), 0.0, -math.sin(p0)])
            base = coin(Re + 0.15, p0, y_e + 0.05)
            q1 = base + d * 1.25 + np.array([0, 0.45, 0])
            q2 = q1 + d * 0.35 + np.array([0, 1.35, 0])
            b.cyl_entre(base - d * 0.3, q1, 0.42, c("ivoire"), name="Corne", **PETIT)
            b.cyl_entre(q1 - (q1 - base) * 0.12, q2, 0.3, c("ivoire"), name="Corne", **PETIT)
    with b.group("Fleuron"):
        b.ball((0, y_a + 0.55, 0), 1.0, c("or"), name="Hoju", **PETIT)
    with b.group("Lanterne"):
        _chochin(b, (0, y_a - 0.6, 0), r=1.05, h=2.1, lum=_lum(params, "lanterne", 18, 1.4),
                 cordon=(y_a - 0.6) - 11.0 * kh)
    return {"emprise": (2 * Re, round(2 * Re * math.sin(math.radians(60)), 2)),
            "hauteur": round(y_a + 1.55, 2)}
