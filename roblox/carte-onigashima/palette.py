#!/usr/bin/env python3
"""Palette de la carte Onigashima (CarteOnigashima) : ville japonaise de nuit sous l'île au crâne.

Toutes les couleurs nommées de la bible de style (SP/style/STYLE.md § 2, valeurs testées dans les esquisses), leurs
groupes d'usage, les couleurs des lumières (PointLight), les schémas par archétype et variante (SCHEMAS) et
l'humeur des quatre côtés de la couronne (ZONES).

Règles de lisibilité de nuit (STYLE.md § 2.1, à appliquer dans chaque asset) :
- R1 plancher de valeur : toute base non Neon a une valeur HSV V ≥ 0,25 (seules exceptions : petits accents comme
  les chapeaux de lanternes `noir_lanterne`) ;
- R2 contraste de voisinage : deux grandes surfaces voisines diffèrent de ΔV ≥ 0,10, ou l'une est chaude, l'autre
  froide ;
- R3 contre-jour : la lune est au nord ; toute façade sud, est ou ouest de plus de 20 × 20 a une base claire
  (`enduit`, `dalle`, `rive`) ou des fenêtres Neon chaudes ;
- R4 silhouette : les dessus vus contre le ciel sont plus sombres que lui ou bordés d'un liseré clair (`rive`,
  `ivoire`, `neige`, `ile_claire`) ;
- R5 la vapeur est en Neon (brume, bords de nuages, toute « lumière » du ciel : Neon atténué, V 0,55-0,80) ;
- R6 points chauds : le Neon chaud le plus vif (`n_oeil_coeur`, `n_oeil`) est réservé au crâne ; pas d'aplat de
  Neon pâle de plus de 6 × 6 hors des yeux ;
- R7 proportions : au plus 10-15 % de chaud, 10 % de violet surnaturel, le reste froid.
Tons dérivés permis : kit.shade(c, 0,6 à 1,25), kit.mix(a, b, t) ; kit.varier(c, rng, 0,03) pour le végétal, la
roche et les nuages seulement.

    from palette import P, c, rgb, SCHEMAS, ZONES, schema, LUMIERES
    b.box(a, b_, c("enduit"))                       # "#E2E2EC"
    s = schema("pagode", variant)                   # {"corps": "#C8352E", "toit": "#9660BE", ...}
    lum = kit.lumiere(LUMIERES["lanterne"], 16, 1.3)
"""

from __future__ import annotations

P = {
    # --- sol, tapis, laques (STYLE § 2.2) ---------------------------------------------------------------------
    "pelouse": "#3F7E36", "pelouse_claire": "#5A9C48",          # damier de la pelouse (cases de 32)
    "dalle": "#A9A3BC", "dalle_claire": "#B9B3CB",              # trottoir intérieur (dalles de 6-8 en travers)
    "pave": "#45476A", "pave_joint": "#3A3C5C",                 # route, bandes de rive, caniveaux
    "pierre_inlay": "#CFC9DD",                                  # tirets de voie, passages, nez de marche
    "planche": "#A87E52", "planche_claire": "#B88E60",          # trottoir extérieur (3 bandes), ponts, vérandas
    "bordure_rouge": "#C8352E",                                 # bordures 4 + 4 avec pierre_sombre
    "pierre_sombre": "#4E4250",                                 # bordures, socles, escaliers, plateformes
    "pierre": "#B4AEC0",                                        # lanternes de pierre, statues, ishigaki
    "gravier": "#8A8498",                                       # cours de sanctuaire, esplanade
    "laque_noire": "#3B2C45",                                   # bande du tapis
    "or": "#E2B04E",                                            # chevrons, épis, fleurons, gardes
    "laque_rouge": "#C8352E",                                   # bordures du tapis, torii, ponts, pagodes
    "laque_rouge_ombre": "#8E2A26",                             # sous-faces d'avant-toits éclairées (peint)
    "noir_kasagi": "#2A2430",                                   # poutres de torii, pieds
    "noir_lanterne": "#241A22",                                 # chapeaux de lanternes (exception R1)
    # --- bâtiments (§ 2.3) ------------------------------------------------------------------------------------
    "tuile": "#9660BE", "tuile_claire": "#A878CC",              # tuiles violettes (jupe, pentes ; deux tons)
    "faitage": "#3E2850",                                       # faîtages, blocs d'about (onigawara)
    "ardoise": "#4E5A7E", "ardoise_claire": "#627098",          # toits d'ardoise : kura, donjons, chaperons
    "rive": "#CBC3E2",                                          # planches de rive relevées : sur CHAQUE toit
    "enduit": "#E2E2EC", "enduit_ocre": "#C9AE86", "enduit_noir": "#3E3846",
    "bois": "#7E5A3C", "bois_sombre": "#4E3628", "bois_clair": "#A87E52",
    "namako": "#3C4258",                                        # soubassement des kura, joints en losange
    "ivoire": "#EDE3CC",                                        # cornes d'avant-toit, défenses de pignon
    "papier": "#F2E6CC",                                        # shoji éteint (vu de dos)
    "noren": "#2F3E8C", "noren_rouge": "#B8322C",               # rideaux de boutique, toujours unis
    # --- roches, île, crâne (§ 2.4) ---------------------------------------------------------------------------
    "roche": "#5A5470", "roche_claire": "#7A7296", "roche_ombre": "#332C44",
    "mousse": "#4A6A3A",
    "ile_roche": "#454C70", "ile_pic": "#525C80", "ile_claire": "#6A74A0", "ile_dessous": "#2C3150",
    "crane": "#8A3532", "crane_eclaire": "#B84A3C", "crane_sommet": "#4E2630",
    "dent": "#E2B48A", "corne": "#3A2230", "corne_base": "#7A3A30",
    "bouche_fond": "#1E0E14",
    "acier": "#C8CCD8", "poignee": "#D8C8A0",
    # --- nature et lointain (§ 2.5) ---------------------------------------------------------------------------
    "sakura": "#F08CC0", "sakura_ombre": "#C8509A", "sakura_claire": "#FFB8DC",
    "prunier": "#C2407E", "prunier_clair": "#E85A78",
    "momiji": "#D2452E",
    "bambou": "#5E8A4A", "bambou_clair": "#7AA35A",
    "tronc": "#5E4A3C",
    "pin": "#2F5A3A", "pin_ombre": "#20402E", "pin_clair": "#4C7240",
    "neige": "#D6DEF4", "neige_ombre": "#A4B2DA",
    "eau": "#2E6A86", "eau_profonde": "#1F3A4E",
    "cascade": "#BCD6EE", "ecume": "#DCE6F2",
    "nenuphar": "#5E9A44",
    "nuage_ombre": "#4E5A8A", "nuage": "#6A78A8",
    "lointain_1": "#5E5480", "lointain_2": "#4A4470", "lointain_neige": "#9A94C8",
    "cordon": "#201820",                                        # cordons des guirlandes
    # --- Neon (§ 2.6) : collide=False, shadow=False -----------------------------------------------------------
    "n_lanterne": "#E8461E", "n_coeur": "#FFB347", "n_doree": "#FFC65A", "n_papier": "#FFD79A",
    "n_shoji": "#F2D7A6",
    "n_oeil_coeur": "#FFF2A8", "n_oeil": "#FFD84A", "n_oeil_bord": "#FF7A2E", "n_oeil_halo": "#C8401E",
    "n_bouche": "#B0202A",
    "n_ruban": "#5B47C8", "n_ruban_coeur": "#9A88FF",
    "n_eclair": "#E6E2FF", "n_eclair_halo": "#5048E0",
    "brume": "#4E4590", "brume_claire": "#6A60B0",
    "n_jade": "#A8E8C8", "n_reflet": "#E8C45A", "n_onibi": "#8FC8FF",
    "n_cascade_lune": "#7F8FC0",                                # filets d'eau des falaises lointaines
    # --- provisoire (blocs de l'ébauche, carte.poser) ---------------------------------------------------------
    "provisoire": "#9C8CC8",
}

GROUPES = {
    "sol": ("pelouse", "pelouse_claire", "dalle", "dalle_claire", "pave", "pave_joint", "pierre_inlay", "planche",
            "planche_claire", "bordure_rouge", "pierre_sombre", "gravier"),
    "tapis": ("laque_noire", "or", "laque_rouge", "n_coeur"),
    "laques": ("laque_rouge", "laque_rouge_ombre", "noir_kasagi", "or"),
    "toits": ("tuile", "tuile_claire", "faitage", "ardoise", "ardoise_claire", "rive", "neige", "neige_ombre"),
    "murs": ("enduit", "enduit_ocre", "enduit_noir", "bois", "bois_sombre", "bois_clair", "namako", "papier"),
    "roches": ("roche", "roche_claire", "roche_ombre", "mousse", "pierre", "pierre_sombre"),
    "ile": ("ile_roche", "ile_pic", "ile_claire", "ile_dessous", "crane", "crane_eclaire", "crane_sommet", "dent",
            "corne", "corne_base", "bouche_fond", "acier", "poignee"),
    "vegetal": ("sakura", "sakura_ombre", "sakura_claire", "prunier", "prunier_clair", "momiji", "bambou",
                "bambou_clair", "tronc", "pin", "pin_ombre", "pin_clair"),
    "eau": ("eau", "eau_profonde", "cascade", "ecume", "nenuphar"),
    "lointain": ("nuage_ombre", "nuage", "lointain_1", "lointain_2", "lointain_neige"),
}
# Couleurs à poser en matériau Neon (et seulement en Neon) : collide=False, shadow=False
NEON = ("n_lanterne", "n_coeur", "n_doree", "n_papier", "n_shoji", "n_oeil_coeur", "n_oeil", "n_oeil_bord",
        "n_oeil_halo", "n_bouche", "n_ruban", "n_ruban_coeur", "n_eclair", "n_eclair_halo", "brume", "brume_claire",
        "n_jade", "n_reflet", "n_onibi", "n_cascade_lune")
# Couleurs réservées au crâne de l'île (règle R6 : les points les plus chauds de la carte)
RESERVEES_ILE = ("n_oeil_coeur", "n_oeil", "n_bouche")

# Couleurs des PointLight (kit.lumiere(couleur, portee, luminosite), STYLE § 2.6 et § 3.4)
LUMIERES = {
    "lanterne": "#FF8A3D",     # toute lanterne (chōchin, tōrō, lampions)
    "fenetre": "#FFB070",      # grandes fenêtres allumées
    "yeux": "#FF8A3D",         # yeux du crâne
    "bouche": "#FF5A2E",       # bouche du crâne
    "jade": "#7FE0B8",         # fontaine du komainu (esplanade)
    "onibi": "#8FC8FF",        # feux follets du coin hanté (NO)
}


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def c(nom: str) -> str:
    """Couleur nommée → "#RRGGBB" (KeyError si le nom n'existe pas : pas de couleur hors palette)."""
    if nom.startswith("#"):
        return nom.upper()
    return P[nom]


def rgb(nom: str) -> tuple[int, int, int]:
    return hexrgb(c(nom))


def est_neon(nom: str) -> bool:
    return nom in NEON


# =====================================================================================================================
# Schémas par archétype (variante prise modulo le nombre de schémas). Valeurs : noms de P, ou « nom*f » (shade).
# Les constructeurs peuvent ajouter des clés à leurs schémas (dans leur propre module) mais pas changer celles-ci.
# =====================================================================================================================
SCHEMAS = {
    # Front de rue (rang 1) : schémas de façade S1-S4 (STYLE § 4.D « Rythme »), paramètre `schema` des maisons
    "facade": [
        {"nom": "S1 enduit blanc, bois sombre, tuiles violettes", "mur": "enduit", "etage": "enduit",
         "bois": "bois_sombre", "toit": "tuile", "toit_cote": "tuile_claire", "faitage": "faitage",
         "socle": "pierre_sombre", "accent": "laque_rouge", "noren": "noren", "auvent": "tuile"},
        {"nom": "S2 bois sombre, laque rouge, ardoise", "mur": "bois", "etage": "bois_sombre",
         "bois": "bois_sombre", "toit": "ardoise", "toit_cote": "ardoise_claire", "faitage": "faitage",
         "socle": "pierre_sombre", "accent": "laque_rouge", "noren": "noren_rouge", "auvent": "ardoise"},
        {"nom": "S3 enduit ocre, tuiles violettes", "mur": "enduit_ocre", "etage": "enduit_ocre",
         "bois": "bois", "toit": "tuile", "toit_cote": "tuile_claire", "faitage": "faitage",
         "socle": "pierre_sombre", "accent": "laque_rouge", "noren": "noren", "auvent": "tuile"},
        {"nom": "S4 kura noir (joints blancs), ardoise", "mur": "enduit_noir", "etage": "enduit_noir",
         "bois": "bois_sombre", "toit": "ardoise", "toit_cote": "ardoise_claire", "faitage": "faitage",
         "socle": "namako", "accent": "enduit", "noren": "noren_rouge", "auvent": "ardoise"},
    ],
    # Kura (entrepôt) : v0 blanc, v1 noir
    "kura": [
        {"mur": "enduit", "base": "namako", "joint": "enduit", "porte": "bois_sombre", "toit": "ardoise",
         "toit_cote": "ardoise_claire", "faitage": "faitage"},
        {"mur": "enduit_noir", "base": "namako", "joint": "enduit", "porte": "bois_sombre", "toit": "ardoise",
         "toit_cote": "ardoise_claire", "faitage": "faitage"},
    ],
    # Toits R1 (STYLE § 4.0) : violet, ardoise, enneigé (pentes raides et faîtage en neige, jupe et rive gardées)
    "toit": [
        {"jupe": "tuile", "jupe_cote": "tuile_claire", "pente": "tuile_claire", "faitage": "faitage",
         "rive": "rive", "corne": "ivoire", "noyau": "tuile*0.8"},
        {"jupe": "ardoise", "jupe_cote": "ardoise_claire", "pente": "ardoise_claire", "faitage": "faitage",
         "rive": "rive", "corne": "ivoire", "noyau": "ardoise*0.8"},
        {"jupe": "tuile", "jupe_cote": "tuile_claire", "pente": "neige", "faitage": "neige", "rive": "rive",
         "corne": "ivoire", "noyau": "tuile*0.8"},
    ],
    # Pagodes (edifices.pagode) : v0 rouge 5 toits, v1 sombre 7 toits, v2 petite tour de baie, v3 ruine (coin NO)
    "pagode": [
        {"corps": "laque_rouge", "poteaux": "bois_sombre", "socle": "pierre_sombre", "toit": "tuile",
         "toit_cote": "tuile_claire", "faitage": "faitage", "fleche": "or", "fleche_sombre": "faitage",
         "fenetre": "n_shoji"},
        {"corps": "bois_sombre", "poteaux": "noir_kasagi", "socle": "pierre_sombre", "toit": "ardoise",
         "toit_cote": "ardoise_claire", "faitage": "faitage", "fleche": "or", "fleche_sombre": "noir_kasagi",
         "fenetre": "n_shoji"},
        {"corps": "laque_rouge", "poteaux": "bois_sombre", "socle": "pierre", "toit": "tuile",
         "toit_cote": "tuile_claire", "faitage": "faitage", "fleche": "or", "fleche_sombre": "faitage",
         "fenetre": "n_shoji"},
        {"corps": "bois_sombre", "poteaux": "noir_kasagi", "socle": "roche_ombre", "toit": "ardoise*0.8",
         "toit_cote": "ardoise", "faitage": "noir_kasagi", "fleche": "roche_ombre", "fleche_sombre": "noir_kasagi",
         "fenetre": "n_onibi"},
    ],
    # Donjons (edifices.donjon) : v0 blanc / ardoise, v1 blanc / tuiles violettes, v2 noir / ardoise, v3 coin NE
    "donjon": [
        {"mur": "enduit", "base": "pierre", "base_ombre": "pierre_sombre", "toit": "ardoise",
         "toit_cote": "ardoise_claire", "faitage": "faitage", "or": "or", "bois": "bois_sombre",
         "fenetre": "n_shoji"},
        {"mur": "enduit", "base": "pierre", "base_ombre": "pierre_sombre", "toit": "tuile",
         "toit_cote": "tuile_claire", "faitage": "faitage", "or": "or", "bois": "bois_sombre",
         "fenetre": "n_shoji"},
        {"mur": "enduit_noir", "base": "pierre", "base_ombre": "pierre_sombre", "toit": "ardoise",
         "toit_cote": "ardoise_claire", "faitage": "faitage", "or": "or", "bois": "bois_sombre",
         "fenetre": "n_shoji"},
        {"mur": "enduit", "base": "pierre", "base_ombre": "pierre_sombre", "toit": "tuile",
         "toit_cote": "tuile_claire", "faitage": "faitage", "or": "or", "bois": "noir_kasagi",
         "fenetre": "n_shoji"},
    ],
    # Tours de guet (edifices.yagura)
    "yagura": [
        {"poteaux": "bois_sombre", "croix": "bois", "socle": "pierre", "cabine": "enduit", "toit": "tuile",
         "toit_cote": "tuile_claire", "lanterne": "n_lanterne"},
        {"poteaux": "noir_kasagi", "croix": "bois_sombre", "socle": "pierre_sombre", "cabine": "bois",
         "toit": "ardoise", "toit_cote": "ardoise_claire", "lanterne": "n_lanterne"},
    ],
    # Roches (falaises.*) : v0 ardoise bleue et mousse, v1 enneigée, v2 sombre (coin hanté NO)
    "roche": [
        {"roche": "roche", "claire": "roche_claire", "ombre": "roche_ombre", "mousse": "mousse",
         "plateau": "pierre_sombre"},
        {"roche": "roche", "claire": "roche_claire", "ombre": "roche_ombre", "mousse": "neige",
         "plateau": "pierre_sombre"},
        {"roche": "roche_ombre", "claire": "roche", "ombre": "roche_ombre*0.8", "mousse": "pierre_sombre",
         "plateau": "pierre_sombre"},
    ],
}

# Humeur des côtés de la couronne (STYLE § 5.3) : schémas de façade dominants, part de toits enneigés,
# guirlandes, archétypes du rang 2. Information pour les constructeurs (plan.py porte les poses).
ZONES = {
    "est": {"humeur": "ville marchande et portuaire (fête)", "facades": (0, 2, 1), "neige": 0.0,
            "rang2": "pagodes sur pitons, donjons, tours de guet ; repère : le katana planté",
            "accents": ("laque_rouge", "n_lanterne", "sakura")},
    "ouest": {"humeur": "montagne et temples", "facades": (1, 0, 2), "neige": 0.3,
              "rang2": "amas rocheux à cascades, temples sur pilotis, pagodes ; repère : l'ombrelle rouge",
              "accents": ("neige", "pin", "cascade")},
    "nord": {"humeur": "rempart de pitons et sanctuaire sous l'île", "facades": (1, 3, 0), "neige": 0.3,
             "rang2": "amas rocheux, pagodes ; les deux tours de la fenêtre (±102)",
             "accents": ("brume", "roche_claire", "neige")},
    "sud": {"humeur": "ville-château, la plus chaude", "facades": (0, 2, 3), "neige": 0.0,
            "rang2": "donjons, tours de guet, pagodes ; repère : la grande porte (rōmon)",
            "accents": ("enduit", "or", "n_lanterne")},
}


def resoudre(spec: str) -> str:
    """« enduit » → "#E2E2EC" ; « tuile*0.8 » → shade(tuile, 0,8) en "#RRGGBB"."""
    if "*" not in spec:
        return c(spec)
    nom, f = spec.split("*")
    r, g, b = hexrgb(c(nom))
    f = float(f)
    if f <= 1:
        r, g, b = (round(v * f) for v in (r, g, b))
    else:   # éclaircir comme kit.shade : vers le blanc
        r, g, b = (round(v + (255 - v) * (f - 1)) for v in (r, g, b))
    return "#%02X%02X%02X" % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def schema(archetype: str, variante: int) -> dict:
    """Schéma de couleurs résolu en "#RRGGBB" (tuples conservés, clé « nom » gardée telle quelle) ; variante prise
    modulo le nombre de schémas."""
    s = SCHEMAS[archetype][variante % len(SCHEMAS[archetype])]
    out = {}
    for k, v in s.items():
        if k == "nom":
            out[k] = v
        elif isinstance(v, tuple):
            out[k] = tuple(resoudre(x) for x in v)
        else:
            out[k] = resoudre(v)
    return out


def _valeur(h: str) -> float:
    return max(hexrgb(h)) / 255


if __name__ == "__main__":
    for nom, liste in SCHEMAS.items():
        for i in range(len(liste)):
            schema(nom, i)
    sombres = [k for k, v in P.items() if k not in NEON and _valeur(v) < 0.25
               and k not in ("noir_lanterne", "bouche_fond", "cordon", "noir_kasagi", "ile_dessous", "pin_ombre",
                             "corne", "roche_ombre", "eau_profonde")]
    print(f"{len(P)} couleurs, {len(NEON)} Neon, {len(SCHEMAS)} archétypes, schémas résolus sans erreur ; "
          f"sous le plancher R1 (hors exceptions) : {sombres or 'aucune'}")
