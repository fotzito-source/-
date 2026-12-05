#!/usr/bin/env python3
"""Carte Onigashima (CarteOnigashima) : assemble toute la carte d'après plan.py (cotes) et assets/*.py.

Interface attendue par rendu.py :
- `build_carte(seed=7) -> Builder` : toute la carte, pivot = origine = centre de la pelouse au niveau du sol (y = 0) ;
- `meta() -> dict` : {"nom": "CarteOnigashima", "version": …, "ambiance": plan.AMBIANCE} (nom du modèle et des
  fichiers exportés ; ambiance de la place de démo) ;
- `verifications(b) -> dict` : contrôles (la liste « problemes » doit rester vide ; « provisoires » informe) ;
- `VUES` = plan.VUES : {nom: ((x, y, z) caméra, (x, y, z) cible, champ vertical en degrés)}.

Ordre de construction (SPECS.md § 9) :
1. sol (STYLE § 4.F) : pelouse en damier de cases de 32, trottoir intérieur en dalles de pierre deux tons, bordures
   4 + 4 rouge et pierre sombre, route pavée à tirets et passages de pierre, trottoir extérieur en trois bandes de
   planches, sol sombre de la couronne, esplanade nord (allée de dalles, cour de gravier), mur de fond de pierre à
   chaperon d'ardoise, traces discrètes des parcelles (facultatives), repères du jeu (dossier Reperes) ;
2. tapis roulant (assets/tapis.py), pièces du U (assets/centre.py) ;
3. couronne : chaque emplacement de plan.CEINTURE (assets/maisons.py, edifices.py, falaises.py ; un « socle »
   (piton) est posé d'abord, l'édifice sur son plateau), barrière invisible des façades, fonds de baie, murs d'angle ;
4. ciel (l'île d'Onigashima : assets/onigashima.py ; nuages, brumes, lanternes volantes, guirlandes, couronne
   lointaine : assets/ciel.py), mobilier (assets/nature.py, assets/mobilier.py) ;
5. découpage du groupe Sol en blocs de 64 × 64.

Chaque module d'assets est importé à part : un module ou une fonction absente, ou qui lève une exception, est
remplacé par un bloc provisoire lavande à l'emprise de l'emplacement (groupe Provisoire/<id>) et listé dans
`verifications(b)["provisoires"]` : la carte se construit toujours. Chaque appel est mesuré (pièces, Neon,
transparentes, lumières) et comparé à plan.budget_appel (par appel), plan.BUDGETS (par module), plan.BUDGET_CARTE
et plan.BUDGET_LUMIERES (PointLight de toute la carte).

    python carte.py                     # build/parts.json + vérifications (résumé)
    python carte.py --stats             # + pièces par groupe racine et par module, appels hors budget
    python carte.py --export DOSSIER    # + export Roblox avec Lune (.rbxm, .rbxmx, -demo.rbxl), sans Blender
"""

from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

import plan  # noqa: E402
from kit import (GROUPE_REPERES, Builder, _faces_confondues, a_lumiere, bornes, controles,  # noqa: E402
                 exporter_roblox, mix)
from palette import c as coul  # noqa: E402

NOM = "CarteOnigashima"
VERSION = "1.0"
VUES = dict(plan.VUES)

MODULES_ASSETS = ("onigashima", "ciel", "falaises", "edifices", "maisons", "tapis", "centre", "nature", "mobilier")

# --- Couleurs du sol (palette.py, STYLE.md § 2.2 et § 4.F, validées dans l'esquisse « rue ») ---------------------
PELOUSE = (coul("pelouse"), coul("pelouse_claire"))            # damier de cases de 32
DALLES = (coul("dalle"), coul("dalle_claire"))                 # trottoir intérieur, allée de l'esplanade
PLANCHES = (coul("planche_claire"), coul("planche"), coul("planche_claire"))   # trottoir extérieur, 3 bandes de 6
PAVE = coul("pave")                                            # route, abords de l'esplanade
INCRUSTE = coul("pierre_inlay")                                # tirets de voie, passages
ROUGE = coul("bordure_rouge")                                  # bordures 4 + 4 avec la pierre sombre
PIERRE_SOMBRE = coul("pierre_sombre")
GRAVIER = coul("gravier")                                      # cour du sanctuaire
SOL_COURONNE = coul("pierre_sombre")
MUR = coul("pierre_sombre")                                    # mur de fond
CHAPERON = coul("ardoise")                                     # chaperon d'ardoise du mur de fond et des murs d'angle
RIVE = coul("rive")                                            # liseré clair sous les chaperons (R4)
FOND_BAIE = coul("enduit")                                     # fonds de baie, murs d'angle (dobei)
TRACE = coul("pierre_inlay")                                   # traces des parcelles : visibles de nuit
TRACE_COIN = coul("or")                                         # équerres d'or aux coins des parcelles
PROVISOIRE = coul("provisoire")
CORDON = coul("cordon")

EP = plan.EPAISSEUR_DALLE          # toutes les dalles descendent à y = -2
CASE_PELOUSE = 32                  # damier de la pelouse : cases de 32 alignées sur les multiples de 32
PAS_DALLE = 8                      # dalles du trottoir intérieur et de l'allée : 8 de long, joints sur les multiples de 8
LARGEUR_PLANCHE = 6                # trottoir extérieur : 3 bandes de planches de 6


# =====================================================================================================================
# Suivi des appels d'assets (mesure, budgets, provisoires)
# =====================================================================================================================

class Suivi:
    """Modules chargés, appels mesurés, blocs provisoires, résultats des assets (âme des tours…)."""

    def __init__(self):
        self.modules: dict = {}
        self.erreurs_import: dict = {}
        self.appels: list[dict] = []
        self.provisoires: list[dict] = []
        self.resultats: dict = {}
        for nom in MODULES_ASSETS:
            try:
                self.modules[nom] = importlib.import_module(f"assets.{nom}")
            except Exception as e:  # module absent, en cours d'écriture, ou en erreur
                self.modules[nom] = None
                self.erreurs_import[nom] = f"{type(e).__name__}: {e}"[:200]

    def fonction(self, cle: str):
        mod, nom = cle.split(".")
        m = self.modules.get(mod)
        if m is None:
            raison = self.erreurs_import.get(mod, "module absent")
            return None, f"assets/{mod}.py : {raison}"
        f = getattr(m, nom, None)
        if f is None:
            return None, f"fonction {cle} absente"
        return f, None


def _module_budget(cle: str) -> str:
    m = cle.split(".")[0]
    return "tapis+centre" if m in ("tapis", "centre") else m


def _compter(parts) -> tuple[int, int, int]:
    return (len(parts), sum(1 for p in parts if p.material == "Neon"),
            sum(1 for p in parts if 0 < p.transparency < 0.99))


def _provisoire(b: Builder, spec) -> None:
    """Bloc provisoire (repère local de l'emplacement) : ("rond", rayon, hauteur, y0) ou ("rect", lx, lz, hauteur, y0)
    ou une fonction f(b)."""
    if callable(spec):
        spec(b)
        return
    if spec[0] == "rond":
        _, r, h, y0 = spec
        b.cyl((0, y0 + h / 2, 0), max(r, 0.5), max(h, 0.2), PROVISOIRE, name="Provisoire")
    elif spec[0] == "boule":
        _, r = spec
        b.ellipsoid((0, 0, 0), (2 * r, r, 2 * r), PROVISOIRE, collide=False, name="Provisoire")
    else:
        _, lx, lz, h, y0 = spec      # retrait de 0,03 : jamais une face dans le plan d'une ligne de grille
        b.box((-lx / 2 + 0.03, y0, -lz / 2 + 0.03), (lx / 2 - 0.03, y0 + max(h, 0.2), lz / 2 - 0.03), PROVISOIRE,
              name="Provisoire")


def poser(b: Builder, suivi: Suivi, ident: str, cle: str, variante: int, params: dict, pos, yaw: float,
          groupe: str, prov) -> dict:
    """Appelle l'asset `cle` (« module.fonction ») dans le repère (pos, yaw), groupe `groupe` ; mesure l'appel ; en cas
    d'absence ou d'erreur, pose un bloc provisoire (groupe Provisoire/<ident>)."""
    f, raison = suivi.fonction(cle)
    n0 = len(b.parts)
    res = None
    if f is not None:
        try:
            with b.at(pos, yaw=yaw, group=groupe):
                res = f(b, variant=variante, **params)
        except Exception as e:
            del b.parts[n0:]
            raison = f"{type(e).__name__}: {e}"[:200]
            f = None
    if f is None:
        with b.at(pos, yaw=yaw, group=f"Provisoire/{ident}"):
            _provisoire(b, prov)
        suivi.provisoires.append({"id": ident, "fonction": cle, "raison": raison})
    n, neon, transp = _compter(b.parts[n0:])
    suivi.appels.append({"id": ident, "fonction": cle, "variante": variante, "params": params, "pieces": n,
                         "neon": neon, "transp": transp, "provisoire": f is None,
                         "lumieres": sum(1 for p in b.parts[n0:] if a_lumiere(p))})
    suivi.resultats[ident] = res if isinstance(res, dict) else {}
    return suivi.resultats[ident]


# =====================================================================================================================
# 1. Le sol
# =====================================================================================================================

def _fond(x: float, z: float) -> float:
    """Dessous d'une dalle de sol : y = -2, abaissé de 0 à 0,09 selon la position (déterministe). Invisible, mais les
    dessous ne sont plus tous dans le même plan : la recherche des faces confondues (kit.faces_confondues, par plans)
    reste rapide malgré les centaines de dalles du damier, des trottoirs et des bordures."""
    return -EP - 0.01 * ((round(x) * 7 + round(z) * 13) % 10)


def _coupes(a: float, b: float, pas: int = 64, decalage: float = 0.0) -> list[float]:
    """[a, …, b] : les deux bornes et les multiples de `pas` (+ `decalage`) strictement entre elles."""
    out = [a]
    k = math.floor((a - decalage) / pas) + 1
    while k * pas + decalage < b - 1e-9:
        v = k * pas + decalage
        if v > a + 1e-9:
            out.append(v)
        k += 1
    out.append(b)
    return out


def dalles(b: Builder, x0, x1, z0, z1, y1, couleur, nom: str, decalage: float = 0.0) -> int:
    """Rectangle de sol [x0, x1] × [z0, z1], de y = -2 à y1, coupé aux multiples de 64 ; studs sur le dessus."""
    x0, x1 = sorted((x0, x1))
    z0, z1 = sorted((z0, z1))
    xs, zs = _coupes(x0, x1, plan.DALLE_SOL, decalage), _coupes(z0, z1, plan.DALLE_SOL, decalage)
    n = 0
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            b.box((xs[i], _fond(xs[i], zs[j]), zs[j]), (xs[i + 1], y1, zs[j + 1]), couleur, studs="top", name=nom)
            n += 1
    return n


def _bornes_bande(bx: float, bz_sud: float, bz_nord: float) -> tuple[float, float, float, float]:
    """Rectangle (x0, x1, z0, z1) d'une bande : |x| ≤ bx, de z = -bz_nord (nord) à z = bz_sud (sud)."""
    return (-bx, bx, -bz_nord, bz_sud)


def cadre(b: Builder, dedans, dehors, y1, couleur, nom: str) -> None:
    """Anneau de sol entre deux rectangles (x0, x1, z0, z1) emboîtés : bandes est et ouest sur toute la hauteur,
    bandes nord et sud entre elles ; dalles coupées aux multiples de 64, studs dessus."""
    ix0, ix1, iz0, iz1 = dedans
    ex0, ex1, ez0, ez1 = dehors
    dalles(b, ex0, ix0, ez0, ez1, y1, couleur, nom)        # ouest (angles compris)
    dalles(b, ix1, ex1, ez0, ez1, y1, couleur, nom)        # est (angles compris)
    dalles(b, ix0, ix1, ez0, iz0, y1, couleur, nom)        # nord
    dalles(b, ix0, ix1, iz1, ez1, y1, couleur, nom)        # sud


def bande_dallee(b: Builder, x0, x1, z0, z1, y1, couleurs, nom: str, pas: float, le_long: str) -> int:
    """Bande de sol [x0, x1] × [z0, z1] (de y = -2 à y1) découpée en dalles de `pas` le long de `le_long` (« x » ou
    « z » ; joints sur les multiples de `pas`), couleurs alternées par rang de dalle ; studs dessus. Les dalles
    voisines ne partagent qu'une arête de leur dessus : aucune face confondue."""
    x0, x1 = sorted((x0, x1))
    z0, z1 = sorted((z0, z1))
    n = 0
    if le_long == "z":
        cs = _coupes(z0, z1, pas)
        for a, c in zip(cs, cs[1:]):
            k = math.floor((a + c) / 2 / pas)
            b.box((x0, _fond(x0, a), a), (x1, y1, c), couleurs[k % len(couleurs)], studs="top", name=nom)
            n += 1
    else:
        cs = _coupes(x0, x1, pas)
        for a, c in zip(cs, cs[1:]):
            k = math.floor((a + c) / 2 / pas)
            b.box((a, _fond(a, z0), z0), (c, y1, z1), couleurs[k % len(couleurs)], studs="top", name=nom)
            n += 1
    return n


def pelouse(b: Builder) -> None:
    """Pelouse en damier (STYLE § 4.F, `rue-nuit2-a.png`) : cases de 32 × 32 alignées sur les multiples de 32 (l'axe
    x = 0 est un joint), `pelouse` / `pelouse_claire` (ΔV 0,13, lisible de nuit), dessus à 0, studs ; cases du bord
    coupées à la pelouse (|x| ≤ 205, z de -336 à 301). Plus de lignes de grille. Chaque case est une dalle de
    y -2 à 0 : deux cases voisines ne partagent qu'une arête de leur dessus."""
    PX, PZS, PZN = plan.PELOUSE_X, plan.PELOUSE_Z_SUD, plan.PELOUSE_Z_NORD
    xs = _coupes(-PX, PX, CASE_PELOUSE)
    zs = _coupes(-PZN, PZS, CASE_PELOUSE)
    with b.group("Sol"):
        with b.group("Pelouse"):
            for xa, xb in zip(xs, xs[1:]):
                kx = math.floor((xa + xb) / 2 / CASE_PELOUSE)
                for za, zb in zip(zs, zs[1:]):
                    kz = math.floor((za + zb) / 2 / CASE_PELOUSE)
                    b.box((xa, _fond(xa, za), za), (xb, plan.NIVEAU_PELOUSE, zb), PELOUSE[(kx + kz) % 2], studs="top",
                          name="Case")


def _phase_rayures(a0: float, a1: float) -> float:
    """Phase a (rayures rouges sur [8k + a, 8k + a + 4], a ∈ {2, 6}) qui équilibre les deux bouts blancs du segment
    [a0, a1] (jamais un segment rouge coupé aux angles, qui restent blancs). a = 2 ou 6 : les faces des blocs rouges
    (8k ± 2) ne tombent jamais sur un joint de dalle de la route (multiples de 64) qu'elles débordent de 0,1."""
    R = plan.BORDURE_RAYURE
    best = None
    for a in (2.0, 6.0):
        k0 = math.ceil((a0 - a) / (2 * R))
        k1 = math.floor((a1 - a - R) / (2 * R))
        if k1 < k0:
            continue
        reste0 = (2 * R * k0 + a) - a0
        reste1 = a1 - (2 * R * k1 + a + R)
        score = abs(reste0 - reste1)
        if best is None or score < best[1]:
            best = (a, score)
    return best[0] if best else 0.0


def bordure(b: Builder, dedans, route_dehors: bool) -> None:
    """Bordure d'1 stud en anneau rectangulaire autour du rectangle `dedans` (x0, x1, z0, z1), 4 + 4 (STYLE § 2.2) :
    base `pierre_sombre` continue (y -2 → 0,6) ; blocs `bordure_rouge` de 4 tous les 8, en saillie de 0,1 sur le
    dessus (0,7) et sur la face côté route, côté trottoir en retrait de 0,05 ; carrés de pierre aux angles."""
    B = plan.BORDURE_LARGEUR
    x0, x1, z0, z1 = dedans
    yb = plan.BORDURE_DESSUS
    yr0, yr1 = -0.5, yb + 0.1
    R = plan.BORDURE_RAYURE
    with b.group("Base"):
        b.box((x0 - B, _fond(x0 - B, 1), z0 - B), (x0, yb, z1 + B), PIERRE_SOMBRE, studs="top", name="Bordure")      # ouest
        b.box((x1, _fond(x1, 2), z0 - B), (x1 + B, yb, z1 + B), PIERRE_SOMBRE, studs="top", name="Bordure")      # est
        b.box((x0, _fond(3, z0 - B), z0 - B), (x1, yb, z0), PIERRE_SOMBRE, studs="top", name="Bordure")              # nord
        b.box((x0, _fond(4, z1), z1), (x1, yb, z1 + B), PIERRE_SOMBRE, studs="top", name="Bordure")              # sud
    # bloc rouge : saillie de 0,1 côté route, retrait de 0,05 côté trottoir ; e_in / e_out = décalage de sa face
    # intérieure / extérieure (vers le dehors de l'anneau) par rapport à la base
    e_in, e_out = (0.05, 0.1) if route_dehors else (-0.1, -0.05)
    with b.group("Rayures"):
        a = _phase_rayures(z0, z1)
        for (xa, xb) in ((x0 - B - e_out, x0 - e_in), (x1 + e_in, x1 + B + e_out)):   # ouest, est
            k = math.ceil((z0 - a) / (2 * R))
            while 2 * R * k + a + R <= z1 + 1e-9:
                zz = 2 * R * k + a
                b.box((xa, yr0 - 0.01 * (k % 10), zz), (xb, yr1 + 0.01 * (k % 3), zz + R), ROUGE, studs="top",
                      name="Rayure")
                k += 1
        a = _phase_rayures(x0, x1)
        for (za, zb) in ((z0 - B - e_out, z0 - e_in), (z1 + e_in, z1 + B + e_out)):   # nord, sud
            k = math.ceil((x0 - a) / (2 * R))
            while 2 * R * k + a + R <= x1 + 1e-9:
                xx = 2 * R * k + a
                b.box((xx, yr0 - 0.01 * (k % 10), za), (xx + R, yr1 + 0.01 * (k % 3), zb), ROUGE, studs="top",
                      name="Rayure")
                k += 1


def trottoirs(b: Builder) -> None:
    B = plan.BORDURE_LARGEUR
    yt = plan.NIVEAU_TROTTOIR
    pel = _bornes_bande(plan.PELOUSE_X, plan.PELOUSE_Z_SUD, plan.PELOUSE_Z_NORD)
    tin = _bornes_bande(plan.TROTTOIR_INT_X, plan.TROTTOIR_INT_Z_SUD, plan.TROTTOIR_INT_Z_NORD)
    rte = _bornes_bande(plan.ROUTE_X, plan.ROUTE_Z_SUD, plan.ROUTE_Z_NORD)
    j = plan.JOINT_COURONNE      # le trottoir extérieur passe d'1 stud sous le pied des façades
    tex = _bornes_bande(plan.TROTTOIR_EXT_X + j, plan.TROTTOIR_EXT_Z_SUD + j, plan.TROTTOIR_EXT_Z_NORD + j)
    tin_sans_bordure = (tin[0] + B, tin[1] - B, tin[2] + B, tin[3] - B)      # le dernier stud est la bordure
    rte_bordure = (rte[0] - B, rte[1] + B, rte[2] - B, rte[3] + B)
    with b.group("Trottoirs"):
        with b.group("Interieur"):
            # dalles de pierre deux tons (11 en travers, 8 de long, joints sur les multiples de 8) ; les bandes est et
            # ouest couvrent les angles, les bandes nord et sud vont entre elles
            ix0, ix1, iz0, iz1 = tin_sans_bordure
            px0, px1, pz0, pz1 = pel
            bande_dallee(b, px1, ix1, iz0, iz1, yt, DALLES, "Dalle", PAS_DALLE, "z")      # est
            bande_dallee(b, ix0, px0, iz0, iz1, yt, DALLES, "Dalle", PAS_DALLE, "z")      # ouest
            bande_dallee(b, px0, px1, pz1, iz1, yt, DALLES, "Dalle", PAS_DALLE, "x")      # sud
            bande_dallee(b, px0, px1, iz0, pz0, yt, DALLES, "Dalle", PAS_DALLE, "x")      # nord
            with b.group("Bordure"):
                bordure(b, tin_sans_bordure, route_dehors=True)
        with b.group("Exterieur"):
            # trois bandes de planches de 6 (deux tons), parallèles à la rue, en anneaux emboîtés
            w = LARGEUR_PLANCHE
            for k, col in enumerate(PLANCHES):
                dedans = (rte_bordure[0] - k * w, rte_bordure[1] + k * w, rte_bordure[2] - k * w,
                          rte_bordure[3] + k * w)
                dehors = (rte_bordure[0] - (k + 1) * w, rte_bordure[1] + (k + 1) * w, rte_bordure[2] - (k + 1) * w,
                          rte_bordure[3] + (k + 1) * w) if k < len(PLANCHES) - 1 else tex
                cadre(b, dedans, dehors, yt, col, "Planches")
            with b.group("Bordure"):
                bordure(b, rte, route_dehors=False)


def routes(b: Builder) -> None:
    """Route pavée à 2 voies de 18 (anneau entre les trottoirs, `pave`), incrustations de pierre pâle
    (`pierre_inlay`) : tirets de l'axe 1 × 6 tous les 16, arrêtés à 4 des carrés d'angle ; passages en bandes de
    pierre 2 × 10. Ni flèches ni lignes de rive (une rue d'époque, STYLE § 4.F)."""
    TX, RX = plan.TROTTOIR_INT_X, plan.ROUTE_X
    TZS, TZN = plan.TROTTOIR_INT_Z_SUD, plan.TROTTOIR_INT_Z_NORD
    RZS, RZN = plan.ROUTE_Z_SUD, plan.ROUTE_Z_NORD
    hm = plan.NIVEAU_MARQUAGE
    passages = defaultdict(list)          # côté → centres s
    for p in plan.PASSAGES_PIETONS:
        passages[p["cote"]].append(p["s"])
    demi_p = plan.PASSAGE_LARGEUR / 2
    tin = _bornes_bande(TX, TZS, TZN)
    rte = _bornes_bande(RX, RZS, RZN)
    with b.group("Routes"):
        with b.group("Voies"):
            cadre(b, tin, rte, plan.NIVEAU_ROUTE, PAVE, "Voie")
        with b.group("Marquages"):
            T, P_ = plan.TIRET_LONGUEUR, plan.TIRET_PAS
            arret = plan.TIRET_ARRET_COIN
            # --- tirets de l'axe : 1 × 6 tous les 16, centrés sur 16k, arrêtés à 4 des carrés d'angle ----------
            ax = int(plan.ROUTE_AXE_X)
            for s, cote in ((1, "est"), (-1, "ouest")):
                x0 = ax if s > 0 else -ax - 1
                for k in range(math.ceil((-TZN + arret + T / 2) / P_), math.floor((TZS - arret - T / 2) / P_) + 1):
                    c = k * P_
                    if any(abs(c - sp) < demi_p + T / 2 + 1 for sp in passages[cote]):
                        continue
                    b.box((x0, 0, c - T / 2), (x0 + 1, hm, c + T / 2), INCRUSTE, studs="top", name="Tiret")
            for z0 in (int(plan.ROUTE_AXE_Z_SUD), -int(plan.ROUTE_AXE_Z_NORD) - 1):
                for k in range(math.ceil((-TX + arret + T / 2) / P_), math.floor((TX - arret - T / 2) / P_) + 1):
                    c = k * P_
                    b.box((c - T / 2, 0, z0), (c + T / 2, hm, z0 + 1), INCRUSTE, studs="top", name="Tiret")
            # --- passages : 9 bandes de pierre 2 × 10 au pas de 4 sur toute la largeur de la route -------------
            for p in plan.PASSAGES_PIETONS:
                s = 1 if p["cote"] == "est" else -1
                with b.group(p["id"]):
                    k = 0
                    while TX + 1 + 4 * k + plan.PASSAGE_BANDE <= RX - 1 + 1e-9:
                        x0 = TX + 1 + 4 * k
                        b.box((s * x0, 0, p["s"] - demi_p), (s * (x0 + plan.PASSAGE_BANDE), hm, p["s"] + demi_p),
                              INCRUSTE, studs="top", name="Passage")
                        k += 1


def sol_couronne(b: Builder) -> None:
    """Sol de la couronne (pierre sombre, dessus à 0,4) de la ligne des façades (+1 : le trottoir passe sous leur
    pied) au bord extérieur, avec le renfoncement nord : l'esplanade entre ses deux flancs (plan.ESPLANADE : allée de
    dalles deux tons sur l'axe, cour de gravier devant le sanctuaire, pavés autour), et la couronne du fond derrière
    elle. Toutes les dalles au même niveau (0,4), découpées sans recouvrement."""
    j = plan.JOINT_COURONNE
    AX, AZS, AZN = plan.ALIGNEMENT_X + j, plan.ALIGNEMENT_Z_SUD + j, plan.ALIGNEMENT_Z_NORD + j
    CX, CZS, CZN = plan.COURONNE_X, plan.COURONNE_Z_SUD, plan.COURONNE_Z_NORD
    EX, EZ = plan.ESPLANADE_X + j, plan.ESPLANADE_Z + j        # l'esplanade passe sous le pied des flancs et du fond
    FX, FZ = plan.FOND_X, plan.FOND_Z
    y = plan.NIVEAU_COURONNE
    with b.group("Sol"):
        with b.group("Couronne"):
            for s in (1, -1):
                dalles(b, s * AX, s * CX, -CZN, CZS, y, SOL_COURONNE, "SolCouronne")    # est / ouest + angles
                dalles(b, s * EX, s * AX, -CZN, -AZN, y, SOL_COURONNE, "SolCouronne")   # nord, de part et d'autre
                dalles(b, s * EX, s * FX, -EZ, -CZN, y, SOL_COURONNE, "SolCouronne")    # pied des flancs
            dalles(b, -AX, AX, AZS, CZS, y, SOL_COURONNE, "SolCouronne")                 # sud
            dalles(b, -FX, FX, -FZ, -EZ, y, SOL_COURONNE, "SolCouronne")                 # couronne du fond
        with b.group("Esplanade"):
            al, co = plan.ESPLANADE["allee"], plan.ESPLANADE["cour"]
            ax0, ax1 = al["x0"], al["x1"]                       # allée : |x| < 6, sur toute la profondeur
            cx0, cx1, cz1 = co["x0"], co["x1"], co["z1"]        # cour : |x| < 40, du fond jusqu'à z -432
            bande_dallee(b, ax0, ax1, -EZ, -AZN, y, DALLES, "Allee", PAS_DALLE, "z")
            for (xa, xb) in ((cx0, ax0), (ax1, cx1)):
                dalles(b, xa, xb, -EZ, cz1, y, GRAVIER, "Gravier")
                dalles(b, xa, xb, cz1, -AZN, y, PAVE, "Esplanade")
            for (xa, xb) in ((-EX, cx0), (cx1, EX)):
                dalles(b, xa, xb, -EZ, -AZN, y, PAVE, "Esplanade")


def _mur(b: Builder, x0, x1, z0, z1, y0, yb, y1, bandeau_x, bandeau_z, corps=None) -> None:
    """Un pan de mur à chaperon (boîte x0 → x1, z0 → z1, de y0 jusque dans le chaperon) : chaperon d'ardoise à studs
    (yb → y1) qui déborde de bandeau_x / bandeau_z de chaque côté (saillies de 0,1, ou bouts arrêtés au chaperon
    voisin), liseré clair `rive` de 0,5 dessous (moitié du débord : R4, le haut se découpe sur le ciel)."""
    b.box((x0, y0, z0), (x1, yb + 0.5, z1), corps or MUR, name="Mur")
    b.box((x0 - bandeau_x[0], yb, z0 - bandeau_z[0]), (x1 + bandeau_x[1], y1, z1 + bandeau_z[1]), CHAPERON,
          studs="top", name="Chaperon")
    h = (bandeau_x[0] / 2, bandeau_x[1] / 2, bandeau_z[0] / 2, bandeau_z[1] / 2)
    b.box((x0 - h[0], yb - 0.5, z0 - h[2]), (x1 + h[1], yb, z1 + h[3]), RIVE, name="Rive")


def mur_de_fond(b: Builder) -> None:
    """Mur de pierre sombre continu de 2 au bord extérieur de la couronne (avec le décrochement de la couronne du
    fond), jusqu'à y 36 ; chaperon d'ardoise d'1,5 en haut (saillie 0,1) sur un liseré clair. Le mur part de y -0,6
    (enfoncé dans le sol de la couronne : son dessous n'est jamais dans le plan y 0,4 où se posent les tours) et sa
    face extérieure dépasse le bord du sol de 0,05. Les pans le long de Z couvrent les angles ; les pans le long de X
    s'arrêtent contre eux."""
    CX, CZS, CZN = plan.COURONNE_X, plan.COURONNE_Z_SUD, plan.COURONNE_Z_NORD
    FX, FZ = plan.FOND_X, plan.FOND_Z
    e = plan.MUR_FOND_EPAISSEUR
    y0, y1 = plan.NIVEAU_COURONNE - 1.0, plan.MUR_FOND_HAUTEUR
    yb = y1 - 1.5
    o = 0.05                     # débord extérieur sur le bord du sol
    t = 0.1                      # saillie du bandeau
    with b.group("Tours"):
        with b.group("MurDeFond"):
            for s in (1, -1):
                # pans le long de Z : bords est et ouest (z de -482 à 447), flancs de la couronne du fond
                xa, xb = sorted((s * (CX - e), s * (CX + o)))
                _mur(b, xa, xb, -CZN - o, CZS + o, y0, yb, y1, (t, t), (t, t))
                xa, xb = sorted((s * (FX - e), s * (FX + o)))
                _mur(b, xa, xb, -FZ - o, -CZN + e, y0, yb, y1, (t, t), (t, t))
                # pans nord le long de X, entre le bord est (ou ouest) et le flanc du fond ; leur bandeau s'arrête
                # contre ceux des pans le long de Z
                xa, xb = sorted((s * (CX - e), s * (FX + o)))
                _mur(b, xa, xb, -CZN - o, -CZN + e, y0, yb, y1, (-t, -t), (t, t))
            # pan sud et pan du fond, entre les pans le long de Z
            _mur(b, -(CX - e), CX - e, CZS - e, CZS + o, y0, yb, y1, (-t, -t), (t, t))
            _mur(b, -(FX - e), FX - e, -FZ - o, -FZ + e, y0, yb, y1, (-t, -t), (t, t))


def traces_parcelles(b: Builder) -> None:
    """Groupe facultatif (supprimable) : équerres d'or aux coins des plateformes des parcelles, liseré de pierre
    claire (`pierre_inlay`) entre elles et contour des bandes d'entrée : lisibles de nuit sur le damier. Au ras du
    sol (0 → 0,2 ; liseré 0 → 0,16), sans collision : des pierres incrustées."""
    h = 0.2
    j = 0.05            # retrait vers l'intérieur : aucune face dans le plan d'un joint de case
    kw = dict(studs="top", collide=False, shadow=False)
    with b.group("TracesParcelles"):
        for p in plan.PARCELLES:
            with b.group(f"Parcelle_{p['id']}"):
                for (cx, sx) in ((p["x0"] + j, 1), (p["x1"] - j, -1)):
                    for (cz, sz) in ((p["z0"] + j, 1), (p["z1"] - j, -1)):
                        b.box((cx, 0, cz), (cx + sx * 8, h, cz + sz * 1), TRACE_COIN, name="Equerre", **kw)
                        b.box((cx, 0, cz + sz * 1), (cx + sx * 1, h, cz + sz * 8), TRACE_COIN, name="Equerre", **kw)
                # liseré entre les équerres (0,1 d'écart à leurs bouts, dessus plus bas : aucune face commune)
                x0, x1, z0, z1 = p["x0"] + j, p["x1"] - j, p["z0"] + j, p["z1"] - j
                hl = 0.16
                for zz, sz in ((z0, 1), (z1, -1)):
                    b.box((x0 + 8.1, 0, zz), (x1 - 8.1, hl, zz + sz * 0.8), TRACE, name="Lisere", **kw)
                for xx, sx in ((x0, 1), (x1, -1)):
                    b.box((xx, 0, z0 + 8.1), (xx + sx * 0.8, hl, z1 - 8.1), TRACE, name="Lisere", **kw)
                e = p["escalier"]
                s = 1 if p["cote"] == "E" else -1
                xa = s * (plan.ESCALIER_X_EXT + j)           # bord côté tapis (|x| = 65)
                xb = s * (plan.PARCELLE_X_INT - j)           # bord de la plateforme (|x| = 81)
                z0, z1 = e["z0"] + j, e["z1"] - j
                b.box((xa, 0, z0), (xa + s * 1, h, z1), TRACE, name="BordEntree", **kw)
                b.box((xa + s * 1, 0, z0), (xb, h, z0 + 1), TRACE, name="BordEntree", **kw)
                b.box((xa + s * 1, 0, z1 - 1), (xb, h, z1), TRACE, name="BordEntree", **kw)


def reperes(b: Builder) -> None:
    for r in plan.REPERES:
        b.repere(r["nom"], r["centre"], taille=r["taille"], yaw=r["yaw"])


# =====================================================================================================================
# 2. Tapis, portails, pièces du centre
# =====================================================================================================================

def _tapis_provisoire(b: Builder) -> None:
    """Tapis provisoire (si assets/tapis.py manque) : chaque bande en bloc tourné, dessus alternés de 0,02."""
    larg = {"bordure_int": plan.TAPIS_BORDURE, "bande": plan.TAPIS_BANDE, "bordure_ext": plan.TAPIS_BORDURE}
    for i, t in enumerate(plan.tapis_bandes()):
        d = t["direction"]
        yaw = math.degrees(math.atan2(d[0], d[1]))          # Z local le long du tronçon
        for nom, col, h in (("bordure_int", coul("laque_rouge"), plan.TAPIS_DESSUS_BORDURE),
                            ("bande", coul("laque_noire"), plan.TAPIS_DESSUS),
                            ("bordure_ext", coul("laque_rouge"), plan.TAPIS_DESSUS_BORDURE)):
            q = t[nom]
            cx, cz = sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4
            L = (math.dist(q[0], q[1]) + math.dist(q[3], q[2])) / 2
            y0, y1 = -0.03 * (i % 2), h + 0.02 * (i % 2)
            b.boxc((cx, (y0 + y1) / 2, cz), (larg[nom], y1 - y0, L), col, yaw=yaw, studs="top", name="Provisoire")


def tapis_et_centre(b: Builder, suivi: Suivi) -> None:
    poser(b, suivi, "Tapis", "tapis.tapis", 0, {}, (0, 0, 0), 0, "Tapis", _tapis_provisoire)
    for nom, e in plan.CENTRE.items():
        lx, lz = e["emprise"]
        poser(b, suivi, nom, e["fonction"], e["variante"], dict(e.get("params", {})), (e["x"], 0, e["z"]),
              e["yaw"], f"Centre/{nom}", ("rect", lx, lz, e["hauteur"], 0))


# =====================================================================================================================
# 3. La couronne
# =====================================================================================================================

def couronne(b: Builder, suivi: Suivi) -> None:
    """Chaque emplacement de plan.CEINTURE ; une pièce à « socle » pose d'abord son piton (falaises.piton, groupe
    Tours/<id>/Socle) puis l'édifice sur le plateau, à y = NIVEAU_COURONNE + hauteur du socle (celle du plan : le
    piton garantit un plateau plat à exactement cette hauteur)."""
    for e in plan.CEINTURE:
        cle = f"{e['module']}.{e['fonction']}"
        y0 = plan.NIVEAU_COURONNE
        so = e.get("socle")
        if so:
            poser(b, suivi, e["id"] + "_Socle", f"{so['module']}.{so['fonction']}", so["variante"], dict(so["params"]),
                  (e["x"], y0, e["z"]), e["yaw"], f"Tours/{e['id']}/Socle",
                  ("rond", so["params"]["diametre"] / 2, so["hauteur"], 0))
            y0 += so["hauteur"]
        h = (e.get("hauteur") or 20) - (so["hauteur"] if so else 0.0)
        if e["forme"] == "rond":
            r = (e["params"].get("diametre") or e.get("diametre_sol") or min(e["largeur"], e["profondeur"])) / 2
            prov = ("rond", r, h, 0)
        else:
            prov = ("rect", e["largeur"], e["profondeur"], h, 0)
        poser(b, suivi, e["id"], cle, e["variante"], dict(e["params"]), (e["x"], y0, e["z"]), e["yaw"],
              f"Tours/{e['id']}", prov)


def limites(b: Builder) -> None:
    """Barrière de collision invisible et continue sur la ligne des façades (plan.LIMITE_FACADES), qui suit le
    renfoncement de l'esplanade : 8 blocs (est, ouest, sud, nord ×2, flancs ×2, fond), de y 0,4 à 40, transparence 1,
    collision, sans ombre ni studs, groupe Tours/Limites. On ne passe plus dans les coulisses de la couronne."""
    L = plan.LIMITE_FACADES
    r, e = L["retrait"], L["epaisseur"]
    y0, y1 = L["bas"], L["haut"]
    AX, AZS, AZN = plan.ALIGNEMENT_X, plan.ALIGNEMENT_Z_SUD, plan.ALIGNEMENT_Z_NORD
    EX, EZ = plan.ESPLANADE_X, plan.ESPLANADE_Z
    kw = dict(transparency=1.0, collide=True, shadow=False, name="Limite")
    blocs = []
    for s in (1, -1):
        blocs.append((s * (AX + r), s * (AX + r + e), -(AZN + r + e), AZS + r + e))            # est / ouest
        blocs.append((s * (EX + r), s * (AX + r + e), -(AZN + r + e), -(AZN + r)))             # nord, de part et d'autre
        blocs.append((s * (EX + r), s * (EX + r + e), -(EZ + r + e), -(AZN + r)))              # flancs de l'esplanade
    blocs.append((-(AX + r), AX + r, AZS + r, AZS + r + e))                                     # sud
    blocs.append((-(EX + r + e), EX + r + e, -(EZ + r + e), -(EZ + r)))                        # fond de l'esplanade
    with b.group("Tours"):
        with b.group("Limites"):
            for (xa, xb, za, zb) in blocs:
                x0, x1 = sorted((xa, xb))
                z0, z1 = sorted((za, zb))
                b.box((x0, y0, z0), (x1, y1, z1), coul("enduit"), **kw)


def _intervalles_vides() -> list[tuple[str, float, float]]:
    """Intervalles du rang 1 réservés aux repères de milieu de côté (fonction None, largeur ≤ 60) : (côté, s0, s1)."""
    out = []
    for cote, seq in plan.RANG1.items():
        s = plan.COTES[cote]["s0"]
        for item in seq:
            if item[1] is None and item[0] <= 60 and cote != "sud":     # sud : la grande porte (rect) le remplit
                out.append((cote, s, s + item[0]))
            s += item[0]
    return out


def fonds_de_baie(b: Builder) -> None:
    """Murs pleins derrière les éléments ronds du rang 1 (tours en baie, kiosques ronds), de toute la largeur de leur
    intervalle, à la profondeur de leur axe ; et derrière les repères de milieu de côté, à la profondeur des ailes
    (14) : les interstices de part et d'autre d'un cylindre montrent une façade, pas les coulisses. Dessus à studs."""
    F = plan.FONDS_DE_BAIE
    hy, ep, rb = F["hauteur"], F["epaisseur"], F["retrait_bouts"]
    y0 = plan.NIVEAU_COURONNE - 0.3
    murs = [(e["cote"], e["s0"], e["s1"], e["d"]) for e in plan.CEINTURE if e["rang"] == 1 and e["forme"] == "rond"]
    murs += [(cote, s0, s1, 14.0) for (cote, s0, s1) in _intervalles_vides()]
    with b.group("Tours"):
        with b.group("FondsDeBaie"):
            for (cote, s0, s1, d) in murs:
                pts = [plan.cote_vers_monde(cote, s, dd)[:2] for s in (s0 + rb, s1 - rb) for dd in (d - ep / 2, d + ep / 2)]
                xs, zs = [p[0] for p in pts], [p[1] for p in pts]
                b.box((min(xs), y0, min(zs)), (max(xs), plan.NIVEAU_COURONNE + hy, max(zs)), FOND_BAIE, studs="top",
                      name="FondDeBaie")
        # carrés d'angle : deux murs dobei (enduit, chaperon d'ardoise sur un liseré clair) le long de leurs bords
        # côté rue (x = ±271, z = ±367 / -402), du coin de la rue au mur de fond : la cour d'angle, où se dresse la
        # grande pièce du coin, a des côtés pleins
    with b.group("Tours"), b.group("MursDAngle"):
            AX, CX = plan.ALIGNEMENT_X, plan.COURONNE_X
            e_m = plan.MUR_FOND_EPAISSEUR
            y1 = plan.NIVEAU_COURONNE + hy
            yb = y1 - 1.5
            t = 0.1
            for sx in (1, -1):
                for sz, az, cz in ((1, plan.ALIGNEMENT_Z_SUD, plan.COURONNE_Z_SUD),
                                   (-1, plan.ALIGNEMENT_Z_NORD, plan.COURONNE_Z_NORD)):
                    # mur le long de Z (il couvre l'angle) ; chaperon en saillie de 0,1 partout
                    xa, xb = sorted((sx * (AX + 0.2), sx * (AX + 0.2 + ep)))
                    za, zb = sorted((sz * (az + 0.2), sz * (cz - e_m - 0.1)))
                    _mur(b, xa, xb, za, zb, y0, yb, y1, (t, t), (t, t), corps=FOND_BAIE)
                    # mur le long de X, arrêté contre le premier : son chaperon s'arrête contre le chaperon voisin
                    xa, xb = sorted((sx * (AX + 0.2 + ep), sx * (CX - e_m - 0.1)))
                    za, zb = sorted((sz * (az + 0.2), sz * (az + 0.2 + ep)))
                    bx = (-t, t) if sx > 0 else (t, -t)
                    _mur(b, xa, xb, za, zb, y0, yb, y1, bx, (t, t), corps=FOND_BAIE)


def _ame(suivi: Suivi, e: dict) -> float:
    """Rayon du corps plein d'une pièce de la couronne (« ame » du résultat de l'asset, sinon 0,35 × diamètre) : les
    guirlandes s'y accrochent, bouts cachés dans le corps."""
    r = suivi.resultats.get(e["id"]) or {}
    a = r.get("ame")
    if isinstance(a, (int, float)) and a > 0:
        return float(a)
    return 0.35 * (e.get("diametre_sol") or e["largeur"])


# =====================================================================================================================
# 4. Le ciel et le mobilier
# =====================================================================================================================

def _ile_provisoire(bb: Builder) -> None:
    """Enveloppe de l'île (STYLE § 4.A) en blocs, repère local de l'île (bouche à y 0, visage vers -Z local) : sert
    tant que assets/onigashima.py ne s'importe pas."""
    F = plan.ONIGASHIMA["F"]
    kw = dict(collide=False, name="Provisoire")
    bb.box((-0.5 * F, 0, -0.30 * F), (0.5 * F, 0.78 * F, 0.5 * F), PROVISOIRE, **kw)                 # visage
    bb.box((-0.56 * F, 0.78 * F, -0.2 * F), (0.56 * F, 1.02 * F, 0.5 * F), PROVISOIRE, **kw)          # crâne
    bb.box((-1.55 * F, -0.30 * F, -0.18 * F), (1.55 * F, 0.02 * F, 0.70 * F), PROVISOIRE, **kw)       # falaise
    for (w, y0, y1) in ((1.40, -0.47, -0.30), (1.02, -0.62, -0.47), (0.65, -0.75, -0.62), (0.15, -0.95, -0.75)):
        bb.box((-w * F, y0 * F, -0.1 * F), (w * F, y1 * F, 0.55 * F), PROVISOIRE, **kw)                # racine
    for sx in (-1, 1):
        pts = [(sx * 0.48 * F, 0.58 * F, 0.05 * F), (sx * 1.25 * F, 0.50 * F, -0.05 * F),
               (sx * 1.52 * F, 1.30 * F, -0.12 * F), (sx * 1.12 * F, 1.62 * F, -0.18 * F)]
        for a, c in zip(pts, pts[1:]):
            bb.cyl_entre(a, c, 0.07 * F, coul("corne"), **kw)                                          # cornes
        bb.ball((sx * 0.22 * F, 0.48 * F, -0.31 * F), 0.09 * F, coul("n_oeil"), material="Neon", **kw)  # yeux


def _guirlande_provisoire(p0, p1, fleche):
    def f(bb: Builder) -> None:
        a, c = np.array(p0, float), np.array(p1, float)
        L = float(np.linalg.norm(c - a))
        pts = [a + (c - a) * t + np.array([0.0, -4 * fleche * L * t * (1 - t), 0.0]) for t in np.linspace(0, 1, 7)]
        for u, v in zip(pts, pts[1:]):
            bb.cyl_entre(tuple(u), tuple(v), 0.25, CORDON, collide=False, name="Provisoire")
        for u in pts[1:-1]:
            bb.ball(tuple(u + np.array([0, -1.2, 0])), 0.9, coul("n_lanterne"), material="Neon", collide=False,
                    name="Provisoire")
    return f


def _dedans(p, pts: np.ndarray) -> np.ndarray:
    """Masque des points (monde) à l'intérieur de la pièce p (bloc et coin : leur boîte ; cylindre : axe X local,
    comme dans Roblox ; boule et ellipsoïde : l'ellipsoïde inscrit)."""
    R = np.asarray(p.rot, float).reshape(3, 3)
    loc = (pts - np.asarray(p.pos, float)) @ R / (np.asarray(p.size, float) / 2)
    if p.shape in ("ball", "ellipsoid"):
        return (loc ** 2).sum(axis=1) <= 1.0
    if p.shape == "cyl":
        return (np.abs(loc[:, 0]) <= 1.0) & (loc[:, 1] ** 2 + loc[:, 2] ** 2 <= 1.0)
    return np.all(np.abs(loc) <= 1.0, axis=1)


def _bout_guirlande(b: Builder, suivi: Suivi, ref, y: float, vers) -> tuple:
    """Bout d'une guirlande : point monde donné, ou point accroché dans le corps d'une pièce de la couronne, du côté
    de l'autre bout. On cherche, à y au-dessus du sol de la couronne (puis jusqu'à ±12 plus haut ou plus bas), le point
    le plus extérieur de la ligne axe → autre bout qui est encore dans une pièce pleine de l'emplacement (piton
    compris), à 0,4 en retrait de la surface : le cordon sort du bâtiment, jamais du vide. Faute de mieux : âme du
    résultat de l'asset (rayon « ame », sinon 0,35 × diamètre)."""
    if not isinstance(ref, str):
        return tuple(float(v) for v in ref)
    e = plan.CEINTURE_PAR_ID[ref]
    if isinstance(vers, str):
        o = plan.CEINTURE_PAR_ID[vers]
        vx, vz = o["x"], o["z"]
    else:
        vx, vz = vers[0], vers[2]
    d = np.array([vx - e["x"], vz - e["z"]], float)
    d /= max(float(np.linalg.norm(d)), 1e-6)
    rmax = 0.5 * (e.get("diametre_sol") or e["largeur"]) + 6.0
    pieces = [p for p in b.parts if (p.group == f"Tours/{ref}" or p.group.startswith(f"Tours/{ref}/"))
              and p.material != "Neon" and p.transparency < 0.5]
    rs = np.arange(0.0, rmax, 0.25)
    for dy in (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10, 12, -12):
        yy = plan.NIVEAU_COURONNE + y + dy
        pts = np.stack([e["x"] + d[0] * rs, np.full(len(rs), yy), e["z"] + d[1] * rs], axis=1)
        m = np.zeros(len(rs), bool)
        for p in pieces:
            lo = np.asarray(p.pos) - 0.5 * np.abs(np.asarray(p.rot, float).reshape(3, 3)) @ np.asarray(p.size)
            hi = 2 * np.asarray(p.pos) - lo
            if lo[1] > yy or hi[1] < yy:
                continue
            m |= _dedans(p, pts)
        if m.any():
            k = int(np.flatnonzero(m).max())
            r = max(0.0, float(rs[k]) - 0.4)
            if not m[min(int(r / 0.25), len(m) - 1)]:     # le retrait doit rester dans la matière
                r = float(rs[k])
            return (round(e["x"] + d[0] * r, 3), round(yy, 3), round(e["z"] + d[1] * r, 3))
    ame = _ame(suivi, e)
    return (round(e["x"] + d[0] * ame, 3), plan.NIVEAU_COURONNE + y, round(e["z"] + d[1] * ame, 3))


def ciel(b: Builder, suivi: Suivi) -> None:
    """Le ciel (plan.CIEL) : l'île, les nuages, les brumes, les lanternes volantes, les guirlandes, la couronne
    lointaine. Tout sans ombre portée (CastShadow = false). La lune est celle du moteur (aucune pièce)."""
    n0 = len(b.parts)
    o = plan.ONIGASHIMA
    # groupe « Ciel/Ile » : « Onigashima » ne sert qu'au nom du modèle et des fichiers (CONVENTIONS § 8)
    poser(b, suivi, "Ile", o["fonction"], o["variante"], dict(o["params"]), (o["x"], o["y"], o["z"]),
          o["yaw"], "Ciel/Ile", _ile_provisoire)
    for n in plan.NUAGES:
        poser(b, suivi, n["id"], "ciel.nuage_volute", n["variante"], {"largeur": n["largeur"]},
              (n["x"], n["y"], n["z"]), n["yaw"], f"Ciel/Nuages/{n['id']}", ("boule", n["largeur"] / 4))
    for br in plan.BRUMES:
        params = {k: br[k] for k in ("longueur", "hauteur", "courbe", "crochet")}
        poser(b, suivi, br["id"], "ciel.bande_brume", br["variante"], params, (br["x"], br["y"], br["z"]), br["yaw"],
              f"Ciel/Brumes/{br['id']}",
              lambda bb, L=br["longueur"], H=br["hauteur"]: bb.box((-L / 2, -H / 2, -0.5), (L / 2, H / 2, 0.5),
                                                                coul("brume"), material="Neon", collide=False,
                                                                name="Provisoire"))
    for g in plan.LANTERNES_VOLANTES:
        params = {k: g[k] for k in ("n", "rayon", "hauteur", "graine")}
        poser(b, suivi, g["id"], "ciel.lanternes_volantes", 0, params, (g["x"], g["y"], g["z"]), 0,
              f"Ciel/Lanternes/{g['id']}",
              lambda bb: bb.ball((0, 0, 0), 2.0, coul("n_coeur"), material="Neon", collide=False, name="Provisoire"))
    for gl in plan.GUIRLANDES:
        y_de = gl.get("y", 0.0)
        p0 = _bout_guirlande(b, suivi, gl["de"], y_de, gl["vers"])
        p1 = _bout_guirlande(b, suivi, gl["vers"], y_de, gl["de"])
        poser(b, suivi, gl["id"], "ciel.guirlande", 0, {"depart": p0, "arrivee": p1, "fleche": gl["fleche"]},
              (0, 0, 0), 0, f"Ciel/Guirlandes/{gl['id']}", _guirlande_provisoire(p0, p1, gl["fleche"]))
    poser(b, suivi, "CouronneLointaine", "ciel.couronne_lointaine", 0, {"massifs": plan.COURONNE_LOINTAINE},
          (0, 0, 0), 0, "Ciel/CouronneLointaine",
          lambda bb: [bb.box((m["x"] - m["largeur"] / 2, -0.05 * (k + 1), m["z"] - m["profondeur"] / 2),
                             (m["x"] + m["largeur"] / 2, m["h"], m["z"] + m["profondeur"] / 2),
                             coul("lointain_1" if m["teinte"] == 0 else "lointain_2"), name="Provisoire")
                      for k, m in enumerate(plan.COURONNE_LOINTAINE)])
    for p in b.parts[n0:]:
        p.shadow = False


_PROV_MOBILIER = {"toro": ("rond", 1.2, 5, 0), "lanterne_poteau": ("rond", 0.6, 9, 0),
                  "poteau_chochin": ("rond", 0.6, 8, 0), "banc_parasol": ("rect", 5, 2, 2, 0),
                  "tonneaux": ("rond", 2, 3, 0), "komainu": ("rect", 3, 4, 5, 0), "renard": ("rect", 3, 3, 5, 0),
                  "arbre_mort": ("rond", 0.8, 12, 0), "rocher": ("rect", 5, 4, 3, 0)}


def mobilier(b: Builder, suivi: Suivi) -> None:
    for m in plan.MOBILIER:
        nom = m["fonction"].split(".")[1]
        q = m["params"]
        prov = m.get("prov") or _PROV_MOBILIER.get(nom)
        if prov is None and nom in ("sakura", "pin", "prunier", "erable"):
            prov = ("rond", q.get("rayon", 5), q.get("hauteur", 14), 0)
        elif prov is None and nom == "bambou":
            prov = ("rect", q.get("largeur", 8), q.get("profondeur", 4), q.get("hauteur", 14), 0)
        elif prov is None and nom == "cloture":
            prov = ("rect", q.get("longueur", 16), 0.6, 2.5, 0)
        elif prov is None and nom == "cimetiere":
            prov = ("rect", q.get("largeur", 14), q.get("profondeur", 10), 3, 0)
        elif prov is None:
            prov = ("rond", 1, 3, 0)
        poser(b, suivi, m["id"], m["fonction"], m["variante"], dict(m["params"]), (m["x"], m["y"], m["z"]),
              m["yaw"], f"Mobilier/{m['id']}", prov)


# =====================================================================================================================
# Construction
# =====================================================================================================================

def build_carte(seed: int = 7) -> Builder:
    t0 = time.time()
    b = Builder(seed=seed)
    suivi = Suivi()
    pelouse(b)
    trottoirs(b)
    routes(b)
    sol_couronne(b)
    mur_de_fond(b)
    traces_parcelles(b)
    reperes(b)
    tapis_et_centre(b, suivi)
    couronne(b, suivi)
    limites(b)
    fonds_de_baie(b)
    ciel(b, suivi)
    mobilier(b, suivi)
    b.decouper(("Sol",), taille=plan.DALLE_SOL)
    b._suivi = suivi                       # lu par verifications()
    b._duree = round(time.time() - t0, 1)
    return b


def meta() -> dict:
    # « ambiance » : éclairage de la place de démo écrite par roblox_export.luau (« nuit » ou « jour »)
    return {"nom": NOM, "version": VERSION, "ambiance": plan.AMBIANCE}


# =====================================================================================================================
# Vérifications
# =====================================================================================================================

def _racine(g: str) -> str:
    return g.split("/")[0]


def _boites(parts):
    pos = np.array([p.pos for p in parts], float)
    size = np.array([p.size for p in parts], float)
    R = np.abs(np.array([p.rot for p in parts], float).reshape(-1, 3, 3))
    half = np.einsum("nij,nj->ni", R, size / 2)
    return pos - half, pos + half


def _inter_rect(lo, hi, x0, x1, z0, z1, marge=0.01):
    """Masque des boîtes dont l'emprise (x, z) coupe le rectangle (strictement, à `marge` près)."""
    return (lo[:, 0] < x1 - marge) & (hi[:, 0] > x0 + marge) & (lo[:, 2] < z1 - marge) & (hi[:, 2] > z0 + marge)


def _points_forme(p, pas: float = 1.0, nmax: int = 48) -> np.ndarray:
    """Points (monde) qui échantillonnent le volume réel d'une pièce (bloc et coin : la boîte ; boule et
    ellipsoïde : l'ellipsoïde inscrit ; cylindre : axe X local, comme dans Roblox). Sert à juger l'emprise vraie
    d'une forme ronde, que sa boîte englobante surestime (un pneu de Ø 100 n'occupe pas les coins de sa boîte)."""
    size = np.asarray(p.size, float)
    n = [int(min(nmax, max(2, math.ceil(s / pas) + 1))) for s in size]
    axes = [np.linspace(-1.0, 1.0, k) for k in n]
    u, v, w = np.meshgrid(*axes, indexing="ij")
    u, v, w = u.ravel(), v.ravel(), w.ravel()
    if p.shape in ("ball", "ellipsoid"):
        m = u * u + v * v + w * w <= 1.0 + 1e-9
    elif p.shape == "cyl":
        m = v * v + w * w <= 1.0 + 1e-9
    else:
        m = np.ones(u.shape, bool)
    loc = np.stack([u[m], v[m], w[m]], axis=1) * (size / 2)
    R = np.asarray(p.rot, float).reshape(3, 3)
    return loc @ R.T + np.asarray(p.pos, float)


def _cases_praticables(pts: np.ndarray) -> np.ndarray:
    """Cases (1 × 1, indices entiers) couvertes par la projection au sol des points, en deçà de la ligne des façades
    (zones praticables : pelouse, trottoirs, route, esplanade)."""
    m = _profondeur_praticable(pts) > 0
    if not m.any():
        return np.zeros((0, 2), np.int64)
    return np.unique(np.floor(pts[m][:, [0, 2]]).astype(np.int64), axis=0)


def _aire_sous(parts, lo, hi, i: int, porteuses: np.ndarray) -> int:
    """Aire praticable (studs²) sous la pièce i : cases de son emprise vraie où la hauteur libre entre le dessus du
    plus haut support placé dessous (pièce à collision qui monte du sol ; à défaut le sol, y 0) et le dessous de la
    pièce vaut de 5 à 40 (un personnage peut s'y tenir, la caméra Roblox y sauterait)."""
    cases = _cases_praticables(_points_forme(parts[i], pas=1.0, nmax=128))
    if not len(cases):
        return 0
    y_bas = float(lo[i, 1])
    # obstacles de la colonne : pièces à collision qui commencent sous la pièce (un volume qui la traverse, comme
    # un fût de collision qui traverse un chapeau, bouche toute la hauteur : dessus effectif = y_bas)
    cand = porteuses & (lo[:, 0] < hi[i, 0]) & (hi[:, 0] > lo[i, 0]) & (lo[:, 2] < hi[i, 2]) & \
        (hi[:, 2] > lo[i, 2]) & (lo[:, 1] < y_bas - 1e-6)
    cand[i] = False
    dessus = {}
    cles = {(int(a), int(c)) for a, c in cases}
    for j in np.flatnonzero(cand):
        haut_j = min(float(hi[j, 1]), y_bas)
        for a, c in _cases_praticables(_points_forme(parts[j], pas=1.0, nmax=64)):
            k = (int(a), int(c))
            if k in cles and haut_j > dessus.get(k, 0.0):
                dessus[k] = haut_j
    return sum(1 for k in cles if 5.0 <= y_bas - dessus.get(k, 0.0) < plan.HAUTEUR_LIBRE)


def _profondeur_praticable(pts: np.ndarray) -> np.ndarray:
    """Distance signée de chaque point (x, z) au bord des zones praticables (plan.ZONES_PRATICABLES : tout ce qui est
    en deçà de la ligne des façades, esplanade nord comprise) : > 0 dedans, ≤ 0 dans la couronne ou au-delà."""
    out = np.full(len(pts), -1e9)
    for (x0, x1, z0, z1) in plan.ZONES_PRATICABLES:
        d = np.minimum.reduce([pts[:, 0] - x0, x1 - pts[:, 0], pts[:, 2] - z0, z1 - pts[:, 2]])
        out = np.maximum(out, d)
    return out


def _devant_facade(pts: np.ndarray) -> np.ndarray:
    """Profondeur de chaque point devant la ligne des façades (> 0 : côté rue ; ≤ 0 : dans la couronne)."""
    return _profondeur_praticable(pts)


def _hors_emprise(e: dict, pts: np.ndarray) -> np.ndarray:
    """Distance de chaque point (x, z) hors de l'emprise au sol de l'emplacement e (0 dedans). Rang 1 : tout le
    rectangle largeur × profondeur de l'intervalle (le socle d'une fusée, R D/2 + 1, ou le socle carré d'un kiosque
    rond y ont droit) ; rang 2 et coins : le disque du diamètre au sol."""
    forme = plan.emprise_slot(e) if e.get("rang") != 1 else ("rect",)
    if forme[0] == "cercle":
        _, cx, cz, r = forme
        return np.clip(np.hypot(pts[:, 0] - cx, pts[:, 2] - cz) - r, 0, None)
    yaw = math.radians(e["yaw"])
    ux, uz = math.cos(yaw), -math.sin(yaw)
    vx, vz = math.sin(yaw), math.cos(yaw)
    dx, dz = pts[:, 0] - e["x"], pts[:, 2] - e["z"]
    a, c = dx * ux + dz * uz, dx * vx + dz * vz
    return np.hypot(np.clip(np.abs(a) - e["largeur"] / 2, 0, None), np.clip(np.abs(c) - e["profondeur"] / 2, 0, None))


def verifications(b: Builder) -> dict:
    """Contrôles de la carte : toutes les listes de « problemes » doivent rester vides."""
    parts = b.parts
    suivi: Suivi | None = getattr(b, "_suivi", None)
    ctl = controles(parts)
    lo, hi = _boites(parts)
    groupes = [p.group for p in parts]
    racines = np.array([_racine(g) for g in groupes])
    solide = np.array([p.collide and p.transparency < 0.99 for p in parts])
    visible = np.array([p.transparency < 0.99 for p in parts])
    problemes = dict(ctl["problemes"])
    pb: dict[str, list] = defaultdict(list)

    def nomme(i):
        return f"{groupes[i]}/{parts[i].name}"

    # --- parcelles et escaliers vides (seuls Sol, Reperes, TracesParcelles) entre y 0,3 et 80 -----------------------
    exempt = np.isin(racines, ["Sol", GROUPE_REPERES, "TracesParcelles"])
    haut = (hi[:, 1] > 0.3) & (lo[:, 1] < 80) & ~exempt
    for p in plan.PARCELLES:
        m = haut & _inter_rect(lo, hi, p["x0"], p["x1"], p["z0"], p["z1"])
        pb["parcelles_occupees"] += [(p["id"], nomme(i)) for i in np.flatnonzero(m)[:3]]
        e = p["escalier"]
        m = haut & _inter_rect(lo, hi, e["x0"], e["x1"], e["z0"], e["z1"])
        pb["escaliers_occupes"] += [(p["id"], nomme(i)) for i in np.flatnonzero(m)[:3]]
    # --- allées de marche libres : rien de solide entre y 0,3 et 12 --------------------------------------------------
    for c in plan.COULOIRS_MARCHE:
        m = solide & (hi[:, 1] > 0.3) & (lo[:, 1] < 12) & ~exempt & _inter_rect(lo, hi, c["x0"], c["x1"], c["z0"], c["z1"])
        pb["allees_encombrees"] += [(c["id"], nomme(i)) for i in np.flatnonzero(m)[:5]]
    # --- hauteur libre : rien de large dont le dessous est entre 5 et 40 au-dessus d'une zone praticable -------------
    aire = np.zeros(len(parts))
    for (x0, x1, z0, z1) in plan.ZONES_PRATICABLES:
        ix0, ix1 = np.maximum(lo[:, 0], x0), np.minimum(hi[:, 0], x1)
        iz0, iz1 = np.maximum(lo[:, 2], z0), np.minimum(hi[:, 2], z1)
        aire += np.clip(ix1 - ix0, 0, None) * np.clip(iz1 - iz0, 0, None)
    # liste blanche (SPECS § 9.4) : toit du stand, kiosques et torii du centre, grand torii, étang au pont, arbres,
    # bambous, bancs à ombrelle, lanternes et poteaux à lampions ; jamais les bâtiments
    blanche = np.array([g.startswith(("Centre/Vente", "Centre/Kiosque_", "Centre/Portail", "Mobilier/Grand_Torii",
                                      "Mobilier/Arbre", "Mobilier/Bambou", "Mobilier/Banc", "Mobilier/Lanterne",
                                      "Mobilier/Chochin", "Mobilier/Etang", "Provisoire/"))
                        for g in groupes])
    m = visible & (lo[:, 1] > 5) & (lo[:, 1] < plan.HAUTEUR_LIBRE) & (aire > 64) & ~blanche
    # supports possibles : pièces à collision (même invisibles) qui montent du sol (hors dalles de sol)
    porteuses = np.array([p.collide for p in parts]) & (hi[:, 1] > 1.0) & \
        ~np.isin(racines, ["Sol", "Trottoirs", "Routes", GROUPE_REPERES, "TracesParcelles"])
    for i in np.flatnonzero(m):
        # emprise vraie (une forme ronde n'occupe pas les coins de sa boîte) ; une case ne compte que si l'on peut se
        # tenir dessous : entre le dessus du support le plus haut sous la pièce (le sol sinon) et son dessous, 5 à 40
        a = _aire_sous(parts, lo, hi, i, porteuses)
        if a > 64 and len(pb["hauteur_libre"]) < 8:
            pb["hauteur_libre"].append((nomme(i), round(float(lo[i, 1]), 1), a))
    # --- couronne : rien devant la ligne des façades sous y 8 ; au plus 1,5 de saillie entre 8 et 40 -----------------
    tours = np.array([g.startswith("Tours/") and not g.startswith("Tours/MurDeFond") for g in groupes])
    yc = plan.NIVEAU_COURONNE
    dans_zone = np.zeros(len(parts), bool)
    for (x0, x1, z0, z1) in plan.ZONES_PRATICABLES:
        dans_zone |= _inter_rect(lo, hi, x0, x1, z0, z1, marge=0.05)
    m = tours & visible & (lo[:, 1] < yc + 40) & dans_zone
    for i in np.flatnonzero(m):
        pts = _points_forme(parts[i], pas=0.5)
        prof = _devant_facade(pts)
        y = pts[:, 1] - yc
        bas = (y < 8) & (prof > 0.05)
        milieu = (y >= 8) & (y < 40) & (prof > 1.5)
        if (bas | milieu).any() and len(pb["devant_facades"]) < 10:
            pb["devant_facades"].append((nomme(i), round(float(prof[bas | milieu].max()), 2),
                                         round(float(y[bas | milieu].min()), 1)))
    # --- emplacements de la couronne : sous y 40, chaque asset reste dans son emprise (information, à 0,5 près) ------
    debord: dict = {}
    for i in np.flatnonzero(tours & visible & (lo[:, 1] < yc + 40)):
        ident = groupes[i].split("/")[1]
        e = plan.CEINTURE_PAR_ID.get(ident)
        if e is None:
            continue
        coins = np.array([[x, z] for x in (lo[i, 0], hi[i, 0]) for z in (lo[i, 2], hi[i, 2])])
        if _hors_emprise(e, np.stack([coins[:, 0], np.zeros(4), coins[:, 1]], axis=1)).max() <= 0.5:
            continue
        pts = _points_forme(parts[i], pas=1.0, nmax=20)
        pts = pts[pts[:, 1] < yc + 40]
        if len(pts):
            d = float(_hors_emprise(e, pts).max())
            if d > 0.5 and d > debord.get(ident, (0, ""))[0]:
                debord[ident] = (round(d, 1), parts[i].name)
    # --- tailles : 0,1 stud au moins sur chaque axe (règle de la carte) ------------------------------------------------
    fines = [nomme(i) for i, p in enumerate(parts) if min(p.size) < 0.1 - 1e-6 and p.group != GROUPE_REPERES]
    if fines:
        pb["trop_fines"] += fines[:10]
    # --- fenêtre de l'île : aucun bâtiment au-dessus de la hauteur maximale dans |x| < 70, au fond de l'esplanade -----
    V = plan.VISEE_ILE
    F = V["fenetre"]
    # bâtiments de la couronne, blocs provisoires compris (ébauche)
    bat = tours | np.array([g.startswith("Provisoire/") and g.split("/")[1].replace("_Socle", "") in plan.CEINTURE_PAR_ID
                            for g in groupes])
    m = bat & visible & (hi[:, 1] > F["hauteur_max"] + plan.NIVEAU_COURONNE + 1e-6) & \
        _inter_rect(lo, hi, F["x0"], F["x1"], F["z0"], F["z1"])
    pb["fenetre_ile"] += [(nomme(i), round(float(hi[i, 1]), 1)) for i in np.flatnonzero(m)[:8]]
    # --- repères des parcelles et des entrées : boîte monde = géométrie du plan (0,01 près), avant vers le tapis -------
    rep = {p.name: i for i, p in enumerate(parts) if p.group == GROUPE_REPERES}
    for pc in plan.PARCELLES:
        es = pc["escalier"]
        signe = 1 if pc["cote"] == "E" else -1
        for nom, (x0, x1, z0, z1) in ((f"Parcelle_{pc['id']}", (pc["x0"], pc["x1"], pc["z0"], pc["z1"])),
                                     (f"Entree_{pc['id']}", (es["x0"], es["x1"], es["z0"], es["z1"]))):
            i = rep.get(nom)
            if i is None:
                continue
            ecarts = [abs(float(v) - w) for v, w in ((lo[i, 0], x0), (hi[i, 0], x1), (lo[i, 2], z0), (hi[i, 2], z1))]
            avant = -np.array(parts[i].rot, float).reshape(3, 3)[:, 2]        # LookVector (-Z local)
            if max(ecarts) > 0.01 or avant[0] * -signe < 0.999 or abs(float(lo[i, 1])) > 0.01:
                pb["reperes_parcelles"].append((nom, [round(float(v), 2) for v in (lo[i, 0], hi[i, 0], lo[i, 2],
                                                                                    hi[i, 2])],
                                                [round(float(v), 3) for v in avant]))
    # --- visée de l'île (STYLE § 5.5) depuis l'œil d'apparition : (1) les bâtiments de la fenêtre restent sous le
    # dessous de l'île ; (2) rien d'autre que l'île dans le cône du visage (|az| ≤ 6°, él. 15-25°) devant son plan ;
    # (3) le monument du centre sous monument_max --------------------------------------------------------------------
    ox, oy, oz = V["oeil"]
    ile = np.array([g in ("Ciel/Ile", "Provisoire/Ile") or g.startswith(("Ciel/Ile/", "Provisoire/Ile/"))
                    for g in groupes])
    dans_f = bat & visible & _inter_rect(lo, hi, F["x0"], F["x1"], F["z0"], F["z1"])
    elev_bat = [math.degrees(math.atan2(hi[i, 1] - oy, oz - hi[i, 2])) for i in np.flatnonzero(dans_f)
                if oz - hi[i, 2] > 1]
    # minorant de l'angle du dessous de l'île : coin bas et avant de la boîte de chaque pièce dans |azimut| ≤ 20°
    elev_ile = [math.degrees(math.atan2(lo[i, 1] - oy, oz - hi[i, 2])) for i in np.flatnonzero(ile & visible)
                if abs(math.degrees(math.atan2((lo[i, 0] + hi[i, 0]) / 2 - ox, oz - hi[i, 2]))) <= 20]
    # corps de l'île (hors Neon : rubans, lanternes et éclairs peuvent passer dessous, vus sous la racine)
    elev_corps = [math.degrees(math.atan2(lo[i, 1] - oy, oz - hi[i, 2]))
                  for i in np.flatnonzero(ile & visible & np.array([p.material != "Neon" for p in parts]))
                  if abs(math.degrees(math.atan2((lo[i, 0] + hi[i, 0]) / 2 - ox, oz - hi[i, 2]))) <= 20]
    visee = {"batiments_max_deg": round(max(elev_bat), 2) if elev_bat else None,
             "ile_dessous_deg": round(min(elev_ile), 2) if elev_ile else None,
             "ile_corps_dessous_deg": round(min(elev_corps), 2) if elev_corps else None}
    if elev_bat and elev_ile and max(elev_bat) >= min(elev_ile):
        pb["visee_ile"].append(dict(visee, probleme="bâtiment de la fenêtre au-dessus du dessous de l'île"))
    if elev_corps and min(elev_corps) < V["dessous_min_deg"] - 0.3:
        pb["visee_ile"].append(dict(visee, probleme=f"dessous de l'île sous {V['dessous_min_deg']}°"))
    # pièces de la couronne dans le cône du corps de l'île (azimut) : leur sommet reste sous la ligne du dessous du
    # corps, sinon elles semblent porter l'île (les tours de la fenêtre du fond)
    if elev_corps:
        env = plan.ILE_ENVELOPPE
        az_corps = math.degrees(math.atan2(env["x"][1], oz - env["plan_visage_z"]))
        lim = min(elev_corps) - 0.3
        piliers = {}
        for i in np.flatnonzero(tours & visible & (hi[:, 2] < oz - 1)):
            dz = oz - hi[i, 2]
            az0 = math.degrees(math.atan2(lo[i, 0] - ox, dz))
            az1 = math.degrees(math.atan2(hi[i, 0] - ox, dz))
            el = math.degrees(math.atan2(hi[i, 1] - oy, dz))
            if az0 <= az_corps and az1 >= -az_corps and el >= lim:
                g = groupes[i].split("/")[1]
                piliers[g] = max(piliers.get(g, 0.0), round(el, 2))
        visee["piliers_sous_ile"] = len(piliers)
        if piliers:
            pb["visee_ile"].append({"sous_le_corps_de_l_ile": sorted(piliers.items())[:8], "limite_deg": round(lim, 2)})
    # cône du visage : les 8 coins de chaque boîte (pièces visibles hors île, devant le plan du visage)
    zf = plan.ILE_ENVELOPPE["plan_visage_z"]
    az_max, (el0, el1) = V["visage_az_deg"], V["visage_el_deg"]
    cand = np.flatnonzero(visible & ~ile & (hi[:, 1] > oy + 20) & (lo[:, 2] < oz) & (hi[:, 2] > zf))
    masques = []
    for i in cand:
        xs = np.array([lo[i, 0], hi[i, 0]])
        zs = np.clip(np.array([lo[i, 2], hi[i, 2]]), None, oz - 1.0)
        ys = np.array([lo[i, 1], hi[i, 1]])
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
        dh = np.hypot(X - ox, oz - Z)
        az = np.degrees(np.arctan2(X - ox, oz - Z))
        el = np.degrees(np.arctan2(Y - oy, dh))
        if az.min() <= az_max and az.max() >= -az_max and el.min() <= el1 and el.max() >= el0:
            masques.append((nomme(i), round(float(az.min()), 1), round(float(el.max()), 1)))
    visee["masques_visage"] = len(masques)
    if masques:
        pb["visee_ile"] += [{"devant_le_visage": x} for x in masques[:8]]
    mon = [i for i, g in enumerate(groupes) if g.startswith(("Centre/Monument", "Provisoire/Monument"))]
    if mon and max(float(hi[i, 1]) for i in mon) > V["monument_max"] + 1e-6:
        pb["visee_ile"].append({"monument_trop_haut": round(max(float(hi[i, 1]) for i in mon), 1)})
    # --- repères ----------------------------------------------------------------------------------------------------
    noms_rep = [p.name for p in parts if p.group == GROUPE_REPERES]
    spawn = [p for p in parts if p.group == GROUPE_REPERES and p.name == "Spawn"]
    if len(spawn) != 1:
        pb["spawn"].append(f"{len(spawn)} repère(s) Spawn au lieu de 1")
    manquants = sorted({r["nom"] for r in plan.REPERES} - set(noms_rep))
    if manquants:
        pb["reperes_manquants"] += manquants
    doublons = sorted({n for n in noms_rep if noms_rep.count(n) > 1})
    if doublons:
        pb["reperes_doublons"] += doublons
    # --- sol à studs ------------------------------------------------------------------------------------------------
    for i in np.flatnonzero(np.isin(racines, ["Sol", "Trottoirs", "Routes"])):
        if parts[i].shape == "block" and "Top" not in parts[i].studs:
            pb["sol_sans_studs"].append(nomme(i))
    # --- faces confondues du sol (toutes, même teinte comprise : taches noires dans Cycles) -------------------------
    sol_parts = [p for p in parts if _racine(p.group) in ("Sol", "Trottoirs", "Routes", "TracesParcelles")
                 or p.group.startswith(("Tours/MurDeFond", "Tours/MursDAngle"))]
    fc_pb, fc_memes = _faces_confondues(sol_parts)
    fc_sol = fc_pb + fc_memes
    if fc_sol:
        pb["faces_confondues_sol"] += fc_sol[:10]
    # --- budgets ----------------------------------------------------------------------------------------------------
    BC = plan.BUDGET_CARTE
    if ctl["pieces"] > BC["pieces"]:
        pb["hors_budget"].append(f"carte : {ctl['pieces']} pièces > {BC['pieces']}")
    if ctl["neon"] > BC["neon"]:
        pb["hors_budget"].append(f"carte : {ctl['neon']} Neon > {BC['neon']}")
    if ctl["transparentes"] > BC["transparentes"]:
        pb["hors_budget"].append(f"carte : {ctl['transparentes']} transparentes > {BC['transparentes']}")
    if ctl["lumieres"] > plan.BUDGET_LUMIERES:
        pb["hors_budget"].append(f"carte : {ctl['lumieres']} lumières (PointLight) > {plan.BUDGET_LUMIERES}")
    par_module: dict = {}
    appels_hors = []
    appels_lum: list[str] = []
    provisoires = []
    if suivi is not None:
        tot = defaultdict(lambda: [0, 0, 0])
        lum = defaultdict(int)                     # lumières par module (information ; plafond : carte entière)
        for a in suivi.appels:
            if a["provisoire"]:
                tot["provisoires"][0] += a["pieces"]
                continue
            mod = _module_budget(a["fonction"])
            lum[mod] += a.get("lumieres", 0)
            for k, v in enumerate((a["pieces"], a["neon"], a["transp"])):
                tot[mod][k] += v
            cap = plan.budget_appel(a["fonction"], a["params"], a["variante"])
            if a["pieces"] > cap[0] or a["neon"] > cap[1] or a["transp"] > cap[2]:
                appels_hors.append((a["id"], a["fonction"], a["variante"], (a["pieces"], a["neon"], a["transp"]),
                                    tuple(round(v) for v in cap)))
            lcap = plan.lumieres_appel(a["fonction"], a["params"], a["variante"])
            if a.get("lumieres", 0) > lcap:
                appels_lum.append(f"appel {a['id']} ({a['fonction']} v{a['variante']}) : {a['lumieres']} lumières > "
                                  f"{lcap}")
        propres = _compter([p for p in parts if not p.group.startswith(("Provisoire/",)) and
                            _racine(p.group) in ("Sol", "Trottoirs", "Routes", "TracesParcelles", GROUPE_REPERES)
                            or p.group.startswith(("Tours/MurDeFond", "Tours/Limites", "Tours/FondsDeBaie",
                                                   "Tours/MursDAngle"))])
        tot["carte"] = list(propres)
        lum["carte"] = ctl["lumieres"] - sum(lum.values())     # posées par carte.py elle-même
        for mod, (cap, capn, capt) in plan.BUDGETS.items():
            v = tot.get(mod, [0, 0, 0])
            capl = plan.BUDGET_LUMIERES_MODULE.get(mod, 0)
            par_module[mod] = {"pieces": v[0], "plafond": cap, "neon": v[1], "plafond_neon": capn,
                               "transp": v[2], "plafond_transp": capt, "lumieres": lum.get(mod, 0),
                               "plafond_lumieres": capl}
            if v[0] > cap or v[1] > capn or v[2] > capt:
                pb["hors_budget"].append(f"module {mod} : {tuple(v)} > {(cap, capn, capt)}")
            if lum.get(mod, 0) > capl:
                pb["hors_budget"].append(f"module {mod} : {lum.get(mod, 0)} lumières > {capl}")
        par_module["provisoires"] = {"pieces": tot["provisoires"][0]}
        if appels_hors:
            pb["hors_budget"] += [f"appel {a[0]} ({a[1]} v{a[2]}) : {a[3]} > {a[4]}" for a in appels_hors[:20]]
        if appels_lum:
            pb["hors_budget"] += appels_lum[:20]
        provisoires = suivi.provisoires
    problemes.update({k: v for k, v in pb.items() if v})
    lo_all, hi_all = bornes(parts)
    return {
        "pieces": ctl["pieces"],
        "par_forme": ctl["par_forme"],
        "neon": ctl["neon"],
        "verre": ctl["verre"],
        "transparentes": ctl["transparentes"],
        "lumieres": ctl["lumieres"],
        "pieces_a_studs": ctl["pieces_a_studs"],
        "sans_collision": ctl["sans_collision"],
        "reperes": len(noms_rep),
        "spawn": [round(v, 2) for v in spawn[0].pos] if spawn else None,
        "emprise": {"min": [round(float(v), 1) for v in lo_all], "max": [round(float(v), 1) for v in hi_all]},
        "par_module": par_module,
        "provisoires": [f"{p['id']} ({p['fonction']}) : {p['raison']}" for p in provisoires],
        "nb_provisoires": len(provisoires),
        # information : emplacements de la couronne dont l'asset sort de son emprise sous y 40 (id → (écart, pièce))
        "debordements": dict(sorted(debord.items(), key=lambda kv: -kv[1][0])),
        "visee_ile": visee,
        "faces_confondues_meme_teinte": ctl["faces_confondues_meme_teinte"],
        "problemes": problemes,
    }


def faces_par_module(b: Builder) -> dict:
    """Diagnostic pour les constructeurs : faces confondues comptées module par module (chaque module seul ; les
    coïncidences entre deux modules restent dans verifications()["problemes"]["faces_confondues"])."""
    suivi: Suivi = b._suivi
    mod_de = {a["id"]: ("provisoires" if a["provisoire"] else _module_budget(a["fonction"])) for a in suivi.appels}
    paquets = defaultdict(list)
    for p in b.parts:
        g = p.group.split("/")
        if g[0] in ("Tours", "Centre", "Mobilier") and len(g) > 1 and g[1] in mod_de:
            mod = mod_de[g[1]]
        elif g[0] == "Tapis":
            mod = "tapis+centre"
        elif g[0] == "Ciel":
            mod = "onigashima" if len(g) > 1 and g[1] == "Ile" else "ciel"
        elif g[0] == "Provisoire":
            mod = "provisoires"
        else:
            mod = "carte"
        paquets[mod].append(p)
    out = {}
    module_de_part = {}
    for mod in sorted(paquets):
        pbs, memes = _faces_confondues(paquets[mod], limite=400)
        out[mod] = (len(pbs), len(memes), pbs[:2])
        for p in paquets[mod]:
            module_de_part[f"{p.group}/{p.name}"] = mod
    # coïncidences entre deux modules (un asset contre le sol, deux poses voisines…)
    pbs, _ = _faces_confondues(b.parts, limite=3000)
    inter = [(a, c, ar) for (a, c, ar) in pbs
             if module_de_part.get(a.rsplit(".", 1)[0]) != module_de_part.get(c.rsplit(".", 1)[0])]
    out["inter-modules"] = (len(inter), 0, inter[:3])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(HERE / "build" / "parts.json"))
    ap.add_argument("--stats", action="store_true", help="pièces par groupe racine et par module")
    ap.add_argument("--export", default=None, help="dossier : export Roblox avec Lune (sans Blender)")
    args = ap.parse_args()
    b = build_carte()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    b.save_json(out, meta=meta())
    v = verifications(b)
    court = {k: x for k, x in v.items() if k not in ("provisoires", "par_module")}
    print(json.dumps({"fichier": str(out), "secondes": b._duree, **court}, ensure_ascii=False, default=str))
    if args.stats:
        print(f"lumières (PointLight) : {v['lumieres']} / {plan.BUDGET_LUMIERES}")
        print("pièces par groupe racine :")
        for k, n in b.stats().items():
            print(f"  {n:6d}  {k}")
        print("par module (pièces, Neon, transparentes, lumières / plafonds) :")
        for k, d in v["par_module"].items():
            print(f"  {k:14s} {json.dumps(d, ensure_ascii=False)}")
        print("faces confondues par module (problèmes, même teinte ; premiers cas) :")
        for k, (n_pb, n_memes, ex) in faces_par_module(b).items():
            print(f"  {k:14s} {n_pb:4d} {n_memes:4d}  {json.dumps(ex, ensure_ascii=False)[:400]}")
        hors = [a for a in b._suivi.appels if not a["provisoire"]
                and any(x > c for x, c in zip((a["pieces"], a["neon"], a["transp"]),
                                              plan.budget_appel(a["fonction"], a["params"], a["variante"])))]
        if hors:
            print(f"appels hors budget ({len(hors)}) :")
            for a in hors:
                cap = tuple(round(x) for x in plan.budget_appel(a["fonction"], a["params"], a["variante"]))
                print(f"  {a['id']:16s} {a['fonction']:30s} v{a['variante']} {(a['pieces'], a['neon'], a['transp'])}"
                      f" > {cap}")
    if v["provisoires"]:
        print(f"provisoires ({len(v['provisoires'])}) :")
        par_raison = defaultdict(list)
        for p in b._suivi.provisoires:
            par_raison[(p["fonction"], p["raison"])].append(p["id"])
        for (f, r), ids in sorted(par_raison.items()):
            print(f"  {f:34s} x{len(ids):3d}  {r}  [{', '.join(ids[:4])}{' …' if len(ids) > 4 else ''}]")
    if args.export:
        print(json.dumps(exporter_roblox(out, args.export), ensure_ascii=False))


if __name__ == "__main__":
    main()
