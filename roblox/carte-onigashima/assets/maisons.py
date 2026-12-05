"""Front de rue (rang 1) et grande porte du sud de la carte Onigashima (SPECS § 6, STYLE § 4.D et § 4.C7).

Fonctions publiques (`f(b, variant=0, **params) -> dict`, avant = -Z local, origine au centre de l'emprise au sol) :
- machiya(...)            maison de ville : boutique à noren, treillis koshi devant la lueur des shoji, auvent
                          (hisashi) à lampions, étage bas à fenêtres mushiko, toit R1-rue violet ou d'ardoise ;
- kura(...)               entrepôt d'enduit blanc (v0) ou noir (v1), soubassement namako, toit d'ardoise, sans Neon ;
- auberge(...)            maison de thé (v0, 2 niveaux) ou auberge (v1, 3 niveaux) : balcon de laque rouge à lampions,
                          pignon karahafu sur l'entrée, toits empilés ;
- connecteur(...)         mur dobei blanc (v0) ou ocre (v1), palissade de bambou et petit pin (v2), entrée de ruelle à
                          noren (v3) ; une maison basse derrière ferme le fond ;
- passage_sanctuaire(...) torii, deux lanternes de pierre, allée de dalles, clôture basse ; fond fermé par un mur de
                          pierre (v0) ou un petit sanctuaire fermé devant un mur (v1) ;
- romon(...)              grande porte de la ville-château (repère du milieu sud), 44 × 40 × 150.

Règles tenues partout : chaque élément remplit exactement largeur × profondeur (côtés retirés de 0,05) ; ligne des
façades à z = -profondeur/2 et rien devant elle ; mur de façade à d 2,7 ; auvents, lampions et noren entre d 0,2 et le
mur ; bas des lampions ≥ 6 ; rez-de-chaussée chaud (sauf kura) ; studs seulement sur les dessus (toits, faîtages,
socles, chaperons, planchers) ; détails < 2 studs sans collision ni ombre ; une lumière au plus par appel (le lampion
du milieu), aucune si `lumiere=False`. Les plafonds de pièces et de Neon de plan.BUDGET_FONCTION sont tenus appel par
appel : chaque fonction essaie sa version la plus riche puis allège (moins de barreaux, de lampions, de joints de
cornes) jusqu'à tenir son budget.
"""
from __future__ import annotations

import math

import numpy as np

import kit
import palette
import plan

PETIT = {"collide": False, "shadow": False}
NEON = {"material": "Neon", "collide": False, "shadow": False}
LUM_LANTERNE = palette.LUMIERES["lanterne"]
LUM_FENETRE = palette.LUMIERES["fenetre"]


def _c(nom: str) -> str:
    """Nom de palette (ou « nom*f », ou "#RRGGBB") → "#RRGGBB"."""
    return nom if nom.startswith("#") else palette.resoudre(nom)


def _schema_facade(schema) -> tuple[dict, dict]:
    """(schéma brut, schéma résolu) de façade S1-S4 (`schema` 0-3, pris modulo 4)."""
    k = int(schema) % len(palette.SCHEMAS["facade"])
    return palette.SCHEMAS["facade"][k], palette.schema("facade", k)


def _schema_toit(nom_toit: str, neige: bool = False) -> dict:
    """Couleurs d'un toit R1 : violet (tuile) ou ardoise ; enneigé = pentes raides et faîtage en neige (jupe et rive
    gardées, sans pièce de plus : palette.SCHEMAS["toit"][2] pour le violet)."""
    if neige and not nom_toit.startswith("ardoise"):
        return palette.schema("toit", 2)
    t = dict(palette.schema("toit", 1 if nom_toit.startswith("ardoise") else 0))
    if neige:
        t["pente"] = _c("neige")
        t["faitage"] = _c("neige")
    return t


def _budget(fonction: str, params: dict, variante: int) -> tuple[int, int]:
    try:
        p, n, _ = plan.budget_appel(f"maisons.{fonction}", params, variante)
        return int(math.floor(p + 1e-9)), int(math.floor(n + 1e-9))
    except Exception:          # plan.py en cours de modification : pas de plafond
        return 10 ** 6, 10 ** 6


def _essais(b, construire, budget: tuple[int, int], niveaux: int):
    """Construit avec le niveau de détail 0 (le plus riche), vérifie (pièces, Neon) contre le budget, sinon retire les
    pièces posées et recommence au niveau suivant ; le dernier niveau est gardé quoi qu'il arrive."""
    n0 = len(b.parts)
    res = None
    for niv in range(niveaux):
        res = construire(niv)
        nouv = b.parts[n0:]
        n, neon = len(nouv), sum(1 for p in nouv if p.material == "Neon")
        if (n <= budget[0] and neon <= budget[1]) or niv == niveaux - 1:
            return res
        del b.parts[n0:]
    return res


# =====================================================================================================================
# Recettes partagées (STYLE § 4.0) : toit R1 (versions rue / loin / complet), auvent R2, corne, lampion, fenêtre
# =====================================================================================================================

def _corne(b, base, sx: float, sz: float, taille: float, couleur: str, seg: int = 2, boules: bool = True,
           a0: float = 34.0, da: float = 38.0) -> None:
    """Corne d'ivoire recourbée au coin d'un toit : `seg` segments qui sortent vers (sx, sz) puis se relèvent ; boule
    aux joints si `boules` (seg + (seg - 1) pièces)."""
    d = np.array([sx, 0.0, sz], float)
    d /= np.linalg.norm(d)
    p = np.asarray(base, float)
    r = max(0.2, taille * 0.15)
    for i in range(seg):
        a = math.radians(a0 + da * i)
        v = d * math.cos(a) + np.array([0.0, 1.0, 0.0]) * math.sin(a)
        q = p + v * taille * (0.56 - 0.1 * i)
        b.cyl_entre(p, q, r, couleur, name="Corne", **PETIT)
        if boules and i < seg - 1:
            b.ball(q, r, couleur, name="Corne", **PETIT)
        p, r = q, max(0.12, r * 0.74)


def _rive(b, face: str, u0: float, u1: float, y: float, plan_: float, dy: float, couleur: str, n: int = 3,
          ep: float = 0.42, larg: float = 0.5) -> None:
    """Planche de rive claire à bouts relevés de `dy` le long d'une face (« av » : x de u0 à u1 au plan z = plan_ ;
    « ar » idem ; « g » / « d » : z de u0 à u1 au plan x = plan_). n = 3 (bouts relevés) ou 1 (droite)."""
    k = (u1 - u0) * 0.2
    if n == 3:
        pts = [(u0 - 0.3, dy), (u0 + k, 0.0), (u1 - k, 0.0), (u1 + 0.3, dy)]
    else:
        pts = [(u0 - 0.15, 0.0), (u1 + 0.15, 0.0)]
    haut = {"av": (0, 0, -1), "ar": (0, 0, 1), "g": (-1, 0, 0), "d": (1, 0, 0)}[face]
    for i in range(len(pts) - 1):
        (ua, ya), (ub, yb) = pts[i], pts[i + 1]
        if face in ("av", "ar"):
            pa, pb = (ua, y + ya + 0.1, plan_), (ub, y + yb + 0.1, plan_)
        else:
            pa, pb = (plan_, y + ya + 0.1, ua), (plan_, y + yb + 0.1, ub)
        b.bloc_entre(pa, pb, larg + 0.06 * (i % 2), ep + 0.03 * (i % 2), couleur, haut=haut, name="Rive", **PETIT)


def _toit(b, x0, x1, z0, z1, y, h, t: dict, *, rives=("av",), n_rive=3, cornes=("av",), seg=2, boules=True,
          taille=None, oni=False, releve=0.22, jupe=0.45, arriere=True, pentes=True, epis=None,
          a0_cornes=34.0, ep_rive=0.42, larg_rive=0.5, cornes_avant=False) -> float:
    """Toit R1 en croupe à profil creux et coins relevés (STYLE § 4.0) ; faîtage parallèle à X (la rue).

    (x0..x1, z0..z1) = bord de l'avant-toit, y = niveau du bord, h = hauteur. Versions : R1-rue = rive avant seule,
    2 cornes avant de 2 segments (≈ 17 pièces) ; R1-loin = cornes d'1 segment ; complet = rives et cornes sur 4 faces.
    `pentes=False` : jupe seule (auvent tournant d'un étage, mokoshi). `epis` = couleur d'épis dorés aux bouts du
    faîtage. Renvoie le y du sommet."""
    W, D = x1 - x0, z1 - z0
    a = min(W, D) * 0.22
    h1, h2 = h * jupe, h * (1 - jupe)
    xi0, xi1, zi0, zi1 = x0 + a, x1 - a, z0 + a, z1 - a
    ya = y + h1
    b.wedge((x0, y, z0), (x1, ya, zi0), t["jupe"], down="-z", studs="top", name="Jupe")
    if arriere:
        b.wedge((x0, y, zi1), (x1, ya, z1), t["jupe"], down="+z", studs="top", name="Jupe")
    b.wedge((x0, y, zi0), (xi0, ya, zi1), t["jupe_cote"], down="-x", studs="top", name="Jupe")
    b.wedge((xi1, y, zi0), (x1, ya, zi1), t["jupe_cote"], down="+x", studs="top", name="Jupe")
    b.box((xi0 + 0.05, y + 0.03, zi0 + 0.05), (xi1 - 0.05, ya + 0.02, zi1 - 0.05), t["noyau"], name="Coeur")
    top = ya
    if pentes:
        zm = (zi0 + zi1) / 2
        b.wedge((xi0 - 0.6, ya, zi0), (xi1 + 0.6, ya + h2, zm), t["pente"], down="-z", studs="top", name="Pan")
        b.wedge((xi0 - 0.6, ya, zm), (xi1 + 0.6, ya + h2, zi1), t["pente"], down="+z", studs="top", name="Pan")
        ef = max(0.7, h * 0.12)
        b.box((xi0 - 1.2, ya + h2 - 0.9, zm - ef), (xi1 + 1.2, ya + h2 + 0.7, zm + ef), t["faitage"], studs="top",
              name="Faitage")
        top = ya + h2 + 0.7
        if oni:
            for bx in (xi0 - 1.2, xi1 + 1.2):
                b.boxc((bx, ya + h2 + 0.55, zm), (1.6, 2.3, 2 * ef + 0.3), kit.shade(t["faitage"], 0.85),
                       name="Oni", **PETIT)
            top = ya + h2 + 1.7
        if epis:
            for sx, bx in ((-1, xi0 - 1.0), (1, xi1 + 1.0)):
                _corne(b, (bx, ya + h2 + 0.6, zm), sx, 0.0, max(1.6, h * 0.09), epis, seg=3, boules=True, a0=60,
                       da=28)
    dy = h * releve
    for f in rives:
        if f in ("av", "ar"):
            _rive(b, f, x0, x1, y, z0 - 0.12 if f == "av" else z1 + 0.12, dy, t["rive"], n=n_rive, ep=ep_rive,
                  larg=larg_rive)
        else:
            _rive(b, f, z0, z1, y, x0 - 0.12 if f == "g" else x1 + 0.12, dy, t["rive"], n=n_rive, ep=ep_rive,
                  larg=larg_rive)
    ta = taille or max(1.4, h * 0.45)
    coins = []
    if "av" in cornes:
        if cornes_avant:                  # cornes qui sortent vers l'avant (toits mitoyens)
            coins += [(x0 + 0.7, z0, -0.35, -1.0), (x1 - 0.7, z0, 0.35, -1.0)]
        else:
            coins += [(x0, z0, -1, -0.35), (x1, z0, 1, -0.35)]
    if "ar" in cornes:
        coins += [(x0, z1, -1, 0.35), (x1, z1, 1, 0.35)]
    for (cx, cz, sx, sz) in coins:
        _corne(b, (cx - 0.1 * sx, y + dy + 0.3, cz), sx, sz, ta, t["corne"], seg=seg, boules=boules, a0=a0_cornes)
    return top


def _auvent(b, x0, x1, z0, z1, y, h, couleur, dessous, rive, n_rive=3) -> float:
    """Auvent à un pan (hisashi, R2) : pente à studs vers la rue, dessous peint (`laque_rouge_ombre` sous une rangée de
    lampions), rive claire à bouts relevés. Renvoie le y du dessous (point d'accroche des lampions)."""
    b.wedge((x0, y, z0), (x1, y + h, z1), couleur, down="-z", studs="top", name="Hisashi")
    b.box((x0 + 0.15, y - 0.3, z0 + 0.15), (x1 - 0.15, y + 0.02, z1 - 0.05), dessous, name="Sous_face")
    k = (x1 - x0) * 0.16
    pts = [(x0 - 0.15, 0.8), (x0 + k, 0.0), (x1 - k, 0.0), (x1 + 0.15, 0.8)] if n_rive == 3 else \
        [(x0 - 0.1, 0.0), (x1 + 0.1, 0.0)]
    for i in range(len(pts) - 1):
        (ua, ya), (ub, yb) = pts[i], pts[i + 1]
        b.bloc_entre((ua, y + ya + 0.05, z0 - 0.08), (ub, y + yb + 0.05, z0 - 0.08), 0.46 + 0.05 * (i % 2),
                     0.4 + 0.03 * (i % 2), rive, haut=(0, 0, -1), name="Rive", **PETIT)
    return y - 0.3


def _chochin(b, x, y, z, r=0.8, h=1.85, lum=None, corps="n_lanterne") -> float:
    """Lampion de papier (chōchin) compact : un cylindre noir traversant (cordon, chapeau et culot d'une pièce) et le
    corps Neon. 2 pièces, 1 Neon (+ la lumière éventuelle). y = point d'accroche ; renvoie le y du bas."""
    yb = y - 0.22 - h
    yh = y + 0.09                       # (+0,09 : pas de face confondue avec le haut d'un poteau)
    b.cyl((x, (yh + yb - 0.2) / 2, z), r * 0.62, yh - (yb - 0.2), _c("noir_lanterne"), name="Chochin_cadre",
          **PETIT)
    if palette.est_neon(corps):
        b.cyl((x, yb + h / 2, z), r, h, _c(corps), name="Chochin", lumiere=lum, **NEON)
    else:                                  # lampion éteint (papier laqué)
        b.cyl((x, yb + h / 2, z), r, h, _c(corps), name="Chochin", **PETIT)
    return yb - 0.2


def _fenetre(b, xc, y0, y1, w, zmur, nb, bois, neon="n_shoji", lum=None, larg_b=0.38) -> None:
    """Fenêtre allumée : panneau Neon posé sur le mur (front à zmur - 0,3) derrière `nb` barreaux sombres (front à
    zmur - 0,55). 1 + nb pièces, 1 Neon."""
    if neon:
        b.box((xc - w / 2, y0, zmur - 0.3), (xc + w / 2, y1, zmur + 0.1), _c(neon), name="Fenetre", lumiere=lum,
              **NEON)
    else:
        b.box((xc - w / 2, y0, zmur - 0.3), (xc + w / 2, y1, zmur + 0.1), _c("papier"), name="Shoji", **PETIT)
    for j in range(nb):
        x = xc - w / 2 + w * (j + 0.5) / nb
        b.box((x - larg_b / 2, y0 - 0.02, zmur - 0.55), (x + larg_b / 2, y1 + 0.02, zmur - 0.25), bois,
              name="Barreau", **PETIT)


# =====================================================================================================================
# D1 machiya
# =====================================================================================================================
_TRAVEES = {
    0: {2: ("boutique", "koshi"), 3: ("koshi", "boutique", "koshi"), 4: ("koshi", "boutique", "porte", "koshi")},
    1: {2: ("koshi", "porte"), 3: ("koshi", "porte", "koshi"), 4: ("koshi", "koshi", "porte", "koshi")},
    2: {2: ("boutique", "boutique2"), 3: ("boutique", "koshi", "boutique2"),
        4: ("boutique", "porte", "koshi", "boutique2")},
}


def machiya(b, variant=0, largeur=16.0, profondeur=14.0, hauteur=16.0, schema=0, neige=False, lumiere=True,
            **params):
    """Machiya (D1) : socle de pierre ; rez-de-chaussée de 8 à poteaux (travées de 6,5-8 : boutique à noren, treillis
    koshi devant la lueur des shoji, porte coulissante sombre) ; auvent hisashi à 8,6 et sa rangée de 3-5 chōchin
    (celui du milieu porte la lumière) ; étage bas en `etage` du schéma à 1-2 fenêtres mushiko ; toit R1-rue h 4,6
    (hauteur 16 : faîte ≈ 17,7) ou 5,6 (hauteur ≥ 20 : étage haut à garde-corps, faîte = hauteur).
    Variantes : 0 boutique + treillis, 1 maison à treillis, 2 double boutique (noren des deux couleurs)."""
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    v = int(variant) % 3
    brut, s = _schema_facade(schema)
    t = _schema_toit("tuile", bool(neige))          # toits R1 toujours violets (l'ardoise reste aux kura)
    if brut["auvent"].startswith("ardoise"):
        s = dict(s, auvent=_c("tuile"))
    hw = L / 2 - 0.05
    zl = -P / 2
    zf = zl + 2.7                     # plan du mur de façade (d 2,7)
    zb = P / 2 - 0.05
    bois = s["bois"]
    haut = H >= 20
    ht = 6.2 if haut else 5.4
    ye = max(12.4, H - 0.7 - ht)      # bord de l'avant-toit principal
    y_au = 8.6                        # bord avant de l'auvent
    n_trav = max(2, min(4, int(round(L / 7.5))))
    types = _TRAVEES[v][n_trav]
    budget = _budget("machiya", {"largeur": L}, v)

    def construire(niv):
        # étage bas (hauteur 16) allumé : son Neon est pris sur le 4e lampion (une bande chaude à l'étage se lit
        # mieux de loin qu'un point de plus)
        n_l = (4 if (L >= 26 and haut) else 3) + (1 if L >= 16 else 0) - (1 if niv >= 3 else 0)
        n_l = min(n_l, max(2, int((2 * hw - 2.4) // 3.1)))       # lampions r 1,3 : pas plus serrés que 3,1
        n_k = 4 if (L / n_trav) >= 7 else 3
        n_k -= 1 if niv >= 2 else 0
        n_fen = 2 if (haut and L >= 26) else 1
        boules = niv < 1
        rive_au = 3 if niv < 4 else 1
        with b.group("Machiya"):
            b.box((-hw, -0.2, zf - 1.3), (hw, 0.6, zb - 0.6), s["socle"], studs="top", name="Socle")
            b.box((-hw + 0.15, 0.5, zf), (hw - 0.15, ye + 0.04, zb - 1.0), s["etage"], name="Corps")
            y_des = y_au - 0.3
            y_li = 6.5                    # bas du linteau sombre (la lueur s'arrête dessous)
            b.box((-hw + 0.9, 0.62, zf - 0.3), (hw - 0.9, y_li + 0.1, zf + 0.1), _c("n_coeur"), name="Lueur_rdc",
                  **NEON)
            b.box((-hw + 0.85, y_li, zf - 0.5), (hw - 0.85, y_des + 0.02, zf + 0.05),
                  s["accent"] if brut["mur"] == "bois" else bois, name="Linteau")
            xs = np.linspace(-hw + 0.5, hw - 0.5, n_trav + 1)
            for i, x in enumerate(xs):
                bout = i in (0, n_trav)
                yt = ye + 0.02 if bout else y_des + 0.05
                b.box((x - 0.45, 0.58, zf - 0.8), (x + 0.45, yt, zf + 0.2), bois, name="Poteau")
            for k, ty in enumerate(types):
                xa, xb = xs[k] + 0.45, xs[k + 1] - 0.45
                xm = (xa + xb) / 2
                if ty == "koshi":
                    for j in range(n_k):
                        x = xa + (xb - xa) * (j + 0.5) / n_k
                        b.box((x - 0.26, 0.6, zf - 0.62), (x + 0.26, y_li + 0.02, zf - 0.35), bois, name="Koshi",
                              **PETIT)
                elif ty.startswith("boutique"):
                    nc = s["noren"] if ty == "boutique" else _c("noren_rouge" if s["noren"] == _c("noren")
                                                                else "noren")
                    for (u0, u1) in ((xa + 0.1, xm - 0.08), (xm + 0.08, xb - 0.1)):
                        b.box((u0, 3.9, zf - 0.75), (u1, y_li + 0.05, zf - 0.58), nc, name="Noren", **PETIT)
                else:
                    b.box((xa + 0.55, 0.6, zf - 0.55), (xb - 0.55, 6.6, zf - 0.35), _c("bois_sombre"), name="Porte")
            # auvent et rangée de lampions (lampion du milieu : la lumière de l'appel)
            _auvent(b, -hw + 0.3, hw - 0.3, zl + 0.7, zf + 0.3, y_au, 1.0, s["auvent"], _c("laque_rouge_ombre"),
                    t["rive"], n_rive=rive_au)
            xl = np.linspace(-hw + 1.8, hw - 1.8, n_l)
            im = int(np.argmin(np.abs(xl)))
            for i, x in enumerate(xl):
                lum = kit.lumiere(LUM_LANTERNE, 16, 1.3) if (lumiere and i == im) else None
                _chochin(b, float(x), y_des, zl + 1.45, r=1.3, h=2.5, lum=lum)
            # étage : fenêtres mushiko (étage haut : garde-corps laqué devant des fenêtres plus hautes)
            if haut:
                yw0, yw1 = y_au + 2.5, ye - 0.6
                b.box((-hw + 0.9, y_au + 1.5, zf - 0.95), (hw - 0.9, y_au + 2.2, zf - 0.6), s["accent"],
                      name="Garde_corps")
            else:
                yw0, yw1 = y_au + 1.25, ye - 0.3
            # fenêtres d'étage allumées derrière leurs barreaux (étage bas comme étage haut)
            # (maisons de 16 et plus : le lampion de plus est payé par la fenêtre d'étage, éteinte en papier ; les
            # maisons hautes à deux fenêtres en gardent une allumée)
            neon_f = "n_shoji" if L < 16 else None
            if n_fen == 1:
                w = min(9.0, L - 8.0)
                _fenetre(b, 0.0, yw0, yw1, w, zf, max(4, int(round(w / 1.55))) - (1 if niv >= 2 else 0), bois,
                         neon=neon_f)
            else:
                w = min(5.0, L / 2 - 4.6)
                for k_, xc in enumerate((-L / 4, L / 4)):
                    _fenetre(b, xc, yw0, yw1, w, zf, 4 if niv < 2 else 3, bois, neon="n_shoji" if k_ == 0 else None)
            # toit sur presque toute la largeur (les toits voisins se touchent presque : pas d'« épaules »
            # d'enduit entre deux maisons) ; cornes tournées vers la rue pour rester dans l'emprise
            xr = hw - 0.5
            top = _toit(b, -xr, xr, zl + 1.7, zb - 0.15, ye, ht, t, rives=("av",), cornes=("av",), seg=2,
                        boules=boules, releve=0.28, taille=ht * 0.78, a0_cornes=50.0, cornes_avant=True)
        return top

    top = _essais(b, construire, budget, 5)
    return {"emprise": (L, P), "hauteur": round(top, 2), "facade_d": 2.7}


# =====================================================================================================================
# D2 kura
# =====================================================================================================================

def kura(b, variant=0, largeur=14.0, profondeur=14.0, hauteur=18.0, neige=False, **params):
    """Kura (D2) : murs épais d'enduit blanc (v0) ou noir (v1), soubassement namako à joints blancs croisés, porte
    lourde dans un encadrement épais sous un petit auvent, volet(s) d'étage, corniche d'enduit, toit R1-rue d'ardoise
    sans cornes à blocs d'about. Accent volontairement sombre : aucun Neon, aucune lumière."""
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    v = int(variant) % 2
    s = palette.schema("kura", v)
    t = _schema_toit("ardoise", bool(neige))
    hw = L / 2 - 0.05
    zl = -P / 2
    zf = zl + 2.7
    zb = P / 2 - 0.05
    ht = 5.0
    yw = H - 1.7 - ht                 # haut des murs (bord du toit) ; faîte + blocs d'about = hauteur
    mur, joint, porte = s["mur"], s["joint"], s["porte"]
    cadre = kit.shade(mur, 0.86) if v == 0 else joint
    budget = _budget("kura", {"largeur": L}, v)

    def construire(niv):
        n_j = max(4, min(8, int(L / 2.0))) - (2 * niv)
        with b.group("Kura"):
            b.box((-hw, -0.2, zf - 0.7), (hw, 0.8, zb - 0.5), _c("pierre_sombre"), studs="top", name="Socle")
            b.box((-hw + 0.3, 0.75, zf), (hw - 0.3, yw + 0.04, zb - 1.0), mur, name="Murs")
            b.box((-hw + 0.2, 0.78, zf - 0.2), (hw - 0.2, 4.6, zf + 0.3), s["base"], name="Namako")
            # joints de namako en losanges (barres croisées, plans décalés de 0,03)
            for i in range(n_j):
                xc = -hw + 0.9 + (2 * hw - 1.8) * (i + 0.5) / n_j
                dx = 1.15 if i % 2 == 0 else -1.15
                zz = zf - 0.27 - 0.03 * (i % 2)
                b.bloc_entre((xc - dx, 1.05, zz), (xc + dx, 4.3, zz), 0.26, 0.12, joint, haut=(0, 0, -1),
                             name="Joint", **PETIT)
            # porte lourde dans son encadrement, bandes de fer, petit auvent
            b.box((-3.0, 0.81, zf - 0.5), (3.0, 8.4, zf + 0.2), cadre, name="Encadrement")
            b.box((-2.2, 0.84, zf - 0.75), (2.2, 7.6, zf - 0.45), porte, name="Porte")
            for yy in (2.6, 5.6):
                b.box((-2.25, yy, zf - 0.85), (2.25, yy + 0.35, zf - 0.7), _c("noir_kasagi"), name="Ferrure",
                      **PETIT)
            b.wedge((-3.7, 8.9, zf - 1.9), (3.7, 9.8, zf + 0.15), t["jupe"], down="-z", studs="top", name="Auvent")
            _rive(b, "av", -3.7, 3.7, 8.75, zf - 2.0, 0.5, t["rive"], n=1, ep=0.36, larg=0.4)
            # volets d'étage
            xs_v = (0.0,) if L < 20 else (-L / 4, L / 4)
            for xv in xs_v:
                b.box((xv - 1.9, yw - 4.9, zf - 0.45), (xv + 1.9, yw - 1.9, zf + 0.17), cadre, name="Encadrement")
                b.box((xv - 1.4, yw - 4.5, zf - 0.65), (xv + 1.4, yw - 2.3, zf - 0.4), porte, name="Volet")
            # bandeau (hachimaki) et corniche d'enduit à deux ressauts sous le toit
            b.box((-hw + 0.25, yw - 6.6, zf - 0.12), (hw - 0.25, yw - 6.1, zf + 0.15), cadre, name="Bandeau")
            b.box((-hw + 0.15, yw - 0.9, zf - 0.45), (hw - 0.15, yw + 0.06, zb - 0.75), kit.shade(mur, 0.94),
                  name="Corniche")
            top = _toit(b, -hw + 0.45, hw - 0.45, zl + 1.4, zb - 0.1, yw, ht, t, rives=("av",), cornes=(),
                        oni=True)
        return top

    top = _essais(b, construire, budget, 3)
    return {"emprise": (L, P), "hauteur": round(top, 2), "facade_d": 2.7}


# =====================================================================================================================
# D3 maison de thé / auberge
# =====================================================================================================================

def _karahafu(b, xc, y, z0, z1, w, hk, couleur, rive) -> None:
    """Pignon karahafu (courbe en arc) au-dessus d'une entrée : 3 planches de toit à studs en arc + rive claire au
    milieu. 4 pièces."""
    pts = [(xc - w / 2, y), (xc - w * 0.22, y + hk), (xc + w * 0.22, y + hk), (xc + w / 2, y)]
    for i in range(3):
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]
        dx, dy = xb - xa, yb - ya
        n = np.array([-dy, dx, 0.0]) / math.hypot(dx, dy)
        if n[1] < 0:
            n = -n
        b.bloc_entre((xa, ya, (z0 + z1) / 2), (xb, yb, (z0 + z1) / 2), z1 - z0 + 0.06 * (i % 2), 0.9 + 0.04 * (i % 2),
                     couleur, haut=tuple(n), studs="top", name="Karahafu")
    (xa, ya), (xb, yb) = pts[1], pts[2]
    b.bloc_entre((xa - 0.2, ya + 0.25, z0 - 0.15), (xb + 0.2, yb + 0.25, z0 - 0.15), 0.55, 0.4, rive,
                 haut=(0, 0, -1), name="Rive", **PETIT)


def auberge(b, variant=0, largeur=28.0, profondeur=28.0, hauteur=30.0, schema=0, neige=False, lumiere=True,
            **params):
    """Maison de thé (v0, 2 niveaux) ou auberge (v1, 3 niveaux) (D3) : rez-de-chaussée chaud (entrée à noren sous un
    pignon karahafu, treillis koshi) ; auvent tournant ; au 1er étage un balcon de laque rouge (plancher, garde-corps,
    5 poteaux) sous une rangée de 5 lampions (le lampion du milieu porte la lumière) ; étages en retrait (× 0,86 puis
    × 0,72 de large) ; toit R1-rue au sommet (enneigé si `neige`). Faîte = hauteur."""
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    v = int(variant) % 2
    brut, s = _schema_facade(schema)
    t = _schema_toit("tuile", bool(neige))          # toits R1 toujours violets (l'ardoise reste aux kura)
    tj = _schema_toit("tuile", False)
    hw = L / 2 - 0.05
    zl = -P / 2
    zb = P / 2 - 0.05
    bois = s["bois"]
    z1 = zl + 3.0                     # mur du rez-de-chaussée
    z2 = zl + 7.6                     # mur du 1er étage (derrière le balcon)
    y1 = 10.0                         # haut du rez-de-chaussée / bord de l'auvent tournant
    yd = 11.6                         # dessus du plancher du balcon
    w2 = hw * 0.82
    budget = _budget("auberge", {"largeur": L}, v)
    if v == 1:
        y2 = 19.4
        y3 = y2 + 6.4
        ht = max(5.0, H - 0.7 - y3)
    else:
        y2 = max(19.6, min(21.0, H - 9.0))
        ht = max(6.0, H - 0.7 - y2)

    def construire(niv):
        n_k = 4 if niv < 2 else 3                  # barreaux de treillis par côté (avant les cornes : la lueur)
        n_b2 = 6 if niv < 3 else 5
        boules = niv < 1
        with b.group("Auberge"):
            b.box((-hw, -0.2, z1 - 1.6), (hw, 0.8, zb - 0.6), s["socle"], studs="top", name="Socle")
            b.box((-hw + 0.15, 0.7, z1), (hw - 0.15, yd - 0.98, zb - 1.0), s["mur"], name="Corps")
            b.box((-hw + 0.9, 0.82, z1 - 0.3), (hw - 0.9, 7.1, z1 + 0.1), _c("n_coeur"), name="Lueur_rdc",
                  **NEON)
            b.box((-hw + 0.85, 7.0, z1 - 0.5), (hw - 0.85, y1 + 0.03, z1 + 0.05), bois, name="Linteau")
            xe = 4.4                                          # demi-largeur de l'entrée
            for x in (-hw + 0.5, -xe - 0.45, xe + 0.45, hw - 0.5):
                b.box((x - 0.45, 0.78, z1 - 0.8), (x + 0.45, y1 + 0.02, z1 + 0.2), bois, name="Poteau")
            for (xa, xb) in ((-hw + 0.9, -xe - 0.9), (xe + 0.9, hw - 0.9)):
                for j in range(n_k):
                    x = xa + (xb - xa) * (j + 0.5) / n_k
                    b.box((x - 0.36, 0.8, z1 - 0.62), (x + 0.36, 7.05, z1 - 0.35), bois, name="Koshi", **PETIT)
            for (u0, u1) in ((-xe + 0.1, -0.08), (0.08, xe - 0.1)):
                b.box((u0, 3.9, z1 - 0.75), (u1, 7.06, z1 - 0.58), s["noren"], name="Noren", **PETIT)
            # auvent tournant du rez-de-chaussée (jupe avant et retours), pignon karahafu sur l'entrée
            b.wedge((-hw + 0.3, y1, zl + 1.0), (hw - 0.3, yd, z2 - 3.6), tj["jupe"], down="-z", studs="top",
                    name="Jupe")
            _rive(b, "av", -hw + 0.3, hw - 0.3, y1, zl + 0.88, 0.9, tj["rive"], n=3)
            if boules:
                for sx in (-1, 1):
                    _corne(b, (sx * (hw - 1.5), y1 + 1.1, zl + 1.0), sx, -0.35, 1.5, tj["corne"], seg=2,
                           boules=False, a0=30, da=40)
            _karahafu(b, 0.0, yd - 0.1, zl + 0.9, z1 - 0.2, 2 * xe + 2.0, 2.2, tj["jupe"], tj["rive"])
            # balcon du 1er étage : plancher, garde-corps, poteaux de laque rouge
            b.box((-w2, yd - 1.0, z2 - 3.6), (w2, yd, z2 + 0.1), _c("bois_sombre"), studs="top", name="Balcon")
            b.box((-w2 + 0.1, yd - 0.02, z2 - 3.65), (w2 - 0.1, yd + 1.5, z2 - 3.25), _c("laque_rouge"),
                  name="Garde_corps")
            b.box((-w2, yd + 1.48, z2 - 3.7), (w2, yd + 1.85, z2 - 3.15), kit.shade(_c("laque_rouge"), 0.8),
                  studs="top", name="Main_courante")
            for x in np.linspace(-w2 + 0.4, w2 - 0.4, 5):
                b.box((x - 0.35, yd + 1.8, z2 - 3.6), (x + 0.35, y2 + 0.06, z2 - 2.9), _c("laque_rouge"),
                      name="Poteau_balcon")
            b.box((-w2 + 0.2, yd - 0.5, z2), (w2 - 0.2, y2 + 0.04, zb - 2.0), s["etage"], name="Etage")
            # shoji du 1er étage en papier éteint : son Neon paie le 5e lampion rouge, accroché juste devant
            _fenetre(b, 0.0, yd + 1.6, y2 - 1.5, 2 * w2 - 5.0, z2, n_b2, bois, larg_b=0.6, neon=None)
            # toit du 1er étage : jupe (auberge) ou toit du sommet (maison de thé), lampions sous son bord
            if v == 1:
                b.wedge((-w2 - 0.6, y2, z2 - 4.2), (w2 + 0.6, y2 + 2.4, z2 + 0.6), tj["jupe"], down="-z",
                        studs="top", name="Jupe")
                b.box((-w2 - 0.4, y2 - 0.45, z2 - 4.0), (w2 + 0.4, y2 + 0.02, z2), _c("laque_rouge_ombre"),
                      name="Sous_face")
                _rive(b, "av", -w2 - 0.6, w2 + 0.6, y2, z2 - 4.32, 0.9, tj["rive"], n=3)
                if boules:
                    for sx in (-1, 1):
                        _corne(b, (sx * (w2 + 0.5), y2 + 1.1, z2 - 4.2), sx, -0.35, 1.6, tj["corne"],
                               seg=2, boules=False, a0=30, da=40)
                y_acc = y2 - 0.45
                w3 = hw * 0.72
                z3 = z2 + 2.6
                b.box((-w3, y2 - 0.3, z3), (w3, y3 + 0.04, zb - 2.6), s["etage"], name="Etage")
                _fenetre(b, 0.0, y2 + 1.2, y3 - 0.6, 2 * w3 - 6.0, z3, 4 if niv < 2 else 3, bois, neon=None)
                xr = min(w3 + 1.4, hw - 2.3)
                top = _toit(b, -xr, xr, z3 - 1.6, zb - 2.2, y3, ht, t, rives=("av",), cornes=("av",),
                            seg=2, boules=boules, taille=1.5 * min(2.6, max(1.4, ht * 0.45)))
            else:
                b.box((-w2 - 0.4, y2 - 0.45, z2 - 4.0), (w2 + 0.4, y2 + 0.02, z2), _c("laque_rouge_ombre"),
                      name="Sous_face")
                y_acc = y2 - 0.45
                xr = min(w2 + 0.6, hw - 2.3)
                top = _toit(b, -xr, xr, z2 - 4.2, zb - 1.5, y2, ht, t, rives=("av", "g", "d"),
                            n_rive=3, cornes=("av",), seg=2, boules=boules, oni=niv < 2, taille=3.9)
            # rangée de 5 grands lampions rouges sous le bord (le 5e est payé par le shoji du 1er étage)
            xl = np.linspace(-w2 + 2.4, w2 - 2.4, 5)
            for i, x in enumerate(xl):
                lum = kit.lumiere(LUM_LANTERNE, 16, 1.3) if (lumiere and i == 2) else None
                _chochin(b, float(x), y_acc, z2 - 2.3, r=1.25, h=2.4, lum=lum)
        return top

    top = _essais(b, construire, budget, 4)
    return {"emprise": (L, P), "hauteur": round(top, 2), "facade_d": 3.0}


# =====================================================================================================================
# D6 connecteurs
# =====================================================================================================================

def connecteur(b, variant=0, largeur=8.0, profondeur=12.0, hauteur=16.0, neige=False, **params):
    """Connecteur (D6) entre deux bâtiments : v0 mur dobei d'enduit blanc sur socle de pierre à chaperon de tuiles,
    v1 le même en enduit ocre, v2 palissade de bambou et petit pin (enneigé si `neige`), v3 entrée de ruelle à noren
    (fond fermé par une porte allumée). Derrière, une maison basse (corps + toit à deux pans) ferme le fond jusqu'à
    `hauteur`. 1 Neon (un chōchin ou une petite fenêtre allumée), aucune lumière."""
    L, P, H = float(largeur), float(profondeur), float(hauteur)
    v = int(variant) % 4
    hw = L / 2 - 0.05
    zl = -P / 2
    zf = zl + 2.7
    zb = P / 2 - 0.05
    nom_toit = "ardoise" if v in (1, 3) else "tuile"
    t = _schema_toit(nom_toit, bool(neige))
    budget = _budget("connecteur", {"largeur": L}, v)
    zm0 = zf + 3.2                   # façade de la maison du fond
    yh = max(8.0, H - 3.6)           # bord de son toit

    def maison_fond(couleur):
        b.box((-hw + 0.1, 0.0, zm0), (hw - 0.1, yh + 0.04, zb - 0.6), couleur, name="Maison_fond")
        zm = (zm0 - 0.6 + zb) / 2
        b.wedge((-hw + 0.05, yh, zm0 - 0.6), (hw - 0.05, H, zm), t["pente"], down="-z", studs="top", name="Pan")
        b.wedge((-hw + 0.05, yh, zm), (hw - 0.05, H, zb), t["jupe"], down="+z", studs="top", name="Pan")
        return zm

    def construire(niv):
        with b.group("Connecteur"):
            if v in (0, 1):
                mur = _c("enduit" if v == 0 else "enduit_ocre")
                b.box((-hw, -0.2, zf - 0.35), (hw, 1.8, zf + 1.25), _c("pierre_sombre"), studs="top", name="Socle")
                b.box((-hw + 0.05, 1.7, zf), (hw - 0.05, 7.6, zf + 0.9), mur, name="Mur")
                b.box((-hw + 0.1, 6.9, zf - 0.08), (hw - 0.1, 7.3, zf + 0.98), _c("bois_sombre"), name="Bandeau",
                      **PETIT)
                b.wedge((-hw, 7.6, zf - 0.75), (hw, 8.8, zf + 0.45), t["jupe"], down="-z", studs="top",
                        name="Chaperon")
                b.wedge((-hw, 7.6, zf + 0.45), (hw, 8.8, zf + 1.65), t["jupe"], down="+z", studs="top",
                        name="Chaperon")
                _rive(b, "av", -hw + 0.3, hw - 0.3, 7.45, zf - 0.85, 0.0, t["rive"], n=1, ep=0.32, larg=0.4)
                maison_fond(kit.shade(_c("bois"), 0.95) if v == 0 else _c("bois_sombre"))
                # chōchin sur potence (1 Neon) sur le mur blanc ; le mur ocre (v1) reste sombre (budget Neon)
                b.box((-0.2, 6.35, zf - 1.55), (0.2, 6.65, zf + 0.05), _c("bois_sombre"), name="Potence", **PETIT)
                _chochin(b, 0.0, 6.36, zf - 1.25, r=0.5, h=1.25, corps="n_lanterne" if v == 0 else "laque_rouge")
            elif v == 2:
                b.box((-hw, -0.2, zf - 0.35), (hw, 0.8, zf + 1.25), _c("pierre_sombre"), studs="top", name="Socle")
                b.box((-hw + 0.05, 0.75, zf), (hw - 0.05, 6.4, zf + 0.6), _c("bambou"), name="Palissade")
                for yy in (2.0, 5.2):
                    b.box((-hw + 0.1, yy, zf - 0.2), (hw - 0.1, yy + 0.35, zf + 0.75), _c("bois_sombre"),
                          name="Lien", **PETIT)
                b.box((-hw + 0.1, 6.35, zf - 0.15), (hw - 0.1, 6.8, zf + 0.75), _c("bambou_clair"), studs="top",
                      name="Chaperon")
                zm = maison_fond(_c("bois_sombre"))
                # petit pin derrière la palissade : tronc et deux plateaux d'aiguilles (neige dessus si neige)
                xp = -hw * 0.35
                b.cyl_entre((xp, 0.7, zf + 2.0), (xp + 0.6, 9.5, zf + 1.8), 0.35, _c("tronc"), name="Tronc")
                c_haut = _c("neige") if neige else _c("pin_clair")
                b.cyl((xp - 0.2, 7.7, zf + 1.9), 2.2, 1.1, _c("pin"), studs="top", name="Pin")
                b.cyl((xp + 0.7, 9.8, zf + 1.8), 1.8, 1.0, c_haut, studs="top", name="Pin")
                # petite fenêtre allumée de la maison du fond (1 Neon)
                _fenetre(b, hw * 0.45, 8.6, 10.8, min(2.6, L * 0.3), zm0, 2, _c("bois_sombre"))
            else:
                zr = zf + 5.4                 # fond de la ruelle (porte allumée)
                b.box((-hw, -0.2, zf - 0.35), (hw, 0.3, zr + 0.2), _c("dalle"), studs="top", name="Dalles")
                for sx in (-1, 1):
                    b.box((min(sx * (hw - 0.65), sx * (hw - 0.03)), 0.25, zf),
                          (max(sx * (hw - 0.65), sx * (hw - 0.03)), 9.2, zr + 0.25), _c("enduit"),
                          name="Mur_ruelle")
                    b.box((sx * (hw - 0.6) - 0.35, 0.28, zf - 0.55), (sx * (hw - 0.6) + 0.35, 9.0, zf + 0.25),
                          _c("bois_sombre"), name="Poteau")
                b.box((-hw + 0.1, 8.0, zf - 0.6), (hw - 0.1, 8.9, zf + 0.3), _c("bois_sombre"), name="Linteau")
                b.wedge((-hw + 0.05, 8.9, zf - 1.3), (hw - 0.05, 9.9, zf + 0.6), t["jupe"], down="-z",
                        studs="top", name="Auvent")
                b.box((-hw + 0.8, 4.8, zf - 0.2), (hw - 0.8, 8.02, zf - 0.05), _c("noren_rouge"), name="Noren",
                      **PETIT)
                b.box((-hw + 0.7, 0.25, zr), (hw - 0.7, 9.2, zr + 0.6), _c("bois_sombre"), name="Fond_ruelle")
                b.box((-1.6, 0.6, zr - 0.3), (1.6, 6.4, zr + 0.1), _c("n_shoji"), name="Porte_allumee", **NEON)
                b.box((-0.2, 0.55, zr - 0.5), (0.2, 6.45, zr - 0.25), _c("bois_sombre"), name="Barreau", **PETIT)
                maison_fond(_c("enduit_ocre"))
        return H

    top = _essais(b, construire, budget, 1)
    return {"emprise": (L, P), "hauteur": round(top, 2), "facade_d": 2.7}


# =====================================================================================================================
# D5 passage de sanctuaire
# =====================================================================================================================

def _torii(b, cx, cz, H, S, y0=0.0) -> None:
    """Torii myōjin (STYLE § 4.0) : piliers ronds rouges sur pieds noirs, nuki traversant, poinçon nu (jamais de
    plaque), shimaki rouge, kasagi noir à bouts relevés (studs dessus). 10 pièces."""
    r = 0.08 * S + 0.15
    rouge, noir = _c("laque_rouge"), _c("noir_kasagi")
    for sx in (-1, 1):
        b.cyl((cx + sx * S / 2, y0 + 0.5, cz), r * 1.3, 1.2, noir, studs="top", name="Kamebara", **PETIT)
        b.cyl((cx + sx * S / 2, y0 + (H * 0.86 + 1.05) / 2, cz), r, H * 0.86 - 1.05, rouge, name="Hashira")
    yn = y0 + H * 0.70
    b.boxc((cx, yn, cz), (S * 1.5, 0.09 * H, 1.5 * r), rouge, name="Nuki")
    b.boxc((cx, (yn + y0 + H * 0.86) / 2, cz), (0.9 * r, y0 + H * 0.86 - yn, 1.1 * r), rouge, name="Gakuzuka", **PETIT)
    b.boxc((cx, y0 + H * 0.9, cz), (S * 1.72, 0.08 * H, 2.3 * r), rouge, name="Shimaki")
    yk = y0 + H * 0.94
    Lk = S * 2.1
    lm = Lk * 0.62
    ek = 0.085 * H
    b.boxc((cx, yk + ek / 2, cz), (lm, ek, 2.8 * r), noir, studs="top", name="Kasagi", **PETIT)
    for sx in (-1, 1):
        p0 = (cx + sx * (lm / 2 - 0.3), yk + ek / 2, cz)
        p1 = (cx + sx * Lk / 2, yk + ek / 2 + 0.06 * H, cz)
        b.bloc_entre(p0, p1, 2.8 * r + 0.06, ek + 0.04, noir, studs="top", name="Kasagi", **PETIT)


def _toro(b, x, z, y0=0.0, k=1.0, lum=None, allume=True, simple=False) -> None:
    """Petite lanterne de pierre (tōrō) : socle, fût, foyer Neon, chapeau à pans, joyau. 6 pièces, 1 Neon."""
    ps, pd = _c("pierre"), kit.shade(_c("pierre"), 0.82)
    b.cyl((x, y0 + 0.35 * k, z), 1.0 * k, 0.7 * k, pd, studs="top", name="Toro_socle")
    b.cyl((x, y0 + 1.9 * k, z), 0.42 * k, 2.4 * k, ps, name="Toro_fut")
    if allume:
        b.boxc((x, y0 + 3.85 * k, z), (1.2 * k, 1.5 * k, 1.2 * k), _c("n_papier"), name="Toro_foyer", lumiere=lum,
               **NEON)
    else:
        b.boxc((x, y0 + 3.85 * k, z), (1.2 * k, 1.5 * k, 1.2 * k), _c("papier"), name="Toro_foyer", **PETIT)
    b.boxc((x, y0 + 4.8 * k, z), (2.4 * k, 0.4 * k, 2.4 * k), pd, studs="top", name="Toro_chapeau")
    if simple:
        return
    b.wedge((x - 1.1 * k, y0 + 5.0 * k, z - 1.1 * k), (x + 1.1 * k, y0 + 5.8 * k, z + 1.1 * k), ps, down="-z",
            studs="top", name="Toro_chapeau")
    b.ball((x, y0 + 6.05 * k, z + 0.3 * k), 0.36 * k, ps, name="Toro_joyau", **PETIT)


def passage_sanctuaire(b, variant=0, largeur=16.0, profondeur=16.0, lumiere=False, **params):
    """Passage de sanctuaire (D5) : cour de gravier, allée de dalles, torii (écart 7) à d 2, deux petites lanternes de
    pierre, clôture basse de part et d'autre ; fond fermé par un mur de pierre à chaperon de 12-13 (v0) ou par un
    petit sanctuaire fermé (hokora) devant un mur plus bas (v1). Lumière (lanterne de gauche) seulement si
    `lumiere=True`."""
    L, P = float(largeur), float(profondeur)
    v = int(variant) % 2
    hw = L / 2 - 0.05
    zl = -P / 2
    zb = P / 2 - 0.05
    S, Ht = 7.0, 12.4
    budget = _budget("passage_sanctuaire", {"largeur": L}, v)

    def construire(niv):
        with b.group("Passage_sanctuaire"):
            b.box((-hw + 0.03, -0.2, zl + 0.3), (hw - 0.03, 0.3, zb - 0.4), _c("gravier"), studs="top",
                  name="Gravier")
            zfond = zb - (2.6 if v == 0 else 9.0)
            n_d = 3 - min(niv, 2)
            for i in range(n_d):
                za = zl + 0.6 + (zfond - zl - 0.8) * i / n_d
                zz = zl + 0.6 + (zfond - zl - 0.8) * (i + 1) / n_d - 0.3
                b.box((-1.9 - 0.15 * (i % 2), 0.25, za), (1.9 + 0.15 * (i % 2), 0.45 + 0.03 * i, zz),
                      _c("dalle_claire" if i % 2 == 0 else "dalle"), studs="top", name="Dalle")
            _torii(b, 0.0, zl + 2.2, Ht, S, y0=0.25)
            for sx in (-1, 1):
                lum = kit.lumiere(LUM_LANTERNE, 16, 1.2) if (lumiere and sx < 0) else None
                _toro(b, sx * 5.4, zl + 5.2, y0=0.25, k=1.0, lum=lum, allume=sx < 0, simple=niv >= 2)
            # clôture basse (tamagaki) de part et d'autre du torii
            for sx in (-1, 1):
                if niv >= 2:
                    break
                xa, xb = sx * (S / 2 + 1.6), sx * (hw - 0.2)
                b.box((min(xa, xb), 0.25, zl + 1.2), (max(xa, xb), 2.6, zl + 1.6), _c("bois_sombre"),
                      name="Cloture")
                if niv < 1:
                    b.box((min(xa, xb) - 0.05, 2.55, zl + 1.05), (max(xa, xb) + 0.05, 2.95, zl + 1.75),
                          _c("laque_rouge"), studs="top", name="Cloture_lisse")
            if v == 0:
                b.box((-hw + 0.06, -0.15, zb - 2.6), (hw - 0.06, 12.0, zb - 0.2), _c("pierre"), name="Mur_fond")
                b.box((-hw, 12.0 - 0.02, zb - 2.9), (hw, 12.8, zb - 0.05), _c("pierre_sombre"), studs="top",
                      name="Chaperon")
                b.box((-hw + 0.3, 0.3, zb - 2.9), (hw - 0.3, 3.0, zb - 2.55), _c("pierre_sombre"), name="Soubassement")
            else:
                b.box((-hw + 0.06, -0.15, zb - 2.0), (hw - 0.06, 8.0, zb - 0.2), _c("pierre"), name="Mur_fond")
                b.box((-hw, 7.98, zb - 2.3), (hw, 8.7, zb - 0.05), _c("pierre_sombre"), studs="top",
                      name="Chaperon")
                # hokora : socle, marches, corps fermé de laque, porte sombre à lueur, toit à pignon et rive
                zh0, zh1 = zfond, zb - 2.1
                b.box((-4.0, 0.25, zh0), (4.0, 1.6, zh1), _c("pierre_sombre"), studs="top", name="Hokora_socle")
                if niv < 2:
                    b.box((-2.2, 0.28, zh0 - 1.2), (2.2, 0.9, zh0 + 0.1), _c("pierre"), studs="top", name="Marche")
                b.box((-3.0, 1.55, zh0 + 1.0), (3.0, 6.2, zh1 - 0.5), _c("laque_rouge"), name="Hokora")
                b.box((-1.5, 1.8, zh0 + 0.75), (1.5, 5.3, zh0 + 1.05), _c("n_papier"), name="Hokora_lueur", **NEON)
                if niv < 2:
                    b.box((-0.2, 1.75, zh0 + 0.55), (0.2, 5.35, zh0 + 0.8), _c("bois_sombre"), name="Barreau",
                          **PETIT)
                zmh = (zh0 + zh1) / 2
                b.wedge((-4.2, 6.2, zh0 - 0.2), (4.2, 8.6, zmh), _c("tuile"), down="-z", studs="top", name="Pan")
                b.wedge((-4.2, 6.2, zmh), (4.2, 8.6, zh1 + 0.2), _c("tuile"), down="+z", studs="top", name="Pan")
                _rive(b, "av", -4.2, 4.2, 6.05, zh0 - 0.32, 0.6, _c("rive"), n=1, ep=0.3, larg=0.42)
        return 13.2 if v == 0 else 13.2

    top = _essais(b, construire, budget, 3)
    return {"emprise": (L, P), "hauteur": top, "torii_d": 2.2}


# =====================================================================================================================
# C7 sud : la grande porte (rōmon)
# =====================================================================================================================

def romon(b, variant=0, largeur=44.0, profondeur=40.0, hauteur=150.0, **params):
    """Grande porte de la ville-château (repère du milieu sud), à l'échelle exagérée : base de pierre fruitée (0,2 H)
    percée d'un grand passage voûté fermé au fond par une porte sombre cloutée d'or ; niveau bas à poteaux de laque
    rouge où pend un énorme chōchin (lumière 1 : portée 40, luminosité 2,5) ; auvent tournant à cornes ; balcon ;
    niveau haut d'enduit blanc à 6 fenêtres allumées (lumière 2 : fenêtre) ; grand toit R1 complet à cornes d'ivoire,
    épis dorés et pignon chidori. Remplit largeur × profondeur, avant à local z = -profondeur/2."""
    W, P, H = float(largeur), float(profondeur), float(hauteur)
    k = H / 150.0
    hw = W / 2 - 0.05
    zl = -P / 2
    zb = P / 2 - 0.05
    pierre, pierre_s = _c("pierre"), _c("pierre_sombre")
    rouge, rouge_o = _c("laque_rouge"), _c("laque_rouge_ombre")
    bois_s, noir = _c("bois_sombre"), _c("noir_kasagi")
    t = _schema_toit("tuile")
    t_or = _c("or")
    yb = 0.2 * H                      # dessus de la base de pierre (30)
    wp = 8.0 * k                      # demi-largeur du passage
    yv = 12.5 * k                     # naissance de la voûte
    hb = 3.2 * k                      # fruit (talus) de la base
    with b.group("Romon"):
        with b.group("Base"):
            for sx in (-1, 1):
                xa, xb = sx * (wp + 0.02), sx * hw
                b.box((min(xa, xb), -0.2, zl + hb), (max(xa, xb), yb * 0.55, zb), pierre, studs="top", name="Pile")
                xa2, xb2 = sx * (wp + 0.06), sx * (hw - 1.2)
                b.box((min(xa2, xb2), yb * 0.55 - 0.02, zl + hb + 0.6), (max(xa2, xb2), yb - 1.2, zb - 0.6),
                      pierre, studs="top", name="Pile")
                xt0, xt1 = sorted((sx * (wp + 0.1), sx * (hw - 0.03)))
                b.wedge((xt0, -0.2, zl + 0.02), (xt1, yb * 0.55, zl + hb), pierre, down="-z", name="Talus")
                xt0, xt1 = sorted((sx * (wp + 0.12), sx * (hw - 1.23)))
                b.wedge((xt0, yb * 0.55 - 0.02, zl + hb), (xt1, yb - 1.2, zl + hb + 0.6), pierre, down="-z",
                        name="Talus")
                # pierres d'angle sombres (chaînage) sur la face avant
                xc = sx * (hw - 2.75)
                for j in range(2):
                    y0 = 2.0 + j * yb * 0.28
                    b.box((xc - 2.5, y0, zl + hb - 0.25 - 0.06 * j), (xc + 2.5, y0 + 3.2 * k, zl + hb + 0.5),
                          pierre_s, name="Chainage")
            b.box((-wp - 0.5, yv + wp - 0.6, zl + hb + 0.65), (wp + 0.5, yb - 1.17, zb - 0.65), pierre,
                  name="Linteau")
            b.box((-wp - 0.1, yv + wp - 0.55, zl + hb + 0.3), (wp + 0.1, yb - 1.25, zl + hb + 0.7), pierre,
                  name="Tympan")
            b.box((-hw + 0.6, yb - 1.25, zl + hb - 0.3), (hw - 0.6, yb + 0.5, zb - 0.2), pierre_s, studs="top",
                  name="Corniche")
            # voûte : claveaux en arc (anneau plat de 7 pièces) et écoinçons
            b.anneau((0, yv, zl + hb + 0.35), wp + 0.9, 1.0, [pierre_s, kit.shade(pierre_s, 1.12)], 14, axe="z",
                     arc=180, section="plat", largeur=1.8, name="Claveau")
            for sx in (-1, 1):
                b.part("block", (3.2 * k, 3.2 * k, 0.6), (sx * (wp - 0.6), yv + wp - 0.9, zl + hb + 0.45),
                       kit.rot_z(45), pierre, name="Ecoincon")
            # passage : sol, porte sombre au fond (deux vantaux), bandes et clous d'or
            b.box((-wp - 0.05, -0.15, zl + 0.2), (wp + 0.05, 0.4, zb - 0.3), pierre_s, studs="top",
                  name="Sol_passage")
            zp = zl + 12.0 * k
            b.box((-wp + 0.1, 0.35, zp), (wp - 0.1, yv + wp - 0.55, zp + 1.2), _c("roche_ombre"), name="Fond_porte")
            for sx in (-1, 1):
                b.box((sx * 0.08, 0.4, zp - 0.5), (sx * (wp - 0.3), yv + 2.5, zp + 0.05), bois_s, name="Vantail")
                for yy in (yv * 0.35, yv * 0.85):
                    b.box((sx * 0.3, yy, zp - 0.62), (sx * (wp - 0.6), yy + 0.6, zp - 0.45), t_or, name="Ferrure",
                          **PETIT)
        with b.group("Niveau_bas"):
            y0 = yb + 0.5
            b.box((-hw + 1.0, y0 - 0.02, zl + hb - 0.6), (hw - 1.0, y0 + 1.2, zb - 1.0), bois_s, studs="top",
                  name="Plancher")
            ytb = 0.4267 * H                    # bas des poutres (64)
            zc = zl + hb + 7.0                  # mur du cœur (en retrait derrière la colonnade)
            b.box((-14.8 * k, y0 + 1.1, zc), (14.8 * k, ytb + 0.1, zb - 4.0), _c("enduit"), name="Coeur")
            # deux grands panneaux de shoji allumés derrière des barreaux, de part et d'autre du chōchin
            for sx in (-1, 1):
                _fenetre(b, sx * 12.5 * k, y0 + 5.0, ytb - 8.0, 4.4 * k, zc, 3, bois_s)
            xs = [-16.5 * k, -8.5 * k, 8.5 * k, 16.5 * k]
            for x in xs:
                b.cyl((x, (y0 + 1.1 + ytb) / 2, zl + hb + 0.9), 1.15, ytb - y0 - 1.1 + 0.04, rouge, name="Poteau")
            for x in (xs[0], xs[-1]):
                b.cyl((x, (y0 + 1.1 + ytb) / 2, zb - 2.5), 1.15, ytb - y0 - 1.1 + 0.04, rouge, name="Poteau")
            b.box((-17.9 * k, ytb, zl + hb - 0.1), (17.9 * k, ytb + 2.4, zl + hb + 2.0), rouge, name="Poutre")
            b.box((-17.5 * k, ytb + 2.38, zl + hb + 0.2), (17.5 * k, ytb + 4.0, zb - 2.0), bois_s, name="Consoles")
            for x in (-hw * 0.55, 0.0, hw * 0.55):
                b.boxc((x, ytb + 1.2, zl + hb - 0.2), (2.4, 1.2, 0.3), t_or, name="Ferrure", **PETIT)
            # l'énorme chōchin (r 5,5) : corps Neon, chapeau et culot noirs, deux cerclages, cordon
            rc, hc = 5.5 * k, 14.0 * k
            yc = ytb - 1.4 - hc / 2
            xc_, zc_ = 0.0, zl + hb + 6.2
            b.cyl((xc_, yc, zc_), rc, hc, _c("n_lanterne"), name="Grand_chochin",
                  lumiere=kit.lumiere(LUM_LANTERNE, 40, 2.5), **NEON)
            b.cyl((xc_, yc + hc / 2 + 0.45, zc_), rc * 0.72, 1.0, noir, name="Chapeau")
            b.cyl((xc_, yc - hc / 2 - 0.45, zc_), rc * 0.72, 1.0, noir, name="Culot")
            for f in (-0.22, 0.22):
                b.cyl((xc_, yc + f * hc, zc_), rc + 0.12, 0.45, noir, name="Cerclage", **PETIT)
            b.cyl((xc_, (yc + hc / 2 + 0.9 + ytb + 0.1) / 2, zc_), 0.35, ytb + 0.1 - (yc + hc / 2 + 0.9) + 0.04,
                  noir, name="Cordon", **PETIT)
            b.cyl((xc_, yc - hc / 2 - 1.3, zc_), 0.9, 0.9, t_or, name="Gland", **PETIT)
        with b.group("Toit_bas"):
            # auvent tournant (jupe R1) autour du niveau haut, rangée de chōchin sous son bord avant
            yj = ytb + 4.0
            hj = 13.0 * k                       # jupe lourde : la porte se lit « coiffée », pas comme une tour
            x0, x1, z0, z1 = -hw + 0.9, hw - 0.9, zl + 1.6, zb - 1.6
            a = 9.5 * k
            t_j = dict(t)
            b.wedge((x0, yj, z0), (x1, yj + hj, z0 + a), t_j["jupe"], down="-z", studs="top", name="Jupe")
            b.wedge((x0, yj, z1 - a), (x1, yj + hj, z1), t_j["jupe"], down="+z", studs="top", name="Jupe")
            b.wedge((x0, yj, z0 + a), (x0 + a, yj + hj, z1 - a), t_j["jupe_cote"], down="-x", studs="top",
                    name="Jupe")
            b.wedge((x1 - a, yj, z0 + a), (x1, yj + hj, z1 - a), t_j["jupe_cote"], down="+x", studs="top",
                    name="Jupe")
            b.box((x0 + a + 0.05, yj + 0.03, z0 + a + 0.05), (x1 - a - 0.05, yj + hj + 0.02, z1 - a - 0.05),
                  t_j["noyau"], name="Coeur")
            b.box((x0 + 0.6, yj - 0.6, z0 + 0.1), (x1 - 0.6, yj + 0.02, z0 + a - 0.05), rouge_o, name="Sous_face")
            for f in ("av", "g", "d"):
                if f == "av":
                    _rive(b, f, x0, x1, yj, z0 - 0.3, hj * 0.42, t_j["rive"], n=3, ep=0.8, larg=1.4)
                else:
                    _rive(b, f, z0, z1, yj, (x0 - 0.3) if f == "g" else (x1 + 0.3), hj * 0.42, t_j["rive"], n=3,
                          ep=0.8, larg=1.4)
            for (cx, cz, sx, sz) in ((x0, z0, -1, -0.4), (x1, z0, 1, -0.4), (x0, z1, -1, 0.4), (x1, z1, 1, 0.4)):
                _corne(b, (cx - 0.9 * sx, yj + hj * 0.42 + 0.6, cz - 0.6 * sz), sx, sz, 5.0 * k, t_j["corne"],
                       seg=3 if sz < 0 else 2, boules=True, a0=40, da=34)
            for x in (-12.5 * k, 12.5 * k):
                _chochin(b, float(x), yj - 0.6, zl + 2.1, r=0.95, h=2.4)
        with b.group("Niveau_haut"):
            yh0 = yj + hj
            # balcon (plancher en couronne sur le toit bas, garde-corps rouge et main courante)
            xh, zh0, zh1 = 11.5 * k, zl + 10.5, zb - 10.5
            b.box((-xh - 2.4, yh0 - 0.5, zh0 - 2.4), (xh + 2.4, yh0 + 0.6, zh1 + 2.4), bois_s, studs="top",
                  name="Balcon")
            b.box((-xh - 2.3, yh0 + 0.58, zh0 - 2.3), (xh + 2.3, yh0 + 2.4, zh0 - 1.9), rouge, name="Garde_corps")
            for sx in (-1, 1):
                b.box((sx * (xh + 1.9) - 0.2, yh0 + 0.58, zh0 - 2.3), (sx * (xh + 1.9) + 0.2, yh0 + 2.36, zh1 + 2.3),
                      rouge, name="Garde_corps")
            b.box((-xh - 2.4, yh0 + 2.38, zh0 - 2.45), (xh + 2.4, yh0 + 2.9, zh0 - 1.75), kit.shade(rouge, 0.8),
                  studs="top", name="Main_courante")
            yh1 = 0.733 * H                     # haut du niveau haut (110)
            b.box((-xh, yh0 + 0.5, zh0), (xh, yh1 + 0.05, zh1), rouge_o, name="Niveau_haut")
            for sx in (-1, 1):
                b.box((sx * xh - 0.6, yh0 + 0.55, zh0 - 0.4), (sx * xh + 0.6, yh1 + 0.02, zh0 + 0.8), bois_s,
                      name="Poteau")
            b.box((-xh - 0.3, yh1 - 3.0, zh0 - 0.45), (xh + 0.3, yh1 - 1.8, zh0 + 0.2), bois_s, name="Nageshi")
            # 4 fenêtres allumées sur l'avant (3 × 5 au moins), 1 sur chaque côté
            wf = 3.4
            xs_f = np.linspace(-xh + 3.2, xh - 3.2, 4)
            for i, x in enumerate(xs_f):
                lum = kit.lumiere(LUM_FENETRE, 30, 2.0) if i == 1 else None
                _fenetre(b, float(x), yh0 + 9.0, yh1 - 8.0, wf, zh0, 3, bois_s, lum=lum)
            # consoles (masugumi) sous le grand toit
            b.box((-xh - 1.0, yh1, zh0 - 1.0), (xh + 1.0, yh1 + 1.6, zh1 + 1.0), bois_s, name="Consoles")
            b.box((-xh - 2.2, yh1 + 1.58, zh0 - 2.2), (xh + 2.2, yh1 + 3.0, zh1 + 2.2), rouge_o, name="Consoles")
        with b.group("Grand_toit"):
            yt = yh1 + 3.0
            htt = H - 5.4 - yt
            xt, zt0, zt1 = hw - 1.8, zl + 2.4, zb - 2.4
            top = _toit(b, -xt, xt, zt0, zt1, yt, htt, t, rives=("av", "ar", "g", "d"),
                        n_rive=3, cornes=("av", "ar"), seg=3, boules=True, taille=6.0 * k, oni=True, releve=0.3,
                        jupe=0.5, epis=t_or, a0_cornes=40, ep_rive=0.9 * k, larg_rive=1.5 * k)
            # pignon chidori sur l'avant (2 pans + rive) et joyau d'or au milieu du faîtage
            a = min(2 * xt, zt1 - zt0) * 0.22
            ya = yt + htt * 0.42
            zc0 = zt0 + a * 0.35
            b.wedge((-7.0 * k, ya - 2.0, zc0), (0.0, ya + 6.0 * k, zc0 + 6.0), t["jupe_cote"], down="-x",
                    studs="top", name="Chidori")
            b.wedge((0.0, ya - 2.0, zc0), (7.0 * k, ya + 6.0 * k, zc0 + 6.0), t["jupe_cote"], down="+x",
                    studs="top", name="Chidori")
            b.box((-4.2 * k, ya - 1.95, zc0 - 0.05), (4.2 * k, ya + 1.6 * k, zc0 + 0.4), _c("enduit"), name="Tympan")
            for sx in (-1, 1):
                b.bloc_entre((sx * 7.4 * k, ya - 2.3, zc0 - 0.2), (0.0, ya + 6.4 * k, zc0 - 0.2), 0.9, 0.5,
                             t["rive"], haut=(0, 0, -1), name="Rive", **PETIT)
            b.cyl((0, top + 0.8, 0), 0.8, 1.6, t_or, name="Hoju", **PETIT)
            b.ball((0, top + 2.4, 0), 1.3, t_or, name="Hoju", **PETIT)
    return {"emprise": (W, P), "hauteur": round(top + 3.7, 2), "chochin": (0.0, round(yc, 2), round(zc_, 2))}
