"""Falaises : pitons rocheux, amas à cascades, deux repères de milieu de côté et l'étang de l'esplanade.

Recettes : STYLE.md § 4.C (C1 piton, C3 amas rocheux, C7 repères katana et ombrelle) et § 4.E (E4 étang au pont rouge) ;
fiche : SPECS.md § 4. Roches en tranches de 2 blocs croisés tournés, à studs, deux tons `roche` / `roche_ombre`,
liserés clairs (`roche_claire`, ou `neige` sur la variante enneigée) en haut des ressauts (R4), mousse ou neige sur
les gradins. Repère de chaque pièce : origine au centre de l'emprise, au sol ; avant = -Z local (côté pelouse).

- piton(b, variant, hauteur, diametre, plateau, lumiere, neige, cascades) : socle des édifices de la couronne ; plateau
  carré de dalles sombres dont le dessus est EXACTEMENT à y = hauteur (l'édifice y est posé par la carte) ; lanterne
  de porte sous une niche côté pelouse (la lumière du pied de la pièce) ; 0-3 cascades.
- amas_rochers(b, variant, hauteur, diametre, cascades, neige) : 5 colonnes, sommet en pointe, cascades, pins,
  petit sanctuaire à torii sur le ressaut le plus haut (lumière), 4 niches chaudes côté pelouse.
- repere_katana(b, variant, hauteur, diametre) : piton bas et katana générique planté, penché vers l'arrière.
- repere_parasol(b, variant, hauteur, diametre) : piton et ombrelle rouge géante (wagasa) à couronne de lampions.
- etang_pont(b, variant, largeur, profondeur) : étang sur le sol de l'esplanade, pont rouge en dos d'âne le long de Z,
  fontaine à tête de komainu au bord -Z, nénuphars, lanternes de pierre et leurs reflets.

Variantes de roche : palette.SCHEMAS["roche"] (0 ardoise et mousse, 1 enneigée, 2 sombre du coin hanté).
Imports : kit, palette, numpy, math. Aucun texte, aucun emblème, aucun personnage (gardiens génériques).
"""
from __future__ import annotations

import math

import numpy as np

from kit import lumiere as _lumiere, rot_x, rot_y, rot_z, shade, mix

# ---------------------------------------------------------------------------------------------------------------
# Couleurs : palette de la carte (palette.py), avec des valeurs de repli (bible de style) si elle manque
# ---------------------------------------------------------------------------------------------------------------
_DEFAUTS = {
    "roche": "#5E7086", "roche_claire": "#7A8AA2", "roche_ombre": "#34404F", "mousse": "#4A6A3A",
    "neige": "#D6DEF4", "neige_ombre": "#A4B2DA", "pierre": "#B4AEC0", "pierre_sombre": "#4E4250",
    "pierre_inlay": "#CFC9DD", "acier": "#C8CCD8", "poignee": "#D8C8A0", "or": "#E2B04E",
    "laque_rouge": "#C8352E", "laque_rouge_ombre": "#8E2A26", "noir_kasagi": "#2A2430", "noir_lanterne": "#241A22",
    "cordon": "#201820", "bois": "#7E5A3C", "bois_sombre": "#4E3628", "bois_clair": "#A87E52",
    "planche": "#A87E52", "planche_claire": "#B88E60", "tuile": "#6C3A86", "tuile_claire": "#80509C",
    "faitage": "#3E2850", "rive": "#CBC3E2", "ivoire": "#EDE3CC", "papier": "#F2E6CC", "cascade": "#BCD6EE",
    "ecume": "#DCE6F2", "eau": "#2E6A86", "eau_profonde": "#1F3A4E", "nenuphar": "#5E9A44", "sakura": "#F08CC0",
    "sakura_ombre": "#C8509A", "sakura_claire": "#FFB8DC", "prunier_clair": "#E85A78", "pin": "#2F5A3A",
    "pin_ombre": "#20402E", "pin_clair": "#4C7240", "tronc": "#5E4A3C", "dent": "#E2B48A",
    "n_lanterne": "#E8461E", "n_coeur": "#FFB347", "n_papier": "#FFD79A", "n_shoji": "#F2D7A6", "n_jade": "#A8E8C8",
    "n_reflet": "#E8C45A", "n_onibi": "#8FC8FF", "gravier": "#8A8498",
}
_LUM_DEFAUTS = {"lanterne": "#FF8A3D", "fenetre": "#FFB070", "jade": "#7FE0B8", "onibi": "#8FC8FF"}
_SCH_DEFAUTS = [
    {"roche": "roche", "claire": "roche_claire", "ombre": "roche_ombre", "mousse": "mousse", "plateau": "pierre_sombre"},
    {"roche": "roche", "claire": "roche_claire", "ombre": "roche_ombre", "mousse": "neige", "plateau": "pierre_sombre"},
    {"roche": "roche_ombre", "claire": "roche", "ombre": "roche_ombre*0.8", "mousse": "pierre_sombre",
     "plateau": "pierre_sombre"},
]
try:
    import palette as _palette
    COULEURS = {**_DEFAUTS, **{k: v for k, v in getattr(_palette, "P", {}).items() if isinstance(v, str)}}
    LUMIERES = {**_LUM_DEFAUTS, **getattr(_palette, "LUMIERES", {})}
    _SCH_ROCHE = list(getattr(_palette, "SCHEMAS", {}).get("roche", _SCH_DEFAUTS)) or _SCH_DEFAUTS
except Exception:                       # palette.py absente ou en cours d'écriture : valeurs de la bible
    COULEURS, LUMIERES, _SCH_ROCHE = dict(_DEFAUTS), dict(_LUM_DEFAUTS), _SCH_DEFAUTS

CASCADE_EAU = "#BED7F0"       # rideaux de cascade : bleu pâle mat (SmoothPlastic)
CASCADE_LUEUR = "#5C7698"     # filet lumineux de la cascade (Neon sombre)
CASCADE_BASSIN = "#2E4468"    # petit bassin au pied des cascades
VERMILLON = "#C8352E"         # laque vermillon du pont de l'étang
OUVERTURE = "#1E1620"        # fond des niches et grottes (petit accent sombre, exception R1)
CORDE = "#C9B27C"            # paille de la shimenawa (mélange poignée / bois clair)
NEON = {"material": "Neon", "collide": False, "shadow": False}
PETIT = {"collide": False, "shadow": False}


def C(nom):
    """Nom de la palette (ou « nom*f » : assombri / éclairci) → couleur du kit."""
    if isinstance(nom, tuple):
        return nom
    if nom.startswith("#"):
        return nom
    if "*" in nom:
        n, f = nom.split("*")
        return shade(C(n), float(f))
    return COULEURS[nom]


def _schema(variant: int) -> dict:
    s = _SCH_ROCHE[int(variant) % len(_SCH_ROCHE)]
    return {k: C(v) for k, v in s.items() if k != "nom"}


def _graine(*vals) -> np.random.Generator:
    return np.random.default_rng(abs(int(sum(round(float(v) * 37.0 * (i + 1)) for i, v in enumerate(vals)))) + 11)


# ---------------------------------------------------------------------------------------------------------------
# Géométrie des roches : tranches de blocs croisés et portée d'un rayon horizontal
# ---------------------------------------------------------------------------------------------------------------
def _sortie(bloc, x0, z0, ux, uz):
    """Distance à laquelle le rayon (x0, z0) + t (ux, uz) sort du bloc (cx, cz, yaw, w, d, ...) ; None s'il le rate."""
    cx, cz, yaw, w, d = bloc[:5]
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    px, pz = x0 - cx, z0 - cz
    lx, lz = px * c - pz * s, px * s + pz * c            # repère du bloc (rot_y(yaw) : X local = (c, -s))
    dx, dz = ux * c - uz * s, ux * s + uz * c
    t0, t1 = -1e9, 1e9
    for p, dd, h in ((lx, dx, w / 2), (lz, dz, d / 2)):
        if abs(dd) < 1e-9:
            if abs(p) > h:
                return None
        else:
            ta, tb = (-h - p) / dd, (h - p) / dd
            if ta > tb:
                ta, tb = tb, ta
            t0, t1 = max(t0, ta), min(t1, tb)
    if t1 < max(t0, 0.0):
        return None
    return t1


def _portee(blocs, x0, z0, ux, uz, y0, y1) -> float:
    """Plus grande sortie le long du rayon parmi les blocs qui croisent la tranche de hauteur [y0, y1]."""
    best = 0.0
    for bl in blocs:
        if bl[5] < y1 and bl[6] > y0:
            t = _sortie(bl, x0, z0, ux, uz)
            if t is not None:
                best = max(best, t)
    return best


def _colonne(b, blocs, cx, cz, y0, y1, rho0, rho1, n, rng, sch, *, liseres=True, liseré="claire", mousse=(),
             face_avant=False, avant_max=None, pointe=False, neige_pointe=False, nom="Roche"):
    """Colonne de roche : n tranches de 2 blocs presque carrés croisés (rayon circonscrit rho0 → rho1), deux tons
    alternés, studs dessus ; liseré clair épais en haut de chaque ressaut ; pads de mousse/neige sur les tranches
    `mousse` ; `face_avant` : le bloc 0 de la première tranche est aligné (face avant plane, pour une niche) ;
    `pointe` : la dernière tranche est un pic de 2 coins dos à dos. Renvoie [(ya, yb, rho)] et remplit `blocs`."""
    poids = rng.uniform(0.7, 1.3, n)                 # tranches de hauteurs inégales (silhouette moins régulière)
    hs = y0 + (y1 - y0) * np.concatenate(([0.0], np.cumsum(poids) / poids.sum()))
    out = []
    for i in range(n):
        t = i / max(1, n - 1)
        rho = rho0 + (rho1 - rho0) * t ** 0.75       # profil concave : pied de montagne, pas une tour
        ya, yb = float(hs[i]), float(hs[i + 1])
        if pointe and i == n - 1:
            # pic : 2 coins dos à dos (arête le long de Z local tourné), plus étroit que la tranche
            yaw = float(rng.uniform(-25, 25))
            w = rho * 1.25
            dd = rho * 1.1
            col = C("neige") if neige_pointe else sch["roche"]
            col2 = C("neige_ombre") if neige_pointe else sch["ombre"]
            hp = (yb - ya) * 1.9
            with b.at((cx, ya - 0.02, cz), yaw=yaw):
                b.wedge((-w / 2, 0, -dd / 2), (0, hp, dd / 2), col, down="-x", studs="top", name="Pic")
                b.wedge((0, 0.01, -dd / 2 + 0.03), (w / 2, hp - 0.01, dd / 2 - 0.03), col2, down="+x", studs="top",
                        name="Pic")
            blocs.append((cx, cz, yaw, w, dd, ya, ya + hp * 0.5))
            out.append((ya, ya + hp, rho))
            continue
        for k in range(2):
            yaw = float(rng.uniform(0, 90) + 45 * k)
            phi = math.radians(float(rng.uniform(36, 54)))
            # silhouette dentelée : au-dessus de 40 (hors de la règle du disque), tranches de largeur inégale et
            # décalées davantage ; en dessous, retrait seulement (jamais hors du rayon prévu)
            f_l = float(rng.uniform(0.76, 1.0)) if i > 0 else 1.0
            w, dd = 2 * rho * f_l * math.cos(phi), 2 * rho * f_l * math.sin(phi)
            jit = 0.20 if ya > 40.0 else 0.075
            ox, oz = (float(rng.uniform(-jit, jit)) * rho for _ in range(2))
            if face_avant and i == 0:            # pied à face avant plane (niche) : croix alignée, avant limité
                am = avant_max if avant_max else rho
                oz = 0.0
                if k == 0:
                    yaw, dd = 0.0, min(dd, 2 * am)
                else:
                    yaw, w = 90.0 + float(rng.uniform(-3, 3)), min(w, 2 * am * 0.96)
            col = sch["roche"] if (i + k) % 2 == 0 else sch["ombre"]
            hh = yb - ya + 0.04 * k
            b.boxc((cx + ox, (ya + yb) / 2, cz + oz), (w, hh, dd), col, yaw=yaw, studs="top", name=nom)
            blocs.append((cx + ox, cz + oz, yaw, w, dd, ya - 0.02 * k, yb + 0.02 * k))
            if k == 0 and liseres and i < n - 1:
                # liseré du ressaut : dalle claire épaisse sur le dessus du bloc 0 (dépasse de 0,15 sur les côtés)
                e = min(1.9, (yb - ya) * 0.35)
                b.boxc((cx + ox, yb + 0.06 - e / 2, cz + oz), (w + 0.9, e, dd + 0.9), sch[liseré], yaw=yaw,
                       studs="top", name="Lisere")
            if k == 1 and i in mousse and i < n - 1:
                # coussin de mousse / neige épais qui déborde du ressaut (lisible d'en bas, de nuit)
                sdx = float(rng.uniform(-0.22, 0.22)) * rho
                b.boxc((cx + ox * 0.5 + sdx, yb + 0.62, cz + oz * 0.5 - 0.2 * rho), (w * 0.8, 1.1, dd * 0.72),
                       sch["mousse"],
                       yaw=yaw + 20, studs="top", name="Mousse")
        out.append((ya, yb, rho))
    return out


def _corniche(blocs, cx, cz, ang, y):
    """Point d'une corniche à la hauteur y dans la direction `ang` (degrés depuis -Z vers +X) : entre la face de la
    tranche du dessus et le bord de celle du dessous (repli : 0,8 en retrait du bord)."""
    a = math.radians(ang)
    ux, uz = math.sin(a), -math.cos(a)
    r_haut = _portee(blocs, cx, cz, ux, uz, y + 0.3, y + 3.0)
    r_bas = _portee(blocs, cx, cz, ux, uz, y - 3.0, y - 0.3)
    r = (r_haut + r_bas) / 2 if r_bas - r_haut > 2.0 else r_bas - 1.0
    return cx + ux * r, cz + uz * r, max(0.0, r_bas - r_haut)


def _cote(rng, a_min, a_max):
    a = math.radians(float(rng.uniform(a_min, a_max)))
    return math.sin(a), -math.cos(a)            # angle compté depuis -Z (avant) vers +X


def _cascade(b, blocs, cx, cz, ang, y_haut, R, rng, *, largeur=6.0, sol=0.0):
    """Rideau de cascade opaque bleu pâle d'une encoche sombre jusqu'au sol, filet lumineux étroit (aucun Neon
    au-dessus de 120 de chute), grappe d'écume et petit bassin au pied ; direction `ang` (degrés depuis -Z vers +X),
    devant la roche (portée calculée), jamais hors du disque de rayon R. 9-10 pièces."""
    a = math.radians(ang)
    ux, uz = math.sin(a), -math.cos(a)
    rho_haut = _portee(blocs, cx, cz, ux, uz, y_haut - 1.5, y_haut + 0.5)
    rho = _portee(blocs, cx, cz, ux, uz, sol + 1.0, y_haut - 1.0) + 0.35
    rmax = R - 4.3 - math.hypot(cx, cz)
    rho = max(min(rho, rmax), rho_haut * 0.6)
    yaw = math.degrees(math.atan2(-ux, -uz))      # rot_y(yaw) · (0, 0, -1) = (ux, 0, uz)
    px, pz = cx + ux * rho, cz + uz * rho
    eau = CASCADE_EAU
    with b.at((px, sol, pz), yaw=yaw):
        # encoche : bloc sombre qui relie la roche au haut du rideau
        prof = max(1.2, rho - rho_haut + 1.6)
        b.box((-largeur * 0.62, y_haut - 1.6, -0.2), (largeur * 0.62, y_haut + 0.6, prof - 0.2), OUVERTURE,
              name="Encoche", **PETIT)
        # rideau en deux nappes (la seconde plus étroite et un peu en avant : l'eau se lit en volume)
        b.box((-largeur / 2, 0.3, -0.35), (largeur / 2, y_haut - 0.4, -0.05), eau, name="Cascade", collide=False)
        b.box((-largeur * 0.30, 0.35, -0.75), (largeur * 0.22, y_haut - 0.9, -0.40), shade(eau, 1.06),
              name="Cascade", collide=False)
        # filet central lumineux étroit et sombre (Neon atténué), seulement sur les chutes de 120 au plus
        if y_haut - sol <= 120.0:
            b.box((-largeur * 0.05 - 0.4, 0.4, -0.95), (largeur * 0.05 - 0.4, y_haut - 2.0, -0.78),
                  CASCADE_LUEUR, name="Cascade_lueur", **NEON)
        # petit bassin au pied (dalle sombre et margelle de pierre) et grappe d'écume
        b.cyl((0.0, sol + 0.23, -0.9), min(3.2, 0.55 * largeur), 0.36, CASCADE_BASSIN, name="Bassin", **PETIT)
        for k, (dx, dz, s) in enumerate(((-0.30, -1.0, 1.15), (0.28, -1.4, 1.0), (0.0, -2.0, 0.8),
                                         (-0.05, -0.6, 0.9))):
            b.ball((dx * largeur, 0.55 + 0.25 * k, dz), 1.2 * s + 0.08 * largeur, C("ecume"), name="Ecume", **PETIT)
    return rho


# ---------------------------------------------------------------------------------------------------------------
# Petits éléments : lampion, lanterne de pierre, torii, pin, sanctuaire, niche chaude
# ---------------------------------------------------------------------------------------------------------------
def _chochin(b, pos, r=0.9, h=2.0, corps="n_lanterne", lum=None, cordon=0.5):
    """Lampion suspendu (chōchin) : cordon, chapeau, corps Neon, culot. 4 pièces, 1 Neon (+ lumière)."""
    x, y, z = pos
    b.boxc((x, y - cordon / 2, z), (0.14, cordon, 0.14), C("cordon"), name="Cordon", **PETIT)
    yt = y - cordon
    b.cyl((x, yt - 0.16, z), r * 0.62, 0.32, C("noir_lanterne"), name="Chapeau", **PETIT)
    b.cyl((x, yt - 0.32 - h / 2, z), r, h, C(corps), name="Chochin", lumiere=lum, **NEON)
    b.cyl((x, yt - 0.32 - h - 0.16, z), r * 0.62, 0.32, C("noir_lanterne"), name="Culot", **PETIT)
    return yt - h - 0.64


def _toro(b, x, z, y0=0.0, k=1.0, lum=None, pierre="pierre"):
    """Lanterne de pierre (tōrō Kasuga) × k : 12 pièces, 1 Neon (+ lumière)."""
    ps = C(pierre)
    pd = shade(ps, 0.82)
    b.cyl((x, y0 + 0.4 * k, z), 1.3 * k, 0.8 * k, pd, studs="top", name="Kiso")
    b.cyl((x, y0 + 2.4 * k, z), 0.55 * k, 3.2 * k, ps, name="Sao")
    b.boxc((x, y0 + 4.25 * k, z), (2.4 * k, 0.5 * k, 2.4 * k), pd, studs="top", name="Chudai")
    yb = y0 + 4.5 * k
    hf = 1.7 * k
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        b.boxc((x + dx * 0.78 * k, yb + hf / 2, z + dz * 0.78 * k), (0.42 * k, hf, 0.42 * k), ps, name="Montant",
               **PETIT)
    b.boxc((x, yb + hf / 2, z), (1.3 * k, hf * 0.9, 1.3 * k), C("n_papier"), name="Foyer", lumiere=lum, **NEON)
    yr = yb + hf
    b.boxc((x, yr + 0.2 * k, z), (3.0 * k, 0.4 * k, 3.0 * k), pd, studs="top", name="Kasa")
    b.wedge((x - 1.4 * k, yr + 0.4 * k, z - 1.4 * k), (x + 1.4 * k, yr + 1.3 * k, z), ps, down="-z", studs="top",
            name="Kasa")
    b.wedge((x - 1.4 * k, yr + 0.4 * k, z), (x + 1.4 * k, yr + 1.3 * k, z + 1.4 * k), ps, down="+z", studs="top",
            name="Kasa")
    b.ball((x, yr + 1.55 * k, z), 0.42 * k, ps, name="Hoju", **PETIT)
    return yr + 1.9 * k


def _torii(b, cx, cz, H=12.0, S=None, y0=0.0, yaw=0.0, corde=False):
    """Torii myōjin : piliers rouges à pied noir, nuki traversant, poinçon nu, shimaki, kasagi noir à bouts relevés
    (studs). 10 pièces (+4 avec la corde)."""
    S = S or H / 1.75
    r = 0.08 * S + 0.15
    with b.at((cx, y0, cz), yaw=yaw):
        for sx in (-1, 1):
            b.cyl((sx * S / 2, 0.55, 0), r * 1.25, 1.1, C("noir_kasagi"), studs="top", name="Kamebara", **PETIT)
            b.cyl((sx * S / 2, (H * 0.86 + 1.1) / 2, 0), r, H * 0.86 - 1.1 + 0.02, C("laque_rouge"), name="Hashira")
        yn = H * 0.70
        b.boxc((0, yn, 0), (S * 1.55, 0.09 * H, 0.75 * r * 2), C("laque_rouge"), name="Nuki")
        b.boxc((0, (yn + H * 0.86) / 2, 0), (0.5 * r * 2, H * 0.86 - yn, 0.6 * r * 2), C("laque_rouge"),
               name="Gakuzuka")
        b.boxc((0, H * 0.86 + 0.04 * H, 0), (S * 1.75, 0.08 * H, 2.4 * r), C("laque_rouge"), name="Shimaki")
        yk = H * 0.94
        L = S * 2.1
        lm = L * 0.62
        ek = 0.085 * H
        b.boxc((0, yk + ek / 2, 0), (lm, ek, 2.9 * r), C("noir_kasagi"), studs="top", name="Kasagi")
        for sx in (-1, 1):
            p0 = np.array([sx * (lm / 2 - 0.3), yk + ek / 2, 0])
            p1 = np.array([sx * L / 2, yk + ek / 2 + 0.05 * H, 0])
            b.bloc_entre(p0, p1, 2.9 * r + 0.06, ek + 0.04, C("noir_kasagi"), studs="top", name="Kasagi")
        if corde:
            for i in range(4):
                xa, xb = -S / 2 + S * i / 4, -S / 2 + S * (i + 1) / 4
                sa = math.sin(math.pi * i / 4) * H * 0.025
                sb = math.sin(math.pi * (i + 1) / 4) * H * 0.025
                b.cyl_entre((xa, yn - 0.7 - sa, -0.3), (xb, yn - 0.7 - sb, -0.3), 0.3, CORDE, name="Shimenawa",
                            **PETIT)
    return H


def _pin(b, x, y, z, h, rng, neige=True):
    """Petit pin de corniche : tronc penché, 3 plateaux à studs (2 tons), calottes de neige. 4 pièces (7 enneigé)."""
    sx = float(rng.uniform(-1, 1))
    top = (x + sx * h * 0.18, y + h * 0.78, z + float(rng.uniform(-0.3, 0.3)) * h * 0.1)
    b.cyl_entre((x, y - 0.4, z), top, max(0.35, h * 0.06), C("tronc"), name="Tronc")
    for j in range(3):
        f = 1.0 - 0.27 * j
        yy = y + h * (0.42 + 0.22 * j)
        cxp = x + sx * h * 0.06 * (j + 1)
        w, d = h * 0.62 * f, h * 0.5 * f
        yaw = float(rng.uniform(0, 90))
        col = C("pin_ombre") if j == 0 else (C("pin") if j == 1 else C("pin_clair"))
        b.boxc((cxp, yy, z), (w, h * 0.12, d), col, yaw=yaw, studs="top", name="Plateau_pin", **PETIT)
        if neige:
            b.boxc((cxp + 0.1, yy + h * 0.06 + 0.18, z - 0.1), (w * 0.78, 0.4, d * 0.74), C("neige"), yaw=yaw + 7,
                   studs="top", name="Neige", **PETIT)


def _hokora(b, x, y, z, k=1.0, lum=None, yaw=0.0):
    """Petit sanctuaire de pierre et de bois, façade allumée (Neon derrière un barreau), toit violet à rive.
    9 pièces, 1 Neon (+ lumière)."""
    with b.at((x, y, z), yaw=yaw):
        b.box((-2.2 * k, 0, -1.8 * k), (2.2 * k, 0.9 * k, 1.8 * k), C("pierre"), studs="top", name="Socle")
        b.box((-1.5 * k, 0.9 * k, -1.2 * k), (1.5 * k, 3.6 * k, 1.3 * k), C("laque_rouge"), name="Hokora")
        b.box((-1.0 * k, 1.2 * k, -1.34 * k), (1.0 * k, 3.2 * k, -1.2 * k + 0.02), C("n_shoji"), name="Lueur",
              lumiere=lum, **NEON)
        b.box((-0.2 * k, 1.1 * k, -1.5 * k), (0.2 * k, 3.3 * k, -1.32 * k), C("bois_sombre"), name="Barreau", **PETIT)
        yr = 3.6 * k
        b.wedge((-2.1 * k, yr, -2.0 * k), (2.1 * k, yr + 1.5 * k, 0.05), C("tuile"), down="-z", studs="top",
                name="Toit")
        b.wedge((-2.1 * k + 0.03, yr + 0.03, -0.05), (2.1 * k - 0.03, yr + 1.5 * k, 2.0 * k), C("tuile_claire"), down="+z", studs="top",
                name="Toit")
        b.box((-2.4 * k, yr + 1.4 * k, -0.35 * k), (2.4 * k, yr + 1.9 * k, 0.35 * k), C("faitage"), studs="top",
              name="Faitage", **PETIT)
        b.bloc_entre((-2.3 * k, yr + 0.35 * k, -2.15 * k), (2.3 * k, yr + 0.35 * k, -2.15 * k), 0.35 * k, 0.45 * k,
                     C("rive"), haut=(0, 0, -1), studs="none", name="Rive", **PETIT)
        b.cyl((0, 0.03 + 0.25 * k, -2.6 * k), 0.9 * k, 0.5 * k, C("pierre_sombre"), studs="top", name="Marche")
    return y + 5.5 * k


def _niche(b, blocs, cx, cz, x, y, R, w=3.2, h=5.0, rng=None):
    """Niche chaude côté pelouse, taillée dans la roche : bloc de roche plan (front calculé devant la roche), cadre
    sombre, panneau Neon `n_shoji` derrière 2 barreaux sombres. 5 pièces, 1 Neon. Renvoie le z de la façade."""
    rho = max(_portee(blocs, x + dx, cz, 0.0, -1.0, y - h / 2, y + h / 2) for dx in (-w / 2 - 0.6, 0.0, w / 2 + 0.6))
    zf = cz - rho - 0.5
    zf = max(zf, -R + 0.6)
    b.box((x - w / 2 - 1.0, y - h / 2 - 1.0, zf), (x + w / 2 + 1.0, y + h / 2 + 1.3, zf + 3.5), C("roche_claire"),
          studs="top", name="Taille")
    b.box((x - w / 2 - 0.3, y - h / 2 - 0.3, zf - 0.12), (x + w / 2 + 0.3, y + h / 2 + 0.3, zf + 0.4), OUVERTURE,
          name="Cadre", **PETIT)
    b.box((x - w / 2, y - h / 2, zf - 0.28), (x + w / 2, y + h / 2, zf - 0.1), C("n_shoji"), name="Fenetre", **NEON)
    for dx in (-w / 6, w / 6):
        b.box((x + dx - 0.19, y - h / 2 - 0.05, zf - 0.5), (x + dx + 0.19, y + h / 2 + 0.05, zf - 0.27),
              C("bois_sombre"), name="Barreau", **PETIT)
    return zf


# =====================================================================================================================
# piton : socle rocheux des édifices de la couronne (C1)
# =====================================================================================================================
def piton(b, variant=0, hauteur=100.0, diametre=50.0, plateau=30.0, lumiere=True, neige=False, cascades=0,
          **params):
    """Piton rocheux en 5-6 tranches s'affinant d'environ 30 % ; plateau carré `plateau` de dalles sombres à studs
    dont le dessus est exactement à y = hauteur (l'édifice y est posé), liseré clair 0,3 plus bas ; âme pleine de
    rayon 0,3 diamètre (les guirlandes s'y accrochent) ; lanterne de porte sous une niche au pied, côté pelouse, qui
    porte la lumière ; 0-3 cascades opaques avec écume. Tout reste dans le disque Ø diametre.
    Variantes : 0 ardoise et mousse, 1 enneigée, 2 sombre (coin hanté). ≈ 50-65 pièces, 1 Neon, 1 lumière."""
    H, D, pl = float(hauteur), float(diametre), float(plateau)
    R = D / 2
    sch = _schema(variant)
    neigeux = bool(neige) or int(variant) % 3 == 1
    if neigeux:
        sch["claire"] = C("neige")
        sch["mousse"] = C("neige")
    rng = _graine(H, D, pl, variant, 3)
    blocs: list = []
    n = 6 if H >= 90 else 5
    rho0 = R * 0.925
    rho1 = min(rho0, max(0.62 * rho0, 0.58 * pl))     # le plateau déborde un peu : chapeau, pied évasé
    y_haut = H - 1.48                       # dessus des tranches : sous le liseré du plateau
    with b.group("Roche"):
        # âme pleine (rayon 0,3 D) : cachée dans les tranches, les guirlandes s'y accrochent
        b.cyl((0, 0.3 + H * 0.36, 0), 0.3 * D, H * 0.72, sch["ombre"], name="Ame")
        tr = _colonne(b, blocs, 0.0, 0.0, 0.0, y_haut, rho0, rho1, n, rng, sch, mousse=(1, 3) if not neigeux else (),
                      face_avant=bool(lumiere), avant_max=R - 4.0)
        # côtes verticales (cassent les strates) et blocs éboulés au pied, jamais devant la niche
        angles = [-128.0, -70.0, 72.0, 132.0, 178.0]
        rng.shuffle(angles)
        for k, a in enumerate(angles[:4]):
            ux, uz = math.sin(math.radians(a)), -math.cos(math.radians(a))
            hr = H * float(rng.uniform(0.34, 0.6))     # contreforts : pied évasé, silhouette de montagne
            rr = _portee(blocs, 0, 0, ux, uz, 0.5, hr * 0.5)
            w = float(rng.uniform(3.2, 4.8))
            rc = min(rr - 0.6, R - w * 0.75)
            col = sch["roche"] if k % 2 else sch["ombre"]
            b.boxc((ux * rc, hr / 2 - 0.05 - 0.03 * k, uz * rc), (w, hr, w * 0.8), col, yaw=-a + float(rng.uniform(-8, 8)),
                   studs="top", name="Cote")
        for k, a in enumerate((float(rng.uniform(-150, -40)), float(rng.uniform(40, 150)), float(rng.uniform(160, 200)))):
            ux, uz = math.sin(math.radians(a)), -math.cos(math.radians(a))
            s = float(rng.uniform(3.0, 5.0))
            rc = min(_portee(blocs, 0, 0, ux, uz, 0.2, 3.0) + s * 0.2, R - s * 0.72)
            b.boxc((ux * rc, s * 0.32 - 0.04 * k, uz * rc), (s, s * 0.7, s * 0.85), sch["roche"] if k != 1 else sch["claire"],
                   yaw=float(rng.uniform(0, 90)), studs="top", name="Eboulis")
    if int(variant) % 3 != 2 and n >= 5:
        with b.group("Pins"):              # un pin de corniche (enneigé sur la variante 1), jamais devant la niche
            a = float(rng.choice([-62.0, 64.0, 118.0]))
            x, z, _ = _corniche(blocs, 0.0, 0.0, a, tr[2][1])
            _pin(b, x, tr[2][1], z, min(11.0, 0.1 * H + 1.0), rng, neige=neigeux)
    with b.group("Plateau"):
        e = 1.2
        b.box((-pl / 2 - 0.6, H - 0.3 - e, -pl / 2 - 0.6), (pl / 2 + 0.6, H - 0.3, pl / 2 + 0.6), sch["claire"],
              studs="top", name="Lisere")
        b.box((-pl / 2, H - 1.4, -pl / 2), (pl / 2, H, pl / 2), sch["plateau"], studs="top", name="Plateau")
    if lumiere:
        with b.group("Lanterne"):
            # niche au pied, sur la face avant plane (bloc 0 de la première tranche, aligné)
            xn = 0.0
            zf = -max(_portee(blocs, xn + dx, 0.0, 0.0, -1.0, 0.0, 9.0) for dx in (-2.6, 0.0, 2.6))
            b.box((xn - 2.4, 0.02, zf - 0.12), (xn + 2.4, 7.4, zf + 4.0), OUVERTURE, name="Niche")
            b.box((xn - 2.9, 7.4, zf - 0.5), (xn + 2.9, 8.3, zf + 0.6), C("pierre"), studs="top", name="Linteau")
            b.wedge((xn - 3.4, 8.3, zf - 1.9), (xn + 3.4, 9.6, zf + 0.6), C("tuile"), down="-z", studs="top",
                    name="Auvent")
            b.bloc_entre((xn - 3.5, 8.45, zf - 2.0), (xn + 3.5, 8.45, zf - 2.0), 0.4, 0.5, C("rive"),
                         haut=(0, 0, -1), studs="none", name="Rive", **PETIT)
            _chochin(b, (xn, 8.3, zf - 1.3), r=1.05, h=2.3, lum=_lumiere(LUMIERES["lanterne"], 24.0, 1.8),
                     cordon=0.6)
            b.box((xn - 2.6, 0.03, zf - 1.6), (xn + 2.6, 0.5, zf + 0.2), C("pierre_sombre"), studs="top",
                  name="Marche")
    if lumiere and H >= 80 and int(cascades) <= 2 and int(variant) % 3 != 2:
        with b.group("Niches"):
            # fenêtre chaude taillée à mi-hauteur côté pelouse (un ermitage dans la roche) : de nuit, le piton n'est
            # plus une masse noire entre le pied et l'édifice
            xn = float(rng.choice([-1.0, 1.0])) * 0.22 * R
            _niche(b, blocs, 0.0, 0.0, xn, tr[2][1] + 4.0, R + 8.0)
    if cascades:
        with b.group("Cascades"):
            for k, a in enumerate((-58.0, 62.0, -122.0)[:max(0, min(3, int(cascades)))]):
                y_c = min(tr[-2][1] - 1.0, H * float(rng.uniform(0.55, 0.72)))
                _cascade(b, blocs, 0.0, 0.0, a + float(rng.uniform(-6, 6)), y_c, R, rng, largeur=7.0 - 0.6 * k)
    return {"emprise": (D, D), "hauteur": H, "sommet": H, "plateau": pl, "ame": round(0.3 * D, 3)}


# =====================================================================================================================
# amas_rochers : amas de colonnes à cascades, pins, sanctuaire (C3)
# =====================================================================================================================
def amas_rochers(b, variant=0, hauteur=150.0, diametre=50.0, cascades=2, neige=True, **params):
    """Amas de 5 colonnes (0,52-1,0 H) sur un socle commun, sommet en pointe (enneigé si `neige`), 2-3 rideaux de
    cascade jusqu'au sol avec écume, 3 pins de corniche, petit sanctuaire (hokora) et torii sur le ressaut le plus
    haut côté pelouse (lumière, portée 30), 4 niches chaudes de 3 × 5 côté pelouse. ≈ 150-170 pièces, 6 Neon."""
    H, D = float(hauteur), float(diametre)
    R = D / 2
    sch = _schema(variant)
    if int(variant) % 3 == 1:
        sch["claire"] = C("neige")
    rng = _graine(H, D, variant, 5)
    blocs: list = []
    yb0 = 0.12 * H
    with b.group("Roche"):
        _colonne(b, blocs, 0.0, 0.03 * R, 0.0, yb0, 0.88 * R, 0.82 * R, 2, rng, sch, mousse=(0,))
        cols = [  # (x, z, fraction de H, rayon circonscrit de base en R, tranches)
            (0.06 * R, 0.16 * R, 0.91, 0.50, 7),     # colonne maîtresse, pointe (le pic monte à ≈ H)
            (-0.44 * R, -0.10 * R, 0.72, 0.42, 5),   # avant gauche : sanctuaire au sommet
            (0.48 * R, -0.04 * R, 0.58, 0.42, 4),    # avant droite
            (0.30 * R, 0.50 * R, 0.84, 0.38, 5),     # arrière droite
            (-0.34 * R, 0.48 * R, 0.52, 0.36, 4),    # arrière gauche
        ]
        sommets = []
        for i, (x, z, f, r0, n) in enumerate(cols):
            rr0 = min(r0 * R, (R - math.hypot(x, z)) * 0.92)
            tr = _colonne(b, blocs, x, z, yb0 - 0.5 - 0.04 * i, f * H, rr0, rr0 * (0.42 if i == 0 else 0.62), n, rng, sch,
                          mousse=(1, 3) if i in (0, 1, 3) else (2,), pointe=(i == 0), neige_pointe=bool(neige) and i == 0)
            sommets.append((x, z, tr[-1][1], tr[-1][2]))
    # cascades sur les faces avant, entre les colonnes
    nc = max(0, min(3, int(cascades)))
    if nc:
        with b.group("Cascades"):
            for k, (ci, a) in enumerate(((1, -28.0), (2, 26.0), (0, -4.0))[:nc]):
                x, z, f, _, _ = cols[ci]
                y_c = f * H * (0.62 if ci else 0.5)
                _cascade(b, blocs, x, z, a, y_c, R - math.hypot(x, z) + math.hypot(x, z), rng, largeur=9.5 - 0.8 * k)
    with b.group("Niches"):
        for (x, y) in ((-0.40 * R, 0.07 * H + 3.0), (0.44 * R, 0.24 * H), (0.02 * R, 0.40 * H), (-0.46 * R, 0.52 * H)):
            if y + 4 > H * 0.98:
                continue
            _niche(b, blocs, 0.0, 0.0, x, y, R)
    with b.group("Pins"):
        for ci in (2, 3, 4):
            x, z, y, rho = sommets[ci]
            _pin(b, x + 0.1 * rho, y, z - 0.1 * rho, min(12.0, 0.08 * H + 2), rng, neige=bool(neige))
    with b.group("Sanctuaire"):
        x, z, y, rho = sommets[1]
        _hokora(b, x, y, z + 0.15 * rho, k=1.15, lum=_lumiere(LUMIERES["lanterne"], 30.0, 2.0))
        _torii(b, x, z - 0.42 * rho, H=7.0, y0=y - 0.05)
    return {"emprise": (D, D), "hauteur": H, "sommet": H, "ame": round(0.16 * D, 3)}


# =====================================================================================================================
# repere_katana : katana générique planté dans un piton (C7 est)
# =====================================================================================================================
def repere_katana(b, variant=0, hauteur=210.0, diametre=48.0, inclinaison=12.0, **params):
    """Piton bas (0,4 H) et katana générique planté, penché de `inclinaison` degrés vers l'arrière (+Z) : lame de
    13 × 140 (acier, fil pâle de 2, dos sombre), habaki, garde dorée à 4 lobes, poignée enroulée (losanges sombres),
    pommeau ; shimenawa et papiers vierges autour de la lame ; petit autel allumé au pied de la lame (lumière 2) ;
    torii et lanterne de pierre au pied côté pelouse (lumière 1) ; pins, cerisier, mousse. ≈ 190 pièces."""
    H, D = float(hauteur), float(diametre)
    R = D / 2
    sch = _schema(variant)
    rng = _graine(H, D, variant, 7)
    blocs: list = []
    hc = 0.40 * H
    zc = 0.14 * R
    with b.group("Roche"):
        rho0 = (R - zc) * 0.93
        tr = _colonne(b, blocs, 0.0, zc, 0.0, hc, rho0, rho0 * 0.62, 6, rng, sch, mousse=(1, 3))
        # rochers soulevés autour de la lame (la roche fendue)
        for k, a in enumerate((-35.0, 60.0, 150.0, -140.0)):
            ux, uz = math.sin(math.radians(a)), -math.cos(math.radians(a))
            s = float(rng.uniform(4.0, 6.0))
            p = (ux * 4.5, hc + s * 0.25, zc + uz * 4.5)
            b.part("block", (s, s * 0.8, s * 0.9), p, rot_y(-a) @ rot_x(18 + 6 * (k % 2)) @ rot_z(8 - 5 * k),
                   sch["roche"] if k % 2 else sch["claire"], studs="top", name="Fente")
        for k, a in enumerate((-110.0, 115.0, 175.0)):
            ux, uz = math.sin(math.radians(a)), -math.cos(math.radians(a))
            s = float(rng.uniform(3.5, 5.5))
            rc = min(_portee(blocs, 0, zc, ux, uz, 0.2, 3.0) + s * 0.2, R - s * 0.75 - math.hypot(0, zc))
            b.boxc((ux * rc, s * 0.3 - 0.03 * k, zc + uz * rc), (s, s * 0.6, s * 0.8), sch["roche"],
                   yaw=float(rng.uniform(0, 90)), studs="top", name="Eboulis")
    # --- le katana (repère de la lame : Y = axe, X = largeur, face plate vers -Z) -----------------------------
    t = math.radians(inclinaison)
    yb = hc - 0.5
    Lt = (H - yb) / math.cos(t)
    Lg = 0.245 * (Lt - 5.5)                  # poignée
    Lv = Lt - 5.5 - Lg                       # lame visible (garde 3 + pommeau 2,5)
    Lb = 140.0 - Lv                          # partie enfoncée dans la roche
    W, E = 13.0, 2.6
    with b.group("Katana"):
        with b.at((0.0, yb, zc), rot=rot_x(inclinaison)):
            b.box((-W / 2, -8.0, -E / 2), (W / 2, Lv - 0.5, E / 2), C("acier"), name="Lame")
            b.box((-W / 2 + 2.5, -Lb, -E / 2 + 0.4), (W / 2 - 2.5, -7.0, E / 2 - 0.4), shade(C("acier"), 0.8),
                  name="Lame_enfoncee", **PETIT)
            b.box((W / 2 - 2.1, -6.0, -E / 2 - 0.06), (W / 2 + 0.1, Lv - 3.9, E / 2 + 0.06), mix(C("acier"), "#FFFFFF", 0.55),
                  name="Fil")
            b.box((-W / 2 - 0.1, -6.0, -E / 2 - 0.04), (-W / 2 + 1.0, Lv - 3.9, E / 2 + 0.04), shade(C("acier"), 0.62),
                  name="Dos")
            b.box((-W / 2 + 3.4, -6.0, -E / 2 - 0.08), (-W / 2 + 3.8, Lv - 4.5, E / 2 + 0.08), shade(C("acier"), 0.8),
                  name="Arete", **PETIT)
            b.box((-W / 2 - 0.4, Lv - 4.0, -E / 2 - 0.45), (W / 2 + 0.4, Lv, E / 2 + 0.45), shade(C("or"), 0.86),
                  name="Habaki")
            # garde (tsuba) à 4 lobes, dans le plan perpendiculaire à la lame
            yg = Lv + 1.5
            b.cyl((0, yg, 0), 9.6, 3.0, shade(C("or"), 0.62), name="Tsuba")
            for i, (lx, lz) in enumerate(((7.4, 5.0), (-7.4, 5.0), (7.4, -5.0), (-7.4, -5.0))):
                b.cyl((lx, yg + 0.02 * i, lz), 7.0, 2.6, C("or"), name="Tsuba")
            # poignée : fuchi, âme claire, losanges sombres devant et derrière, kashira
            y0 = Lv + 3.0
            b.box((-5.3, y0, -3.2), (5.3, y0 + 2.4, 3.2), shade(C("or"), 0.86), name="Fuchi")
            y1 = y0 + Lg - 2.5
            b.box((-4.7, y0 + 2.4, -2.6), (4.7, y1, 2.6), C("poignee"), name="Tsuka")
            nd = max(3, int((y1 - y0 - 3.0) / 5.0))
            pas = (y1 - y0 - 2.4) / nd
            for i in range(nd):
                yy = y0 + 2.4 + pas * (i + 0.5)
                for sz in (-1, 1):
                    b.part("block", (3.9, 3.9, 0.3), (0, yy, sz * 2.72), rot_z(45), C("bois_sombre"), name="Losange",
                           **PETIT)
            b.box((-5.2, y1, -3.1), (5.2, y1 + 2.6, 3.1), C("noir_kasagi"), name="Kashira")
            b.ellipsoid((0, y1 + 2.6, 0), (9.6, 2.6, 5.4), shade(C("or"), 0.86), name="Kashira", **PETIT)
            # shimenawa autour de la lame, au ras de la roche, et papiers en zigzag vierges
            ys = 5.0
            pts = [(-W / 2 - 1.0, ys, -E / 2 - 1.0), (W / 2 + 1.0, ys + 0.6, -E / 2 - 1.0),
                   (W / 2 + 1.0, ys + 0.6, E / 2 + 1.0), (-W / 2 - 1.0, ys, E / 2 + 1.0)]
            for i in range(4):
                b.cyl_entre(pts[i], pts[(i + 1) % 4], 1.0, CORDE, name="Shimenawa", **PETIT)
            for xx in (-3.6, 0.6, 4.8):
                yy = ys + 0.3 * (xx + 6.5) / 13 - 1.0
                b.box((xx - 0.6, yy - 2.2, -E / 2 - 2.15), (xx + 0.6, yy, -E / 2 - 2.0), C("papier"), name="Shide",
                      **PETIT)
                b.box((xx - 0.1, yy - 4.2, -E / 2 - 2.15), (xx + 1.1, yy - 2.1, -E / 2 - 2.0), C("papier"),
                      name="Shide", **PETIT)
    # --- autel au pied de la lame (lumière 2), sur le dessus du piton, côté pelouse ------------------------------
    with b.group("Autel"):
        za = zc - 6.4
        ya = tr[-1][1] - 0.02
        _hokora(b, 0.0, ya, za, k=1.05, lum=_lumiere(LUMIERES["lanterne"], 30.0, 2.0))
        for sx in (-1, 1):
            b.cyl((sx * 4.0, ya + 0.9, za - 1.0), 0.45, 1.8, C("n_coeur"), name="Bougie", **NEON)
    # --- au pied, côté pelouse : torii, lanterne de pierre (lumière 1), escalier ---------------------------------
    with b.group("Pied"):
        zt = -R + 3.2
        _torii(b, 0.0, zt, H=13.0, corde=True)
        _toro(b, -6.2, -R + 7.0, y0=0.03, k=1.25, lum=_lumiere(LUMIERES["lanterne"], 24.0, 1.8))
        rf = _portee(blocs, 0, zc, 0.0, -1.0, 0.5, 4.0)
        b.box((-3.0, 0.03, zc - rf - 2.2), (3.0, 0.6, zt + 1.0), C("pierre_sombre"), studs="top", name="Allee")
    with b.group("Vegetation"):
        x, z, _ = _corniche(blocs, 0.0, zc, 58.0, tr[2][1])
        _pin(b, x, tr[2][1], z, 11.0, rng, neige=False)
        x, z, _ = _corniche(blocs, 0.0, zc, -112.0, tr[3][1])
        _pin(b, x, tr[3][1], z, 9.0, rng, neige=False)
        # cerisier de corniche (rose : le côté est est le côté de la fête)
        x, z, _ = _corniche(blocs, 0.0, zc, -48.0, tr[1][1])
        y = tr[1][1]
        b.cyl_entre((x, y - 0.3, z), (x - 1.5, y + 5.0, z - 0.6), 0.55, C("tronc"), name="Tronc")
        for k, (dx, dy, dz, r, col) in enumerate(((-1.5, 6.5, -0.6, 2.8, "sakura"), (-3.6, 5.6, -1.2, 2.2, "sakura_ombre"),
                                                   (0.4, 5.8, -1.6, 2.1, "sakura"), (-1.0, 8.2, -0.2, 2.0, "sakura_claire"))):
            b.ball((x + dx, y + dy, z + dz), r, C(col), name="Fleurs", **PETIT)
    return {"emprise": (D, D), "hauteur": H, "sommet": H, "ame": round(0.3 * D, 3), "plateau_y": hc}


# =====================================================================================================================
# repere_parasol : ombrelle rouge géante (wagasa) sur un piton (C7 ouest, réf. 3)
# =====================================================================================================================
def repere_parasol(b, variant=0, hauteur=205.0, diametre=50.0, rayon_ombrelle=30.0, **params):
    """Piton (0,45 H), mât sombre, ombrelle rouge de rayon 30 en 16 coins à studs (dessous `laque_rouge_ombre`,
    baleines sombres, rive sombre), couronne de 12 chōchin pendus au bord (bas ≥ 40 au-dessus du sol), coiffe et
    fleuron ; banc rouge sur un plancher au pied du mât ; lumière sous l'ombrelle et lanterne de pierre au pied
    (lumière 2). L'ombrelle déborde du disque au-dessus de y 40. ≈ 200 pièces, 15 Neon."""
    H, D = float(hauteur), float(diametre)
    R = D / 2
    Rc = float(rayon_ombrelle)
    sch = _schema(variant)
    rng = _graine(H, D, variant, 9)
    blocs: list = []
    hc = 0.45 * H
    zc = 0.10 * R
    with b.group("Roche"):
        rho0 = (R - zc) * 0.89
        tr = _colonne(b, blocs, 0.0, zc, 0.0, hc, rho0, rho0 * 0.6, 6, rng, sch, mousse=(1, 3))
        for k, a in enumerate((-112.0, 118.0, 172.0)):
            ux, uz = math.sin(math.radians(a)), -math.cos(math.radians(a))
            s = float(rng.uniform(3.5, 5.5))
            rc = min(_portee(blocs, 0, zc, ux, uz, 0.2, 3.0) + s * 0.2, R - s * 0.75 - zc)
            b.boxc((ux * rc, s * 0.3 - 0.03 * k, zc + uz * rc), (s, s * 0.6, s * 0.8), sch["roche"],
                   yaw=float(rng.uniform(0, 90)), studs="top", name="Eboulis")
    ytop = tr[-1][1]
    # --- plancher et banc rouge (nodate) au pied du mât -------------------------------------------------------
    with b.group("Nodate"):
        b.box((-6.0, ytop - 0.02, zc - 8.5), (6.0, ytop + 0.6, zc + 3.0), C("planche"), studs="top", name="Plancher")
        b.box((-4.6, ytop + 0.6, zc - 6.8), (4.6, ytop + 1.9, zc - 4.6), C("bois_sombre"), name="Banc")
        b.box((-4.8, ytop + 1.9, zc - 7.0), (4.8, ytop + 2.3, zc - 4.4), C("laque_rouge"), studs="top", name="Mosen")
        b.box((-4.8, ytop + 0.9, zc - 7.06), (4.8, ytop + 2.26, zc - 6.94), C("laque_rouge"), name="Mosen", **PETIT)
    # --- mât, coulant, baleines ------------------------------------------------------------------------------
    y_a = H - 7.5                     # sommet du cône (sous la coiffe et le fleuron)
    leve = 15.0                       # cône plus creusé : de la rue, une ombrelle et non un disque
    y_r = y_a - leve                  # bord de l'ombrelle
    with b.group("Ombrelle"):
        b.cyl((0, (ytop + 0.5 + y_a) / 2, zc), 2.7, y_a - ytop - 0.5, C("bois_sombre"), name="Mat")
        for fy in (0.3, 0.55):        # ligatures rouges du mât (rythme le long fût)
            yy = ytop + (y_a - ytop) * fy
            b.cyl((0, yy, zc), 3.2, 2.2, C("laque_rouge"), name="Ligature", **PETIT)
        b.cyl((0, ytop + 1.0, zc), 3.0, 2.0, C("pierre_sombre"), studs="top", name="Pied_mat")
        y_cou = y_r - 15.0
        b.cyl((0, y_cou, zc), 2.8, 2.4, C("noir_kasagi"), name="Coulant")
        for i in range(8):
            a = math.radians(22.5 + 45 * i)
            ux, uz = math.cos(a), math.sin(a)
            b.cyl_entre((ux * 1.8, y_cou + 1.0, zc + uz * 1.8), (ux * Rc * 0.56, y_r - 0.62, zc + uz * Rc * 0.56), 0.32,
                        C("noir_kasagi"), name="Tige", **PETIT)
        # toile : 16 coins (cône de pente douce), studs ; dessous plat sombre et baleines rayonnantes
        w = 2 * Rc * math.tan(math.pi / 16) + 0.06
        for i in range(16):
            with b.at((0, 0, zc), yaw=22.5 * i):
                dy = 0.025 * (i % 8)
                b.wedge((-w / 2, y_r + dy, -Rc), (w / 2, y_a + dy, 0.0), C("laque_rouge"), down="-z", studs="top",
                        name="Toile")
                b.box((-w / 2 + 0.02, y_r - 0.75, -Rc - 0.05), (w / 2 - 0.02, y_r + 0.25, -Rc + 0.35),
                      shade(C("laque_rouge"), 0.55), name="Rive", **PETIT)
                b.box((-0.25, y_r - 0.75, -Rc + 0.6), (0.25, y_r - 0.45, -2.0), C("noir_kasagi"), name="Baleine",
                      **PETIT)
        b.cyl((0, y_r - 0.25, zc), Rc - 0.35, 0.4, C("laque_rouge_ombre"), name="Dessous", collide=False)
        # coiffe (anneau sombre et rouge) et fleuron ivoire
        b.cyl((0, y_a - 0.4, zc), 6.5, 1.6, C("noir_kasagi"), studs="top", name="Coiffe")
        b.cyl((0, y_a + 1.2, zc), 3.6, 1.6, C("laque_rouge"), studs="top", name="Coiffe")
        b.cyl((0, y_a + 2.6, zc), 1.0, 1.2, C("ivoire"), name="Fleuron", **PETIT)
        b.ball((0, y_a + 4.6, zc), 2.4, C("ivoire"), name="Fleuron", **PETIT)
        b.ball((0, y_a + 7.1, zc), 0.6, C("or"), name="Fleuron", **PETIT)
        # lumière sous l'ombrelle (éclaire le dessous rouge et le banc)
        b.point_lumineux((0, y_r - 6.0, zc - 3.0), _lumiere(LUMIERES["lanterne"], 48.0, 2.4), name="Lumiere_ombrelle")
    with b.group("Lampions"):
        for i in range(12):
            a = math.radians(15 + 30 * i)
            ux, uz = math.cos(a), math.sin(a)
            r_l = Rc - 2.2
            _chochin(b, (ux * r_l, y_r - 0.43, zc + uz * r_l), r=2.0, h=4.2, cordon=1.62)
        for i in range(4):            # grappe intérieure plus basse : profondeur sous l'ombrelle, vue de la rue
            a = math.radians(67.5 + 90 * i)                             # pendu à une tige
            ux, uz = math.cos(a), math.sin(a)
            r_l = Rc * 0.5
            f = (r_l - 1.8) / (Rc * 0.56 - 1.8)
            y_t = (y_cou + 1.0) + f * (y_r - 0.62 - y_cou - 1.0) - 0.3
            _chochin(b, (ux * r_l, y_t, zc + uz * r_l), r=1.6, h=3.4, cordon=4.0)
    with b.group("Pied"):
        _toro(b, 5.0, -R + 4.4, y0=0.03, k=1.3, lum=_lumiere(LUMIERES["lanterne"], 24.0, 1.8))
        _toro(b, -5.0, -R + 4.4, y0=0.03, k=1.3)
        rf = _portee(blocs, 0, zc, 0.0, -1.0, 0.5, 4.0)
        b.box((-3.0, 0.03, zc - rf - 2.0), (3.0, 0.6, -R + 0.6), C("pierre_sombre"), studs="top", name="Allee")
    with b.group("Vegetation"):
        x, z, _ = _corniche(blocs, 0.0, zc, 62.0, tr[2][1])
        _pin(b, x, tr[2][1], z, 10.0, rng, neige=True)
        x, z, _ = _corniche(blocs, 0.0, zc, -105.0, tr[3][1])
        _pin(b, x, tr[3][1], z, 9.0, rng, neige=True)
        x, z, _ = _corniche(blocs, 0.0, zc, -40.0, tr[1][1])
        _pin(b, x, tr[1][1], z, 8.0, rng, neige=True)
    return {"emprise": (max(D, 2 * Rc), max(D, 2 * Rc)), "hauteur": H + 0.0, "sommet": H, "ame": round(0.3 * D, 3),
            "ombrelle": {"rayon": Rc, "bord_y": y_r}}


# =====================================================================================================================
# etang_pont : étang de l'esplanade, pont rouge en dos d'âne, fontaine à tête de komainu (E4)
# =====================================================================================================================
def _komainu_tete(b, x, z, y0=0.0, k=1.0, lum=None):
    """Fontaine : tête de chien-lion de pierre (générique) sur un rocher, gueule ouverte vers +Z, yeux de jade,
    crinière bouclée, filet d'eau Neon `n_jade` jusqu'à l'étang (lumière). ≈ 24 pièces, 4 Neon."""
    ps = C("pierre")
    pd = shade(ps, 0.84)
    with b.at((x, y0, z), yaw=180.0):        # l'avant local -Z regarde alors +Z (l'étang, le sud)
        b.boxc((0, 1.08 * k, 0.4 * k), (6.2 * k, 2.5 * k, 4.8 * k), C("roche"), yaw=8, studs="top", name="Rocher")
        b.boxc((0.3 * k, 0.83 * k, 0.2 * k), (5.4 * k, 2.06 * k, 5.6 * k), C("roche_ombre"), yaw=-30, studs="top",
               name="Rocher")
        b.box((-2.4 * k, 2.4 * k, -1.9 * k), (2.4 * k, 3.0 * k, 2.2 * k), C("pierre_sombre"), studs="top", name="Socle")
        yh = 3.0 * k
        # crâne et front
        b.box((-2.2 * k, yh + 1.6 * k, -1.6 * k), (2.2 * k, yh + 5.0 * k, 1.8 * k), ps, name="Tete")
        b.box((-2.45 * k, yh + 4.0 * k, -1.95 * k), (2.45 * k, yh + 4.9 * k, -0.6 * k), pd, studs="top", name="Front")
        # museau, nez, mâchoires (gueule ouverte), fond sombre, crocs
        b.box((-1.5 * k, yh + 2.5 * k, -3.3 * k), (1.5 * k, yh + 3.8 * k, -1.5 * k), ps, studs="top", name="Museau")
        b.ball((0, yh + 3.75 * k, -3.25 * k), 0.55 * k, C("noir_kasagi"), name="Nez", **PETIT)
        b.box((-1.3 * k, yh + 1.65 * k, -2.9 * k), (1.3 * k, yh + 2.5 * k, -1.55 * k), OUVERTURE, name="Gueule",
              **PETIT)
        b.box((-1.6 * k, yh + 0.9 * k, -3.2 * k), (1.6 * k, yh + 1.65 * k, -1.4 * k), pd, studs="top", name="Machoire")
        for sx in (-1, 1):
            b.wedge((sx * 1.0 * k - 0.25 * k, yh + 1.95 * k, -3.2 * k), (sx * 1.0 * k + 0.25 * k, yh + 2.5 * k, -2.9 * k),
                    C("dent"), down="-z", name="Croc", **PETIT)
            # yeux de jade sous l'arcade
            b.ball((sx * 1.1 * k, yh + 3.9 * k, -1.75 * k), 0.42 * k, C("n_jade"), name="Oeil", **NEON)
            # oreilles
            b.wedge((sx * 2.0 * k - 0.5 * k, yh + 4.6 * k, -0.6 * k), (sx * 2.0 * k + 0.5 * k, yh + 5.8 * k, 0.5 * k),
                    pd, down="+z", name="Oreille", **PETIT)
        # crinière bouclée (boules)
        for (mx, my, mz, r) in ((-2.5, 2.6, 0.3, 1.2), (2.5, 2.6, 0.3, 1.2), (-2.3, 4.4, 0.8, 1.1), (2.3, 4.4, 0.8, 1.1),
                                (0.0, 5.4, 0.9, 1.3), (-1.3, 1.8, 1.4, 1.0), (1.3, 1.8, 1.4, 1.0)):
            b.ball((mx * k, yh + my * k, mz * k), r * k, pd, name="Criniere", **PETIT)
        # filet d'eau : jet en 2 segments jusqu'à l'eau, gerbe au pied
        p0 = np.array([0, yh + 1.95 * k, -3.0 * k])
        p1 = np.array([0, yh + 1.2 * k, -5.0 * k])
        p2 = np.array([0, 0.35, -6.8 * k])
        b.bloc_entre(p0, p1, 1.1 * k, 0.6 * k, C("n_jade"), name="Jet", **NEON)
        b.bloc_entre(p1 - (p1 - p0) * 0.08, p2, 1.0 * k, 0.55 * k, C("n_jade"), name="Jet", lumiere=lum, **NEON)
        b.ellipsoid((0, 0.32, -7.0 * k), (3.6 * k, 0.6, 3.0 * k), C("ecume"), name="Gerbe", **PETIT)


def _yukimi(b, x, z, k=1.0, yaw=0.0):
    """Lanterne yukimi au bord de l'eau : 3 pieds courbes, foyer Neon, très large chapeau enneigé. 7 pièces, 1 Neon."""
    ps = C("pierre")
    with b.at((x, 0.0, z), yaw=yaw):
        for i in range(3):
            a = math.radians(90 + 120 * i)
            ux, uz = math.cos(a), math.sin(a)
            b.cyl_entre((ux * 1.9 * k, -0.1, uz * 1.9 * k), (ux * 0.7 * k, 2.2 * k, uz * 0.7 * k), 0.3 * k, ps,
                        name="Pied", **PETIT)
        b.cyl((0, 2.6 * k, 0), 1.25 * k, 0.4 * k, shade(ps, 0.85), studs="top", name="Plateau")
        b.boxc((0, 3.45 * k, 0), (1.3 * k, 1.3 * k, 1.3 * k), C("n_papier"), name="Foyer", **NEON)
        b.cyl((0, 4.3 * k, 0), 2.7 * k, 0.5 * k, ps, studs="top", name="Kasa")
        b.ellipsoid((0, 4.6 * k, 0), (4.6 * k, 0.9 * k, 4.6 * k), C("neige"), name="Neige", **PETIT)
        b.ball((0, 5.15 * k, 0), 0.45 * k, ps, name="Hoju", **PETIT)


def etang_pont(b, variant=0, largeur=88.0, profondeur=60.0, **params):
    """Étang posé sur le sol de l'esplanade (pas de trou) : deux bassins reliés par un chenal, eau `eau` (verre 0,3,
    dessus à 0,15) sur fond `eau_profonde`, bord irrégulier de pierres à studs (0,6-1 de haut), nénuphars et lotus,
    pont rouge en dos d'âne le long de Z au-dessus du chenal (portée 24, flèche 10 : 12 segments de tablier à studs,
    garde-corps et poteaux à chapeau en oignon), fontaine à tête de komainu au bord -Z (filet Neon `n_jade`, lumière
    jade), deux lanternes yukimi et leurs reflets `n_reflet`. ≤ 13 de haut. ≈ 165 pièces, 9 Neon, 5 transparentes."""
    L, P = float(largeur), float(profondeur)
    sx, sz = L / 88.0, P / 60.0
    rng = _graine(L, P, variant, 13)
    # bassins (rectangles qui ne se recouvrent pas, bords jointifs) : (x0, x1, z0, z1)
    bassins = [(-40, -7, -23, 20), (7, 40, -19, 23), (-7, 7, -8, 8), (-33, -12, 20, 26), (13, 33, -25, -19)]
    bassins = [(x0 * sx, x1 * sx, z0 * sz, z1 * sz) for (x0, x1, z0, z1) in bassins]
    with b.group("Eau"):
        for (x0, x1, z0, z1) in bassins:
            b.box((x0, 0.0, z0), (x1, 0.1, z1), C("eau_profonde"), name="Fond")
            b.box((x0 + 0.05, 0.04, z0 + 0.05), (x1 - 0.05, 0.15, z1 - 0.05), C("eau"), material="Glass",
                  transparency=0.3, name="Eau", collide=False)      # on marche sur le fond, pas sur l'eau
    # bord de pierres : le long du contour de l'union des bassins
    contour = [(-40, -23), (-7, -23), (-7, -8), (7, -8), (7, -19), (13, -19), (13, -25), (33, -25), (33, -19),
               (40, -19), (40, 23), (7, 23), (7, 8), (-7, 8), (-7, 20), (-12, 20), (-12, 26), (-33, 26), (-33, 20),
               (-40, 20)]
    contour = [(x * sx, z * sz) for (x, z) in contour]
    with b.group("Bord"):
        k = 0
        for i in range(len(contour)):
            (xa, za), (xb, zb) = contour[i], contour[(i + 1) % len(contour)]
            lg = math.hypot(xb - xa, zb - za)
            n = max(1, int(round(lg / 8.2)))
            for j in range(n):
                t = (j + 0.5) / n
                x, z = xa + (xb - xa) * t, za + (zb - za) * t
                if abs(x) < 4.6 and abs(abs(z) - 8 * sz) < 0.5:     # pieds du pont : la culée remplace la pierre
                    continue
                s = lg / n * float(rng.uniform(0.9, 1.25))
                d = float(rng.uniform(2.6, 4.6))
                hgt = float(rng.uniform(0.6, 1.0)) + 0.013 * (k % 7) + (0.7 if k % 6 == 3 else 0.0)
                jn = float(rng.uniform(-1.3, 1.3))           # décalage perpendiculaire au bord : contour irrégulier
                x, z = x - (zb - za) / lg * jn, z + (xb - xa) / lg * jn
                yaw = -math.degrees(math.atan2(zb - za, xb - xa)) + float(rng.uniform(-24, 24))
                col = C("pierre") if k % 3 else C("roche_claire")
                if k % 5 == 2:
                    col = shade(C("pierre"), 0.9)
                b.boxc((x, hgt / 2 - 0.05 - 0.03 * (k % 4), z), (s, hgt, d), col, yaw=yaw, studs="top", name="Pierre")
                k += 1
        # coins : gros rochers moussus (cassent les angles droits)
        for (x, z, s) in ((-40, -23, 5.0), (40, 23, 5.4), (-40, 20, 4.6), (33, -25, 4.2)):
            x, z = x * sx, z * sz
            b.boxc((x, 0.84, z), (s, 1.92, s * 0.82), C("roche"), yaw=float(rng.uniform(0, 90)), studs="top",
                   name="Rocher")
            b.boxc((x + 0.2, 1.95, z - 0.1), (s * 0.7, 0.34, s * 0.55), C("mousse"), yaw=float(rng.uniform(0, 90)),
                   studs="top", name="Mousse", **PETIT)
    # nénuphars (disques minces à studs) et quelques lotus
    with b.group("Nenuphars"):
        pads = [(-30, -12, 2.0), (-24, -4, 1.5), (-34, 6, 1.8), (-19, 12, 1.3), (-26, 16, 2.1), (-14, -16, 1.6),
                (22, -10, 2.0), (30, 0, 1.6), (18, 12, 1.9), (33, 15, 1.4), (26, 19, 1.7)]
        for i, (x, z, r) in enumerate(pads):
            b.cyl((x * sx, 0.21 + 0.01 * (i % 3), z * sz), r, 0.12, C("nenuphar"), studs="top", name="Nenuphar",
                  **PETIT)
            if i in (0, 6, 9):
                b.ball((x * sx + 0.4, 0.62, z * sz - 0.3), 0.6, C("prunier_clair") if i != 6 else C("sakura_claire"),
                       name="Lotus", **PETIT)
    # pont en dos d'âne (le long de Z au-dessus du chenal) : tablier en cloche (profil en cosinus : bouts presque à
    # plat, flèche 10), 12 segments à studs, flancs et garde-corps vermillon épais (lisibles de l'esplanade), 4 poteaux
    # à chapeau en oignon par côté, une marche de pierre à chaque bout
    with b.group("Pont"):
        f, demi = 10.0, 15.0
        larg = 6.0
        rouge = VERMILLON

        def yarc(z):
            return f * (1 + math.cos(math.pi * max(-1.0, min(1.0, z / demi)))) / 2
        zs = [-demi + 2 * demi * i / 12 for i in range(13)]
        e = 0.8
        for i in range(12):
            za, zb = zs[i], zs[i + 1]
            pa = np.array([0, yarc(za) - e / 2 + 0.02 * (i % 2) + 0.4, za])
            pb = np.array([0, yarc(zb) - e / 2 + 0.02 * (i % 2) + 0.4, zb])
            u = (pb - pa) / np.linalg.norm(pb - pa)
            b.bloc_entre(pa - u * 0.16, pb + u * 0.16, larg + 0.04 * (i % 2), e, C("planche") if i % 2 else C("planche_claire"),
                         studs="top", name="Tablier")
        # flancs rouges sous le bord du tablier (6 par côté) et lisses (6 par côté)
        for sxx in (-1, 1):
            for j in range(6):
                za, zb = zs[2 * j], zs[2 * j + 2]
                pa = np.array([sxx * (larg / 2 + 0.35), yarc(za) - 0.8, za])
                pb = np.array([sxx * (larg / 2 + 0.35), yarc(zb) - 0.8, zb])
                u = (pb - pa) / np.linalg.norm(pb - pa)
                b.bloc_entre(pa - u * 0.1, pb + u * 0.1, 0.5 + 0.06 * (j % 2), 2.0 + 0.05 * (j % 2), rouge, haut=(0, 1, 0),
                             name="Flanc")
                ya_, yb_ = yarc(za) + 2.75 + 0.03 * (j % 2), yarc(zb) + 2.75 + 0.03 * (j % 2)
                b.bloc_entre((sxx * (larg / 2 - 0.1), ya_, za - u[2] * 0.12), (sxx * (larg / 2 - 0.1), yb_, zb + u[2] * 0.12),
                             0.75, 0.75, rouge, name="Lisse")
            # poteaux : 4 par côté, tous à chapeau en oignon doré sombre
            for zp in (-demi + 0.6, -5.0, 5.0, demi - 0.6):
                yp = yarc(zp) + 0.4
                b.box((sxx * (larg / 2 - 0.1) - 0.45, max(0.03, yp - 1.6), zp - 0.45),
                      (sxx * (larg / 2 - 0.1) + 0.45, yp + 2.9, zp + 0.45), rouge, name="Poteau")
                b.ellipsoid((sxx * (larg / 2 - 0.1), yp + 3.4, zp), (1.2, 1.3, 1.2), shade(C("or"), 0.62),
                            name="Giboshi", **PETIT)
        # culées de pierre et marche aux deux bouts (on monte sur le pont sans buter)
        for sg in (-1, 1):
            b.box((-larg / 2 - 0.7, -0.1, sg * (demi - 1.0) - 1.4), (larg / 2 + 0.7, 0.55, sg * (demi - 1.0) + 1.4),
                  C("pierre_sombre"), studs="top", name="Culee")
            b.box((-larg / 2 - 0.3, -0.12, sg * (demi + 0.4) - 1.0), (larg / 2 + 0.3, 0.3, sg * (demi + 0.4) + 1.0),
                  shade(C("pierre_sombre"), 1.12), studs="top", name="Marche")
    # fontaine à tête de komainu, au bord -Z du bassin ouest (elle crache vers +Z)
    with b.group("Fontaine"):
        _komainu_tete(b, -22.0 * sx, -25.6 * sz, k=1.0, lum=_lumiere(LUMIERES["jade"], 20.0, 1.5))
    # lanternes yukimi sur les berges et leurs reflets dans l'eau (vers le sud, côté spectateur)
    with b.group("Lanternes"):
        for (x, z, kk) in ((-36.5, 23.5, 1.0), (36.0, -22.0, 0.95)):
            _yukimi(b, x * sx, z * sz, k=kk, yaw=float(rng.uniform(0, 120)))
        for (x, z, l) in ((-33.0, 15.0, 3.8), (-31.6, 9.0, 2.0), (33.0, -14.0, 3.6), (31.8, -8.2, 2.0)):
            b.box((x * sx - 0.35, 0.15, z * sz - l / 2), (x * sx + 0.35, 0.27, z * sz + l / 2), C("n_reflet"),
                  name="Reflet", **NEON)
    return {"emprise": (L, P), "hauteur": 12.9}
