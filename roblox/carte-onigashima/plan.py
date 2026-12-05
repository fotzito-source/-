#!/usr/bin/env python3
"""Plan de la carte Onigashima (CarteOnigashima) : toutes les cotes, en un seul endroit.

Même géométrie que la carte « île du futur » (CarteEgghead) qu'elle remplace : elle copie le jeu de l'utilisateur
(pelouse, trottoirs, route, tapis en U, pièces du centre, 8 parcelles VIDES, couronne de bâtiments), rhabillée en
ville japonaise de nuit sous l'île d'Onigashima (bible de style : SP/style/STYLE.md ; intention : CONCEPTION.md ;
fiches des constructeurs : SPECS.md). Le thème change l'aspect, jamais la géométrie du jeu.

Ce module ne dépend que de la bibliothèque standard (pas de bpy, pas de numpy) : carte.py, les assets et les
scripts de contrôle l'importent. Une correction du plan se fait ici et nulle part ailleurs.

Repère (celui de Roblox et du kit) : origine = centre de la carte au niveau du sol (dessus de la pelouse, y = 0) ;
+X = est, +Z = sud, le nord est -Z ; 1 unité = 1 stud ; yaw en degrés autour de Y. L'avant d'un asset regarde -Z
local ; posé avec `b.at(pos, yaw)`, son avant regarde (-sin yaw, 0, -cos yaw) et son axe X local devient
(cos yaw, 0, -sin yaw).

Source des formes et des tailles du sol, du tapis, du centre et des parcelles : le plan final du juge de la carte
Egghead (LAYOUT.md et layout.json, 13/11), qui fusionne trois reconstructions des captures de l'utilisateur
(deux caméras calibrées), arrondies au stud entier. Origine = centre de jeu : milieu du tapis et du bloc des 8
parcelles ; la pelouse et la couronne vont 35 studs plus loin au nord qu'au sud, comme dans la référence.

    python plan.py          # imprime un résumé (bandes, tapis, couronne, comptes)
"""

from __future__ import annotations

import math

# =====================================================================================================
# 1. Bandes du sol (rectangles concentriques ; demi-largeur en X, et en Z une valeur au sud, une au nord)
# =====================================================================================================
# Le juge mesure 12,5 / 36 / 17,5 (bords à 217,5 et 253,5) : les dalles gardent des bords entiers (studs
# alignés), 217 et 253, à 0,5 près ; le nord prolonge le même anneau 35 plus loin (pelouse jusqu'à -336).

PELOUSE_X = 205            # pelouse : |x| ≤ 205
PELOUSE_Z_SUD = 301        # pelouse : z ≤ 301 au sud
PELOUSE_Z_NORD = 336       # pelouse : z ≥ -336 au nord (mesuré -329 / -332 / -340 : 35 de plus qu'au sud)
DECALAGE_NORD = PELOUSE_Z_NORD - PELOUSE_Z_SUD   # 35 : tout l'anneau nord recule d'autant
TROTTOIR_INT_X = 217       # trottoir intérieur : 205 → 217 (12, juge 12,5) à l'est et à l'ouest
TROTTOIR_INT_Z_SUD = 313   # 301 → 313 au sud
TROTTOIR_INT_Z_NORD = 348  # -336 → -348 au nord
ROUTE_X = 253              # route : 217 → 253 (36)
ROUTE_Z_SUD = 349          # 313 → 349
ROUTE_Z_NORD = 384         # -348 → -384
TROTTOIR_EXT_X = 271       # trottoir extérieur : 253 → 271 (18, juge 17,5)
TROTTOIR_EXT_Z_SUD = 367   # 349 → 367
TROTTOIR_EXT_Z_NORD = 402  # -384 → -402
ALIGNEMENT_X = TROTTOIR_EXT_X        # ligne des façades de la couronne (est / ouest)
ALIGNEMENT_Z_SUD = TROTTOIR_EXT_Z_SUD    # 367
ALIGNEMENT_Z_NORD = TROTTOIR_EXT_Z_NORD  # 402
COURONNE_PROFONDEUR = 80        # profondeur de la couronne de bâtiments derrière la ligne des façades
COURONNE_X = ALIGNEMENT_X + COURONNE_PROFONDEUR             # 351 : bord extérieur de la couronne
COURONNE_Z_SUD = ALIGNEMENT_Z_SUD + COURONNE_PROFONDEUR     # 447
COURONNE_Z_NORD = ALIGNEMENT_Z_NORD + COURONNE_PROFONDEUR   # 482
MUR_FOND_EPAISSEUR = 2          # mur de fond continu au bord extérieur de la couronne (filet de sécurité)
MUR_FOND_HAUTEUR = 36           # ferme toute vue à hauteur d'œil, même par une ruelle

# Esplanade nord (renfoncement de la couronne, juge § 7) : pour |x| < 140, la couronne nord s'ouvre sur une
# esplanade de z -402 à -490 (sol sombre à rangées de tirets blancs : aire des navettes) ; ses deux flancs (x = ±140)
# et son fond (z = -490) portent un front de rue tourné vers elle ; derrière le fond, la couronne du fond (80 de
# profondeur, jusqu'à z -572) porte les deux tours qui cadrent l'œuf et le plateau du laboratoire.
ESPLANADE_X = 140               # |x| < 140 (±15)
ESPLANADE_Z = 490               # fond de l'esplanade : z = -490 (±25) = ligne des façades du fond
FLANC_PROFONDEUR = 17           # bâtiments des flancs : de x = ±140 à ±157
FOND_X = ESPLANADE_X + FLANC_PROFONDEUR + 3    # 160 : demi-largeur de la couronne du fond (mur compris)
FOND_Z = ESPLANADE_Z + COURONNE_PROFONDEUR + 2   # 572 : bord extérieur de la couronne du fond (tours Ø 58 à d 50)

# Les dalles de la couronne commencent 1 stud derrière la ligne des façades (le trottoir, ou l'esplanade, passe sous
# le pied des bâtiments) : la face avant d'un socle posé sur la ligne ne se confond jamais avec un bord de dalle.
JOINT_COURONNE = 1

TROTTOIR_LARGEUR_INT = TROTTOIR_INT_X - PELOUSE_X      # 12
ROUTE_LARGEUR = ROUTE_X - TROTTOIR_INT_X                # 36
TROTTOIR_LARGEUR_EXT = TROTTOIR_EXT_X - ROUTE_X         # 18

# Zones praticables (pelouse, trottoirs, route et esplanade) : rectangles (x0, x1, z0, z1)
ZONES_PRATICABLES = [
    (-ALIGNEMENT_X, ALIGNEMENT_X, -ALIGNEMENT_Z_NORD, ALIGNEMENT_Z_SUD),
    (-ESPLANADE_X, ESPLANADE_X, -ESPLANADE_Z, -ALIGNEMENT_Z_NORD),
]

# Niveaux (dessus des surfaces). Le sol de référence (y = 0) est la pelouse ; route et couronne sont aussi à 0
# sauf la couronne, posée au niveau des trottoirs pour que les parvis d'angle prolongent le trottoir.
NIVEAU_PELOUSE = 0.0
NIVEAU_ROUTE = 0.0
NIVEAU_TROTTOIR = 0.4      # trottoirs intérieur et extérieur : marche de 0,4 depuis la pelouse et la route
NIVEAU_COURONNE = 0.4      # sol de la couronne (prolonge le trottoir extérieur) : y de pose des bâtiments
NIVEAU_MARQUAGE = 0.1      # dessus des marquages de la route (épaisseur 0,1 posée sur la route)
EPAISSEUR_DALLE = 2.0      # les dalles de sol descendent jusqu'à y = -2 (dessous abaissés de 0 à 0,09 : carte._fond)

# Sol : pelouse en damier de cases de 32 et dalles de 8 (carte.py, STYLE § 4.F) ; les grandes dalles (route,
# planches, couronne, esplanade) sont coupées aux multiples de 64 et le groupe Sol est rangé en blocs de 64 × 64
DALLE_SOL = 64                # dalles de 64 × 64 alignées sur les multiples de 64 (bandes de bord pour compléter)

# Route pavée : deux voies de 18, tirets de pierre sur l'axe, passages de pierre (ni flèches ni lignes de rive)
ROUTE_AXE_X = (TROTTOIR_INT_X + ROUTE_X) / 2     # 235 : axe des routes est / ouest (tirets sur [235, 236])
ROUTE_AXE_Z_SUD = (TROTTOIR_INT_Z_SUD + ROUTE_Z_SUD) / 2      # 331 : route sud (tirets sur [331, 332])
ROUTE_AXE_Z_NORD = (TROTTOIR_INT_Z_NORD + ROUTE_Z_NORD) / 2   # 366 : route nord (tirets sur [-367, -366])
VOIE_LARGEUR = ROUTE_LARGEUR / 2                  # 18
TIRET_LARGEUR = 1                                 # tirets sur [235, 236] (coins entiers)
TIRET_LONGUEUR = 6
TIRET_PAS = 16                                    # 6 de trait, 10 de vide
TIRET_ARRET_COIN = 4                              # les tirets s'arrêtent à 4 studs des carrés d'angle
BORDURE_LARGEUR = 1                               # bordure côté route des deux trottoirs (4 rouges, 4 de pierre)
BORDURE_DESSUS = NIVEAU_TROTTOIR + 0.2            # 0,6 : la bordure dépasse le trottoir de 0,2
BORDURE_RAYURE = 4                                # 4 rouges, 4 de pierre sombre (bloc rouge en saillie de 0,1)

# Passages (9 bandes de pierre de 2 × 10) : sur la route est en z ≈ 137 (mesuré, juge), en miroir sur la route
# ouest (juge) ; aucun au nord (absents de la référence)
PASSAGE_LARGEUR = 10
PASSAGE_BANDE = 2
PASSAGE_ECART = 2
PASSAGES_PIETONS = [
    {"id": "Passage_E_Sud", "cote": "est", "s": 137.0},
    {"id": "Passage_O_Sud", "cote": "ouest", "s": 137.0},
]

# =====================================================================================================
# 2. Tapis roulant (U ouvert, refermé au sud ; sens antihoraire vu du dessus)
# =====================================================================================================

TAPIS_LARGEUR = 16.0        # bande = bordure 3 + tapis 10 + bordure 3 (juge ; A : 3,1 + 9,9 + 3,1)
TAPIS_BANDE = 10.0
TAPIS_BORDURE = 3.0
TAPIS_AXE_X = 48.5           # axes des deux voies droites : x = ±48,5
TAPIS_BORD_INT_X = 40.5      # bords intérieurs ±40,5 (îlot de pelouse de 81 entre les voies)
TAPIS_BORD_EXT_X = 56.5      # bords extérieurs ±56,5
TAPIS_DESSUS = 0.6           # dessus de la bande sombre
TAPIS_DESSUS_BORDURE = 1.0   # dessus des bordures (la bande est en creux de 0,4 entre elles)
TAPIS_Z_TETE = -294.0        # têtes nord des deux voies : embout carré, filet blanc en travers, RIEN de haut dessus
TAPIS_Z_FOND = TAPIS_Z_TETE  # bout physique de la bande (= la tête : pas de portail)
TAPIS_Z_APPARITION = -290.0  # milieu de la zone de tête (16 × 8) où les objets apparaissent (ouest) / disparaissent (est)
TAPIS_Z_VIRAGE = 258.5       # début du demi-octogone au sud

# Axe du tapis dans le sens du flux : tête ouest → vers le sud → demi-tour d'ouest en est → tête est
TAPIS_AXE = [
    (-48.5, TAPIS_Z_TETE),
    (-48.5, 258.5),
    (-40.5, 276.3),
    (-28.75, 286.3),
    (28.75, 286.3),
    (40.5, 276.3),
    (48.5, 258.5),
    (48.5, TAPIS_Z_TETE),
]
# Polygones du demi-tour (juge) : bord intérieur et bord extérieur de la bande ; plan.tapis_bandes() les retrouve à
# 0,1 près par décalage de l'axe (onglets aux joints)
TAPIS_VIRAGE_INT = [(-40.5, 256.7), (-33.9, 271.3), (-25.8, 278.3),
                    (25.8, 278.3), (33.9, 271.3), (40.5, 256.7)]
TAPIS_VIRAGE_EXT = [(-56.5, 260.2), (-47.1, 281.2), (-31.7, 294.3),
                    (31.7, 294.3), (47.1, 281.2), (56.5, 260.2)]
# Tronçons droits de la bande (axe), dans le sens du flux ; la voie ouest descend vers +Z, la voie est remonte
TAPIS_TRONCONS = [
    {"id": "Voie_Ouest", "de": TAPIS_AXE[0], "a": TAPIS_AXE[1]},
    {"id": "Virage_O1", "de": TAPIS_AXE[1], "a": TAPIS_AXE[2]},
    {"id": "Virage_O2", "de": TAPIS_AXE[2], "a": TAPIS_AXE[3]},
    {"id": "Virage_Sud", "de": TAPIS_AXE[3], "a": TAPIS_AXE[4]},
    {"id": "Virage_E2", "de": TAPIS_AXE[4], "a": TAPIS_AXE[5]},
    {"id": "Virage_E1", "de": TAPIS_AXE[5], "a": TAPIS_AXE[6]},
    {"id": "Voie_Est", "de": TAPIS_AXE[6], "a": TAPIS_AXE[7]},
]
CHEVRON_PAS = 8.0            # un chevron blanc tous les 8,0 le long de l'axe (juge : 17 chevrons par voie, 8,0 à 8,2)
CHEVRON_LARGEUR = 9.0        # envergure du « V » à travers la bande (≤ 10)
CHEVRON_PROFONDEUR = 3.5     # flèche du « V » dans le sens du flux
CHEVRON_TRAIT = 1.2          # largeur d'un bras

# Portails des têtes de voies : SUPPRIMÉS (juge : rien de haut sur les têtes ; les deux « portails » que A voyait
# sont les deux kiosques à dôme du U, voir CENTRE). Les cotes restent pour tapis.portail (non posé).
PORTAIL_LARGEUR = 30
PORTAIL_PROFONDEUR = 16
PORTAIL_HAUTEUR = 36
PORTAIL_OUVERTURE = 18.5
PORTAILS: list[dict] = []

# =====================================================================================================
# 3. Pièces du centre (dans le U) et apparition
# =====================================================================================================
# Chaque pièce : centre (x, z), emprise (x, z), hauteur, yaw (avant = côté où l'on joue), fonction de SPECS.md,
# paramètres facultatifs (« params ») passés à la fonction. Positions du juge (LAYOUT.md § 5), inchangées. Les clés
# Vente, Machine, Monument, Vitrine et Quetes sont aussi les noms des repères du jeu (emprises comprises) : ne pas
# les renommer ni changer leurs emprises.
CENTRE = {
    "Vente": {"x": -16.5, "z": 244.5, "emprise": (28, 24), "hauteur": 16, "yaw": 0,
              "fonction": "centre.stand_vente", "variante": 0,
              "note": "yatai (charrette-échoppe à petit toit violet, noren unis, 3 lampions) dans 28 × 24 (x -30,5 → "
                      "-2,5 ; z 232,5 → 256,5) ; l'avant regarde le nord ; demi-disque de vente (ZONE_VENTE) en dalles "
                      "bordées de laque rouge, 4 poteaux à lampion"},
    "Machine": {"x": 25.0, "z": 240.0, "emprise": (12, 10), "hauteur": 15, "yaw": 0,
                "fonction": "centre.machine", "variante": 0,
                "note": "tronc à offrandes (saisen-bako) sous une cloche de bronze et sa corde, petit portique couvert"},
    "Monument": {"x": 0.0, "z": 126.0, "emprise": (34, 36), "hauteur": 19, "yaw": 180,
                 "fonction": "centre.monument", "variante": 0, "params": {"hauteur": 19},
                 "note": "masque d'oni de pierre (cornes, rouge crane, petits yeux peints, sans Neon) sur un socle à gradins, "
                         "≤ 20 de haut (VISEE_ILE[\"monument_max\"]) : premier plan de la vue d'apparition ; "
                         "l'emprise 34 × 36 est celle du repère du jeu, l'asset peut être plus petit (≥ 20 × 20)"},
    "Vitrine": {"x": 0.0, "z": 35.5, "emprise": (38, 38), "hauteur": 2.5, "yaw": 180,
                "fonction": "centre.podium", "variante": 0, "params": {"diametre": 38},
                "note": "podium octogonal de pierre Ø 38, poteaux de garde-corps laqués et 8 petites lanternes ; disque "
                        "central de Ø 20 LIBRE (statue du jeu) ; z 35,5 : ses faces nord et sud (16,5 et 54,5) ne "
                        "tombent pas sur un joint de dalles"},
    "Quetes": {"x": 14.0, "z": 151.0, "emprise": (12, 4), "hauteur": 12, "yaw": 180,
               "fonction": "centre.panneau_quetes", "variante": 0,
               "note": "tableau d'ema : cadre de laque rouge à petit toit, face de papier clair, plaquettes de bois VIERGES (aucun texte)"},
    "Apparition": {"x": 0.0, "z": 205.0, "emprise": (10, 10), "hauteur": 1.0, "yaw": 0,
                   "fonction": "centre.apparition", "variante": 0, "params": {"rayon": 4.0},
                   "note": "disque de pierre, anneau de laque rouge, 4 lanternes basses (rien au-dessus de 3)"},
    # deux kiosques contre le bord intérieur des voies, au nord du U, tournés vers l'axe ; centres au demi-stud
    "Kiosque_Ouest": {"x": -29.5, "z": -170.5, "emprise": (20, 20), "hauteur": 24, "yaw": 270,
                      "fonction": "centre.kiosque", "variante": 0, "params": {"largeur": 20, "hauteur": 24},
                      "note": "pavillon hexagonal à toit rouge retroussé (réf. 3) ; avant vers +X"},
    "Kiosque_Est": {"x": 29.5, "z": -170.5, "emprise": (20, 20), "hauteur": 24, "yaw": 90,
                    "fonction": "centre.kiosque", "variante": 1, "params": {"largeur": 20, "hauteur": 24},
                    "note": "même modèle, toit violet ; avant vers -X"},
    "Portail": {"x": 0.0, "z": -105.0, "emprise": (20, 5), "hauteur": 26, "yaw": 180,
                "fonction": "centre.portail", "variante": 0, "params": {"hauteur": 26, "ecart": 14, "lumiere": True},
                "note": "torii rouge (myōjin) H 26, écart des piliers 14, deux lampions au pied et deux grands chōchin sous le nuki (4 lumières) ; l'avant "
                        "regarde le sud (l'apparition)"},
}
# Zone de vente : demi-disque du juge, rayon 20 centré en (-15 ; 245), ouvert vers le nord (z 225 → 245)
ZONE_VENTE = {"x": -15.0, "z": 245.0, "rayon": 20.0}
VITRINE_RAYON_LIBRE = 10.0                              # centre du podium : rien au-dessus du dessus du podium
SPAWN = {"x": 0.0, "z": 205.0, "yaw": 0}                # point d'apparition neutre ; regard vers le nord (-Z)

# =====================================================================================================
# 4. Parcelles (8, NON construites : emprises et bandes d'entrée laissées vides, marquées par des repères)
# =====================================================================================================
PARCELLE_LARGEUR = 110       # plateforme réservée en X : bord intérieur |x| = 81, bord extérieur |x| = 191
PARCELLE_PROFONDEUR = 102    # en Z
PARCELLE_X_INT = 81.0
PARCELLE_X_EXT = 191.0
PARCELLE_X_CENTRE = 136.0
RANGEES_Z = {1: 216.0, 2: 72.0, 3: -72.0, 4: -216.0}   # rangée 1 = sud ; pas 144 ; écart de 42 entre rangées
ESCALIER_X_EXT = 65.0        # bande d'entrée réservée côté tapis (rampe, borne, pastille) : de |x| = 81 à |x| = 65
ESCALIER_LONGUEUR = PARCELLE_PROFONDEUR   # sur toute la profondeur de la parcelle (juge)
ETIQUETTE_Y = 38.7           # hauteur des étiquettes « Plot » du jeu (référence) au-dessus de |x| = 76
ETIQUETTE_X = 76.0
PLATEAU_BAS = 1.75           # hauteurs des plateaux des bases de référence (information)
PLATEAU_HAUT = 5.0
APPARITION_PARCELLE_X = 62.0  # point d'apparition de chaque joueur, sur la pelouse devant son entrée (±62 ; rangée)


def _parcelles() -> list[dict]:
    out = []
    for cote, signe in (("W", -1), ("E", 1)):
        for rang, zc in RANGEES_Z.items():
            x_in, x_out = signe * PARCELLE_X_INT, signe * PARCELLE_X_EXT
            out.append({
                "id": f"{cote}{rang}", "cote": cote, "rangee": rang,
                "x": signe * PARCELLE_X_CENTRE, "z": zc,
                "x0": min(x_in, x_out), "x1": max(x_in, x_out),
                "z0": zc - PARCELLE_PROFONDEUR / 2, "z1": zc + PARCELLE_PROFONDEUR / 2,
                "escalier": {"x0": min(signe * ESCALIER_X_EXT, x_in), "x1": max(signe * ESCALIER_X_EXT, x_in),
                             "z0": zc - ESCALIER_LONGUEUR / 2, "z1": zc + ESCALIER_LONGUEUR / 2},
            })
    return out


PARCELLES = _parcelles()
# Écarts entre rangées (passages vers les parcelles) : centres z
ECARTS_RANGEES_Z = [(RANGEES_Z[1] - PARCELLE_PROFONDEUR / 2 + RANGEES_Z[2] + PARCELLE_PROFONDEUR / 2) / 2,
                    (RANGEES_Z[2] - PARCELLE_PROFONDEUR / 2 + RANGEES_Z[3] + PARCELLE_PROFONDEUR / 2) / 2,
                    (RANGEES_Z[3] - PARCELLE_PROFONDEUR / 2 + RANGEES_Z[4] + PARCELLE_PROFONDEUR / 2) / 2]

# Allées de marche à garder libres (rien de solide) : entre le tapis et les plateformes des parcelles, sur toute la
# longueur des rangées et 7 studs au-delà. Les bandes d'entrée des parcelles (|x| 65 → 81) y sont comprises.
COULOIRS_MARCHE = [
    {"id": "Allee_Ouest", "x0": -PARCELLE_X_INT, "x1": -TAPIS_BORD_EXT_X, "z0": -274.0, "z1": 274.0},
    {"id": "Allee_Est", "x0": TAPIS_BORD_EXT_X, "x1": PARCELLE_X_INT, "z0": -274.0, "z1": 274.0},
]
# Zones où le décor est permis sur la pelouse (hors couloirs, parcelles, bandes d'entrée)
DECOR_PELOUSE = {
    "marge_exterieure": "bande |x| 191 → 205 (14 de large) le long des parcelles",
    "ecarts": "écarts de 42 entre rangées, |x| 81 → 191, sans barrer le passage (un arbre isolé vers |x| 170)",
    "u_interieur": "dans le U (|x| < 40,5) autour des pièces du centre, sans gêner leurs abords",
    "marges_nord_sud": "pelouse au nord des rangées 4 (jusqu'à -336) et au sud des rangées 1, hors tapis",
}
# Points d'apparition des joueurs, un par parcelle (juge : sur la pelouse devant l'entrée), regard vers leur parcelle
APPARITIONS_PARCELLES = [
    {"id": p["id"], "x": (1 if p["cote"] == "E" else -1) * APPARITION_PARCELLE_X, "z": p["z"],
     "yaw": 270 if p["cote"] == "E" else 90} for p in PARCELLES]
HAUTEUR_LIBRE = 40.0     # rien de large (aire > 64 studs²) suspendu entre 5 et 40 au-dessus d'une zone praticable

# =====================================================================================================
# 5. La couronne : front de rue (rang 1), pièces hautes (rang 2), coins, repères de milieu de côté
# =====================================================================================================
# Coordonnées de côté : s le long de la ligne des façades, d la profondeur vers l'extérieur (d = 0 sur la ligne).
#   est        : s = z de -402 (nord) à +367 (sud) ; (x, z) = (271 + d, s)  ; yaw 90  (l'avant regarde -X)
#   ouest      : s = z de -402 à +367              ; (x, z) = (-271 - d, s) ; yaw 270 (l'avant regarde +X)
#   nord       : s = x de -271 (ouest) à +271      ; (x, z) = (s, -402 - d) ; yaw 180 (l'avant regarde +Z) ;
#                l'intervalle |x| < 157 est réservé au renfoncement (esplanade et ses flancs)
#   sud        : s = x de -271 à +271              ; (x, z) = (s, 367 + d)  ; yaw 0   (l'avant regarde -Z)
#   fond       : fond de l'esplanade, s = x de -140 à +140 ; (x, z) = (s, -490 - d) ; yaw 180
#   flanc_ouest: flanc ouest de l'esplanade, s = z de -490 à -402 ; (x, z) = (-140 - d, s) ; yaw 270
#   flanc_est  : flanc est de l'esplanade,   s = z de -490 à -402 ; (x, z) = (140 + d, s)  ; yaw 90
# Dans le repère de l'asset, la largeur suit X local (le long de la façade), la profondeur suit Z local (avant en -Z).
COTES = {
    "est": {"s0": -ALIGNEMENT_Z_NORD, "s1": ALIGNEMENT_Z_SUD, "yaw": 90},
    "ouest": {"s0": -ALIGNEMENT_Z_NORD, "s1": ALIGNEMENT_Z_SUD, "yaw": 270},
    "nord": {"s0": -ALIGNEMENT_X, "s1": ALIGNEMENT_X, "yaw": 180},
    "sud": {"s0": -ALIGNEMENT_X, "s1": ALIGNEMENT_X, "yaw": 0},
    "fond": {"s0": -ESPLANADE_X, "s1": ESPLANADE_X, "yaw": 180},
    "flanc_ouest": {"s0": -ESPLANADE_Z, "s1": -ALIGNEMENT_Z_NORD, "yaw": 270},
    "flanc_est": {"s0": -ESPLANADE_Z, "s1": -ALIGNEMENT_Z_NORD, "yaw": 90},
}
_CX = ALIGNEMENT_X + COURONNE_PROFONDEUR / 2                 # 311 : centre des carrés d'angle de 80 × 80
COINS_CENTRES = {"ne": (_CX, -(ALIGNEMENT_Z_NORD + 40.0), 135), "no": (-_CX, -(ALIGNEMENT_Z_NORD + 40.0), 225),
                 "se": (_CX, ALIGNEMENT_Z_SUD + 40.0, 45), "so": (-_CX, ALIGNEMENT_Z_SUD + 40.0, 315)}
D_RANG2 = 50.0          # profondeur de l'axe des tours du rang 2
RAYON_RANG2_MAX = 29.0  # Ø ≤ 58 au sol : leur avant reste à d ≥ 21, derrière le rang 1 (d ≤ 17)
PROF_RANG1_MAX = 17.0   # profondeur des éléments du rang 1 posés devant une tour


def cote_vers_monde(cote: str, s: float, d: float) -> tuple[float, float, float]:
    """(s, d) d'un côté de la couronne → (x, z, yaw) dans la carte."""
    if cote == "est":
        return (ALIGNEMENT_X + d, s, 90.0)
    if cote == "ouest":
        return (-ALIGNEMENT_X - d, s, 270.0)
    if cote == "nord":
        return (s, -ALIGNEMENT_Z_NORD - d, 180.0)
    if cote == "sud":
        return (s, ALIGNEMENT_Z_SUD + d, 0.0)
    if cote == "fond":
        return (s, -ESPLANADE_Z - d, 180.0)
    if cote == "flanc_ouest":
        return (-ESPLANADE_X - d, s, 270.0)
    if cote == "flanc_est":
        return (ESPLANADE_X + d, s, 90.0)
    raise ValueError(cote)


# Sanctuaire de l'esplanade (edifices.sanctuaire) : rang 1 du fond, 100 × 60 (z -490 → -550), centré sur l'axe
SANCTUAIRE_PROFONDEUR = 60.0

# --- Rang 1 : front de rue continu, en intervalles jointifs de s (largeur, fonction, variante, params) ---------
# Bible § 4.D : bas (16-40), continu, chaud ; mur de façade à d 2,5-3 derrière la ligne ; auvents, lanternes et noren
# entre d 0,2 et le mur ; RIEN ne franchit la ligne des façades (d < 0). « devant » = élément peu profond (≤ 17) posé
# devant une pièce du rang 2 ; « baie » = élément posé entre deux pièces du rang 2 (profondeur ≤ 30) ; None =
# intervalle réservé à un repère de milieu de côté. Chaque élément remplit exactement largeur × profondeur (forme
# « rect », avant sur la ligne des façades) : la fonction reçoit largeur, profondeur, hauteur et ses params.
# Rythme : schémas de façade S1-S4 (palette.SCHEMAS["facade"], paramètre `schema` 0-3) alternés, hauteurs 16 / 24 /
# 32, toits enneigés (neige=True) sur un toit sur 4 environ à l'ouest et au nord.
MA, KU, AU, CO, PS = ("maisons.machiya", "maisons.kura", "maisons.auberge", "maisons.connecteur",
                      "maisons.passage_sanctuaire")
PG, YG = "edifices.pagode", "edifices.yagura"


def _ma(largeur, v, h, sch, neige=False, prof=14):
    """machiya (D1) : variante 0 boutique (noren + treillis), 1 maison à treillis (koshi), 2 double boutique."""
    return (largeur, MA, v, {"hauteur": h, "profondeur": prof, "schema": sch, "neige": neige})


def _ku(largeur, v, h=18, neige=False, prof=14):
    """kura (D2) : variante 0 blanc, 1 noir ; volontairement sombre, sans lumière."""
    return (largeur, KU, v, {"hauteur": h, "profondeur": prof, "neige": neige})


def _au(largeur, v, h, sch=0, neige=False, prof=28):
    """maison de thé / auberge (D3) : variante 0 maison de thé (2 niveaux), 1 auberge (3 niveaux, balcon)."""
    return (largeur, AU, v, {"hauteur": h, "profondeur": prof, "schema": sch, "neige": neige})


def _co(largeur, v, h=16, neige=False, prof=12):
    """connecteur (D6) : 0 mur dobei blanc, 1 mur ocre, 2 palissade de bambou et petit pin, 3 entrée de ruelle."""
    return (largeur, CO, v, {"hauteur": h, "profondeur": prof, "neige": neige})


def _ps(largeur, v, prof=16):
    """passage de sanctuaire (D5) : torii (écart 6-8), 2 petites lanternes de pierre, clôture basse ; v1 : + hokora."""
    return (largeur, PS, v, {"profondeur": prof})


def _tb(largeur, fonction, v, h, prof=28, neige=False):
    """tour de baie (D4, edifices.py) : pagode variante 2 (3 toits) ou yagura variante 1 (petite), sur un socle de
    pierre qui ferme toute la largeur de l'intervalle côté rue (le front de rue reste continu)."""
    return (largeur, fonction, v, {"hauteur": h, "profondeur": prof, "neige": neige})


RANG1 = {
    "est": [   # ville marchande et portuaire : S1 / S3 / S2, auberges, lanternes, guirlandes au-dessus
        _co(8, 0),                                          # bout nord
        _ma(27, 0, 24, 0),                                  # devant -376 (tour de guet)
        _ku(24, 1, 20, prof=20),                            # baie -355
        _co(8, 1, 14),
        _ma(30, 1, 16, 2),                                  # devant -320 (pagode sur piton)
        _co(8, 2, 14),
        _au(34, 0, 30, 0),                                  # baie -280
        _co(8, 0),
        _ma(30, 2, 24, 1),                                  # devant -240 (donjon)
        _co(8, 3),
        _tb(34, PG, 2, 85),                                 # baie -200
        _co(8, 1, 14),
        _ma(16, 0, 16, 2), _ku(14, 0, 18),                  # devant -160 (tour de guet)
        _co(8, 0),
        _au(34, 1, 32, 2),                                  # baie -120
        _co(8, 2, 14),
        _ma(30, 1, 24, 0),                                  # devant -80 (pagode à 7 toits)
        _co(8, 0),
        _tb(27, YG, 1, 75),                                 # baie -43,5
        _co(8, 1),                                          # aile du repère
        (44, None, 0, {}),                                  # repère E : le katana planté (rang 2)
        _co(8, 1),                                          # aile du repère
        _ps(27, 0, prof=20),                                # baie 43,5
        _co(8, 0),
        _ma(30, 0, 16, 1),                                  # devant 80 (donjon)
        _co(8, 3),
        _tb(34, PG, 2, 90),                                 # baie 120
        _co(8, 1, 14),
        _ku(14, 1, 18), _ma(16, 2, 24, 2),                  # devant 160 (tour de guet)
        _co(8, 0),
        _au(34, 0, 28, 1),                                  # baie 200
        _co(8, 2, 14),
        _ma(30, 1, 24, 0),                                  # devant 240 (pagode)
        _co(8, 0),
        _au(34, 1, 32, 2),                                  # baie 280
        _co(8, 1, 14),
        _ma(30, 0, 16, 3),                                  # devant 320 (donjon)
        _co(8, 3),
        _ku(24, 0, 20, prof=20),                            # bout sud
    ],
    "ouest": [   # montagne et temples : S2 / S1, toits enneigés, passages de sanctuaire, tours de baie
        _co(8, 2, 14, neige=True),                          # bout nord
        _ma(27, 1, 16, 1, neige=True),                      # devant -376 (amas rocheux)
        _tb(24, PG, 2, 80, prof=22, neige=True),            # baie -355
        _co(8, 0),
        _ma(30, 0, 24, 0),                                  # devant -320 (temple sur pilotis)
        _co(8, 1, 14),
        _au(34, 1, 30, 1, neige=True),                      # baie -280
        _co(8, 3),
        _ku(14, 1, 18), _ma(16, 2, 16, 2),                  # devant -240 (pagode)
        _co(8, 0),
        _ps(34, 1, prof=22),                                # baie -200
        _co(8, 2, 14),
        _ma(30, 1, 24, 3, neige=True),                      # devant -160 (amas rocheux)
        _co(8, 0),
        _tb(34, PG, 2, 92, neige=True),                     # baie -120
        _co(8, 1, 14),
        _ma(30, 0, 16, 1),                                  # devant -80 (temple sur pilotis)
        _co(8, 3),
        _au(27, 0, 28, 0),                                  # baie -43,5
        _co(8, 1),                                          # aile du repère
        (44, None, 0, {}),                                  # repère O : l'ombrelle rouge (rang 2)
        _co(8, 1),                                          # aile du repère
        _tb(27, YG, 1, 78),                                 # baie 43,5
        _co(8, 0),
        _ma(30, 2, 24, 2),                                  # devant 80 (pagode)
        _co(8, 2, 14),
        _au(34, 1, 32, 1, neige=True),                      # baie 120
        _co(8, 0),
        _ma(30, 0, 16, 0),                                  # devant 160 (amas rocheux)
        _co(8, 3),
        _tb(34, PG, 2, 88),                                 # baie 200
        _co(8, 1, 14),
        _ma(16, 1, 24, 3), _ku(14, 0, 18),                  # devant 240 (temple sur pilotis)
        _co(8, 0),
        _ps(34, 0, prof=22),                                # baie 280
        _co(8, 2, 14),
        _ma(30, 0, 24, 1, neige=True),                      # devant 320 (pagode)
        _co(8, 0),
        _ku(24, 1, 20, neige=True, prof=20),                # bout sud
    ],
    "nord": [   # rempart de pitons : S2 / S4, neige
        _co(16, 2, 14, neige=True),                         # bout ouest
        _ma(30, 1, 16, 1, neige=True),                      # devant -240 (amas rocheux)
        _ku(20, 1, 18, neige=True, prof=16),                # baie -215
        _co(8, 0),
        _ma(30, 0, 24, 3),                                  # devant -182 (pagode)
        _co(10, 1, 14),                                     # angle du renfoncement
        (314, None, 0, {}),                                 # renfoncement (esplanade)
        _co(10, 1, 14),                                     # angle du renfoncement
        _ma(30, 2, 24, 1, neige=True),                      # devant 182 (amas rocheux)
        _co(8, 3),
        _ku(20, 0, 18, prof=16),                            # baie 215
        _ma(30, 1, 16, 0),                                  # devant 240 (pagode)
        _co(16, 2, 14, neige=True),                         # bout est
    ],
    # fond de l'esplanade (z = -490, avant vers le sud) : au centre le sanctuaire (repère de l'esplanade, edifices.py,
    # ≤ 100 de haut : VISEE_ILE) ; de part et d'autre un passage de sanctuaire et un front bas devant les deux tours
    # de la fenêtre ; rien au-dessus de VISEE_ILE["fenetre"]["hauteur_max"] dans |x| < 70
    "fond": [
        _ku(24, 0, 18, neige=True),
        _ma(30, 1, 16, 2),                                  # devant -102 (tour de la fenêtre ouest)
        _co(8, 0, 14),
        _ps(28, 1),
        (100, "edifices.sanctuaire", 0, {"hauteur": 70, "profondeur": SANCTUAIRE_PROFONDEUR}),   # haiden
        _ps(28, 1),
        _co(8, 0, 14),
        _ma(30, 0, 16, 0),                                  # devant 102 (tour de la fenêtre est)
        _ku(24, 1, 18, neige=True),
    ],
    # flancs de l'esplanade (88 de long, de z -490 à -402 ; profondeur ≤ 17 : x de ±140 à ±157)
    "flanc_ouest": [
        _co(8, 1),
        _ma(30, 0, 16, 1, neige=True),
        _co(8, 2, 14),
        _ma(26, 2, 24, 2),
        _co(16, 0),                                         # angle sur la rue
    ],
    "flanc_est": [
        _co(8, 1),
        _ma(30, 1, 24, 2),
        _co(8, 3),
        _ma(26, 0, 16, 0),
        _co(16, 0),                                         # angle sur la rue
    ],
    "sud": [   # ville-château, la plus chaude : S1 / S3, auberges, lanternes
        _co(16, 0),                                         # bout ouest
        _ma(30, 0, 24, 0),                                  # devant -240 (donjon)
        _co(8, 3),
        _au(34, 1, 32, 0),                                  # baie -200
        _co(8, 1, 14),
        _ma(30, 2, 16, 2),                                  # devant -160 (tour de guet)
        _co(8, 0),
        _tb(34, PG, 2, 90),                                 # baie -120
        _co(8, 2, 14),
        _ma(16, 1, 24, 1), _ku(14, 0, 18),                  # devant -80 (pagode)
        _co(8, 3),
        _au(27, 0, 28, 2),                                  # baie -43,5
        _co(8, 1),                                          # aile du repère
        (44, None, 0, {}),                                  # repère S : la grande porte (rōmon, rang 2)
        _co(8, 1),                                          # aile du repère
        _au(27, 0, 28, 0),                                  # baie 43,5
        _co(8, 0),
        _ma(30, 0, 16, 3),                                  # devant 80 (donjon)
        _co(8, 2, 14),
        _tb(34, YG, 1, 80),                                 # baie 120
        _co(8, 3),
        _ma(30, 1, 24, 0),                                  # devant 160 (tour de guet)
        _co(8, 1, 14),
        _au(34, 1, 30, 2),                                  # baie 200
        _co(8, 0),
        _ma(30, 2, 24, 1),                                  # devant 240 (pagode)
        _co(16, 3),                                         # bout est
    ],
}

# --- Rang 2 : pièces hautes (115-250) à d = 50, repères de milieu de côté à d 22-27 ---------------------------------
# Chaque pièce : fonction, variante, hauteur TOTALE, diamètre au sol. « socle » = (variante, hauteur[, plateau]) d'un
# piton (falaises.piton) posé d'abord, dont le plateau plat est exactement à sa hauteur ; l'édifice est posé dessus
# (y = NIVEAU_COURONNE + hauteur du socle), avec hauteur = totale - socle et diametre = plateau + 8 (les avant-toits
# débordent du plateau). Plateau par défaut : round(0,6 × diamètre). Bible § 4.C : sommet couronné, au moins 4
# fenêtres chaudes côté pelouse, liseré clair en haut, voisins à 10 % d'écart de hauteur au moins, lumière au pied
# côté pelouse (portée par le piton quand il y en a un).
AM, DJ, TP = "falaises.amas_rochers", "edifices.donjon", "edifices.temple_pilotis"
ROMON_PROFONDEUR = 40.0       # grande porte du sud : rectangle 44 × 40 (d 2 → 42), avant sur la ligne des façades


def _r2(s, fonction, variante, h, diam, d=D_RANG2, socle=None, **params):
    return {"s": s, "d": d, "fonction": fonction, "variante": variante, "hauteur": h, "diametre": diam,
            "socle": socle, "params": params}


RANG2 = {
    "est": [   # pagodes sur pitons, donjons, tours de guet ; repère : le katana planté
        _r2(-376, YG, 0, 125, 40),
        _r2(-320, PG, 0, 200, 54, socle=(0, 95)),
        _r2(-240, DJ, 0, 160, 48),
        _r2(-160, YG, 0, 120, 40, schema=1),
        _r2(-80, PG, 1, 185, 50, socle=(0, 85)),
        _r2(0, "falaises.repere_katana", 0, 210, 48, d=26, repere="milieu_est"),
        _r2(80, DJ, 1, 165, 54),
        _r2(160, YG, 0, 130, 40),
        _r2(240, PG, 0, 195, 50, socle=(0, 90)),
        _r2(320, DJ, 2, 150, 52),
    ],
    "ouest": [   # amas rocheux à cascades, temples sur pilotis, pagodes ; repère : l'ombrelle rouge
        _r2(-376, AM, 1, 130, 46),
        _r2(-320, TP, 0, 175, 56, socle=(1, 105, 44)),
        _r2(-240, PG, 0, 205, 50, socle=(1, 100), neige=True),
        _r2(-160, AM, 0, 140, 54),
        _r2(-80, TP, 1, 160, 50, socle=(0, 95, 40)),
        _r2(0, "falaises.repere_parasol", 0, 205, 50, d=27, repere="milieu_ouest"),
        _r2(80, PG, 1, 180, 46, socle=(1, 85), neige=True),
        _r2(160, AM, 1, 145, 54),
        _r2(240, TP, 0, 170, 52, socle=(0, 100, 42)),
        _r2(320, PG, 0, 210, 50, socle=(0, 100)),
    ],
    "nord": [   # rempart de pitons
        _r2(-240, AM, 1, 165, 46),
        _r2(-184, PG, 1, 205, 54, socle=(1, 95), neige=True),   # rayon 27 : reste hors du flanc ouest
        _r2(182, AM, 0, 175, 44),
        _r2(240, PG, 0, 200, 48, socle=(1, 95), neige=True),
    ],
    # derrière le fond de l'esplanade : les deux tours de la fenêtre (x ±106 : hors du cône du visage vu de
    # l'apparition, |az| > 6°) cadrent l'île par en dessous. Elles sont dans le cône du corps de l'île (|az| ≈ 8°) :
    # leur sommet reste sous la ligne du dessous du corps vue de l'apparition (9° : y ≈ 129 à z -540 ; elles
    # montent à 8,3° au plus), sinon elles se lisent comme des piliers qui portent l'île (carte.verifications) ;
    # leur flèche penche de 4° vers l'axe (`penche` > 0 : vers +X local ; yaw 180 : +X local = -X monde)
    "fond": [
        _r2(-106, PG, 1, 120, 52, socle=(0, 52), penche=-4.0, repere="fenetre_ouest"),
        _r2(106, PG, 1, 116, 48, socle=(0, 50), penche=4.0, repere="fenetre_est"),
    ],
    "sud": [   # ville-château : donjons, tours de guet, pagodes ; repère : la grande porte
        _r2(-240, DJ, 1, 170, 48),
        _r2(-160, YG, 0, 125, 42),
        _r2(-80, PG, 0, 165, 46, socle=(0, 75)),
        _r2(0, "maisons.romon", 0, 150, 44, d=2 + ROMON_PROFONDEUR / 2, repere="milieu_sud"),
        _r2(80, DJ, 0, 175, 54),
        _r2(160, YG, 0, 130, 40, schema=1),
        _r2(240, PG, 0, 185, 46, socle=(0, 85)),
    ],
}

# --- Coins : un grand repère par coin, centré dans le carré d'angle de 80 × 80, avant vers le centre ----------
# NE donjon à 5 niveaux ; SE donjon ; SO la plus haute pagode (5 toits) sur piton ; NO le coin hanté : pagode en
# ruine (variante 3) sur un piton sombre (variante 2), arbres morts, tombes et feux follets à son pied (MOBILIER).
COINS = [
    {"id": "Coin_NE", "coin": "ne", "fonction": DJ, "variante": 3, "hauteur": 245, "diametre": 72,
     "params": {"coin": True, "etages": 5}},
    {"id": "Coin_NO", "coin": "no", "fonction": PG, "variante": 3, "hauteur": 240, "diametre": 72,
     "socle": (2, 120), "params": {"coin": True}},
    {"id": "Coin_SE", "coin": "se", "fonction": DJ, "variante": 1, "hauteur": 232, "diametre": 70,
     "params": {"coin": True, "etages": 5}},
    {"id": "Coin_SO", "coin": "so", "fonction": PG, "variante": 0, "hauteur": 250, "diametre": 70,
     "socle": (0, 110), "params": {"coin": True}},
]

_PREFIXES = {"est": "E", "ouest": "O", "nord": "N", "sud": "S", "fond": "F", "flanc_ouest": "FO", "flanc_est": "FE"}


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.1f}".replace(".", "_")


def _socle(diam: float, socle) -> dict | None:
    """Piton posé sous un édifice : (variante, hauteur[, plateau]) → appel de falaises.piton (repère de l'emplacement,
    au sol de la couronne). Il porte la lumière du pied de la pièce (lumiere=True)."""
    if not socle:
        return None
    v, hs = socle[0], float(socle[1])
    plateau = float(socle[2]) if len(socle) > 2 else float(round(0.6 * diam))
    return {"module": "falaises", "fonction": "piton", "variante": v, "hauteur": hs,
            "params": {"hauteur": hs, "diametre": float(diam), "plateau": plateau, "lumiere": True}}


def _piece_haute(ident, cote, rang, s, d, x, z, yaw, fonction, variante, h, diam, socle, extra) -> dict:
    module, nom = fonction.split(".")
    extra = dict(extra)
    repere = extra.pop("repere", None)
    so = _socle(diam, socle)
    y0 = so["hauteur"] if so else 0.0
    if nom == "romon":
        forme, larg, prof = "rect", float(diam), ROMON_PROFONDEUR
        params = {"hauteur": h, "largeur": larg, "profondeur": prof}
    else:
        forme, larg, prof = "rond", float(diam), float(diam)
        params = {"hauteur": h - y0, "diametre": (so["params"]["plateau"] + 8.0) if so else float(diam)}
    params.update(extra)
    return {"id": ident, "cote": cote, "rang": rang, "s": s, "d": d, "x": round(x, 3), "z": round(z, 3),
            "yaw": float(yaw), "largeur": larg, "profondeur": prof, "hauteur": h, "diametre_sol": float(diam),
            "module": module, "fonction": nom, "variante": variante, "forme": forme, "params": params,
            "repere": repere, "socle": so, "y0": y0}


def _ceinture() -> list[dict]:
    """Liste explicite des emplacements de la couronne (rang 1, rang 2, coins). Clés : id, cote, rang, s, d, x, z, yaw,
    largeur, profondeur, hauteur (totale), diametre_sol, module, fonction, variante, forme (« rect » / « rond »),
    params (appel de la fonction), et pour le rang 2 et les coins : repere, socle (None ou appel du piton), y0 (hauteur
    de pose de l'édifice au-dessus du sol de la couronne)."""
    out = []
    for cote, seq in RANG1.items():
        p = _PREFIXES[cote]
        s = COTES[cote]["s0"]
        for k, item in enumerate(seq):
            largeur, fonction, variante, params = item[0], item[1], item[2], dict(item[3])
            s0, s1 = s, s + largeur
            s = s1
            if fonction is None:
                continue
            module, nom = fonction.split(".")
            prof = params["profondeur"]
            params["largeur"] = largeur
            sc, dc = (s0 + s1) / 2, prof / 2
            x, z, yaw = cote_vers_monde(cote, sc, dc)
            out.append({
                "id": f"{p}-R1-{k:02d}", "cote": cote, "rang": 1, "s0": s0, "s1": s1, "s": sc, "d": dc,
                "x": round(x, 3), "z": round(z, 3), "yaw": yaw, "largeur": largeur, "profondeur": prof,
                "hauteur": params.get("hauteur"), "diametre_sol": None, "module": module, "fonction": nom,
                "variante": variante, "forme": "rect", "params": params, "socle": None, "y0": 0.0,
            })
        if abs(s - COTES[cote]["s1"]) > 1e-6:
            raise ValueError(f"rang 1 {cote} : la séquence couvre {s - COTES[cote]['s0']} au lieu de "
                             f"{COTES[cote]['s1'] - COTES[cote]['s0']}")
    for cote, seq in RANG2.items():
        p = _PREFIXES[cote]
        for t in seq:
            x, z, yaw = cote_vers_monde(cote, t["s"], t["d"])
            out.append(_piece_haute(f"{p}-T{_fmt(t['s'])}", cote, 2, t["s"], t["d"], x, z, yaw, t["fonction"],
                                    t["variante"], t["hauteur"], t["diametre"], t["socle"], t["params"]))
    for c in COINS:
        x, z, yaw = COINS_CENTRES[c["coin"]]
        e = _piece_haute(c["id"], "coin_" + c["coin"], 0, 0.0, 40.0, x, z, yaw, c["fonction"], c["variante"],
                         c["hauteur"], c["diametre"], c.get("socle"), dict(c.get("params", {}), repere="coin"))
        out.append(e)
    return out


CEINTURE = _ceinture()
CEINTURE_PAR_ID = {e["id"]: e for e in CEINTURE}

# --- Fermeture de la couronne au niveau de la rue (inchangé) -------------------------------------------------------
# Barrière de collision invisible et continue sur la ligne des façades (transparence 1, collision, sans ombre ni
# studs, groupe Tours/Limites), de y 0,4 à 40, qui suit le renfoncement de l'esplanade : on ne passe pas dans les
# coulisses de la couronne. La caméra Roblox (Popper) ignore les pièces transparentes.
LIMITE_FACADES = {"retrait": 0.2, "epaisseur": 1.0, "bas": NIVEAU_COURONNE, "haut": 40.0}
# Fonds de baie : un mur plein derrière les intervalles des repères de milieu de côté (katana, ombrelle), à la
# profondeur des ailes (14) : les interstices de part et d'autre du piton montrent un mur, pas les coulisses. La
# grande porte (rect 44 × 40) remplit son intervalle : pas de fond de baie derrière elle.
FONDS_DE_BAIE = {"hauteur": 24.0, "epaisseur": 1.8, "retrait_bouts": 0.05}

# =====================================================================================================
# 6. Ciel : l'île d'Onigashima, les nuages en volutes, les bandes de brume, les lanternes volantes, la couronne de
#    falaises lointaines et les guirlandes de lampions. La lune est celle du moteur (STYLE § 3.1) : aucune pièce,
#    meta « lune_ciel » absente ; Roblox ClockTime 21,5, latitude -36,5 ; vue de l'apparition, son disque passe derrière
#    la corne ouest de l'île. Tout le ciel est sans ombre portée (shadow=False, posé par carte.ciel()).
# =====================================================================================================
# L'île : asset du constructeur de l'île (assets/onigashima.py, STYLE § 4.A), interface fixe :
#   ile_onigashima(b, variant=0, F=170.0, **params) -> {"emprise", "hauteur", "bas", "haut", "plan_visage_z", "yeux", …}
#   origine = niveau de la bouche (ym) sur l'axe du visage ; avant = -Z local ; variantes 0 (A1-A7), 1 (+ katana et
#   éclairs), 2 (ombrelle à la place de l'édifice de l'épaule ouest) ; plafonds 900 pièces / 180 Neon / 6
#   transparentes / 5 lumières.
ONIGASHIMA = {
    "x": 0.0, "y": 365.0, "z": -1000.0, "yaw": 180,       # bouche (ym) à y 365 ; yaw 180 : le visage regarde la carte
    "F": 170.0,                                          # échelle du visage (STYLE § 4.A)
    "fonction": "onigashima.ile_onigashima", "variante": 1, "params": {"F": 170.0},
    "note": "variante 1 : le katana de l'épaule est et les deux éclairs ajoutent la menace vue de l'esplanade ; le "
            "repère de milieu de côté ouest (l'ombrelle) répond à la réf. 3 sans doubler l'ombrelle de la variante 2",
}
_F, _YM, _ZI = ONIGASHIMA["F"], ONIGASHIMA["y"], ONIGASHIMA["z"]
# Enveloppe de l'île en coordonnées MONDE (yaw 180 : le local -Z regarde +Z) ; sert à l'ébauche et aux contrôles
ILE_ENVELOPPE = {
    "x": (-1.55 * _F, 1.55 * _F),                 # corps ±264
    "x_rubans": (-2.0 * _F, 2.0 * _F),            # rubans de flammes ±340
    "bas": _YM - 0.95 * _F,                       # pointes des stalactites ≈ 203,5
    "haut": _YM + 1.62 * _F,                      # pointes des cornes ≈ 640
    "plan_visage_z": _ZI + 0.30 * _F,             # plan du visage ≈ -949
    "dos_z": _ZI - 0.70 * _F,                     # dos du corps ≈ -1119
    "visage": {"x": (-0.50 * _F, 0.50 * _F), "y": (_YM, _YM + 0.78 * _F)},
    "yeux": [(-0.22 * _F, _YM + 0.48 * _F), (0.22 * _F, _YM + 0.48 * _F)],
}
LUNE = {"moteur": True, "azimut": 350.0, "elevation": 28.0, "taille_angulaire": 18.0,
        "note": "lune du moteur (Roblox et Blender), jamais en pièces ; derrière la corne ouest vue de l'apparition"}

# Visée depuis l'œil d'apparition (STYLE § 5.5) ; remplace la fenêtre de l'œuf d'Egghead. Contrôles de
# carte.verifications() : (1) les bâtiments de la fenêtre restent sous le dessous de l'île ; (2) rien (nuage,
# guirlande, lanterne, haut de tour) dans le cône du visage vu de l'œil ; (3) le monument ≤ 20.
OEIL_APPARITION = (0.0, 8.0, 217.5)      # œil du joueur à l'apparition (caméra Roblox par défaut)
VISEE_ILE = {
    "oeil": OEIL_APPARITION,
    "dessous_min_deg": 9.0,             # dessous de l'île (stalactites) : 9,2° prévus, jamais sous 9,0°
    "fenetre": {"x0": -70.0, "x1": 70.0, "z0": -FOND_Z, "z1": -ALIGNEMENT_Z_NORD, "hauteur_max": 100.0},
    "visage_az_deg": 6.0,               # cône du visage : |azimut| ≤ 6°, élévation 15-25°
    "visage_el_deg": (15.0, 25.0),
    "monument_max": 20.0,
    "cible": {"rebord_deg": 17.0, "yeux_deg": 20.6, "cornes_deg": 28.0, "cadre_haut_deg": 23.7},
}


def _yaw_vers(x, z, cx, cz) -> float:
    """yaw qui tourne l'avant (-Z local) de (x, z) vers (cx, cz)."""
    return round(math.degrees(math.atan2(-(cx - x), -(cz - z))) % 360, 2)


# Nuages en volutes (STYLE § 4.B2) : face à l'apparition, autour de l'île et au-dessus des falaises lointaines, jamais
# devant le crâne ni devant le disque de la lune (az -19 → -1°, él. 19-37° vu de l'apparition)
NUAGES = [dict(n, yaw=_yaw_vers(n["x"], n["z"], 0.0, OEIL_APPARITION[2])) for n in (
    {"id": "Nuage_NO", "x": -480.0, "y": 330.0, "z": -1150.0, "largeur": 200, "variante": 0},
    {"id": "Nuage_NE", "x": 520.0, "y": 420.0, "z": -1100.0, "largeur": 180, "variante": 1},
    {"id": "Nuage_NE_Bas", "x": 450.0, "y": 230.0, "z": -820.0, "largeur": 120, "variante": 2},
    {"id": "Nuage_Haut_O", "x": -700.0, "y": 560.0, "z": -1250.0, "largeur": 220, "variante": 1},
    {"id": "Nuage_E", "x": 820.0, "y": 300.0, "z": -150.0, "largeur": 200, "variante": 0},
    {"id": "Nuage_O", "x": -780.0, "y": 280.0, "z": -400.0, "largeur": 180, "variante": 2},
    {"id": "Nuage_SO", "x": -560.0, "y": 260.0, "z": 760.0, "largeur": 200, "variante": 1},
    {"id": "Nuage_S", "x": 320.0, "y": 240.0, "z": 900.0, "largeur": 160, "variante": 0},
)]


def _brume_piece(ident: str, y: float, variante: int = 0, crochet: int = 1, hauteur: float = 10.0) -> dict:
    """Bande de brume à la taille d'une pièce de la couronne : arc devant sa face côté pelouse, centré sur l'axe de la
    pièce (courbe = rayon + 3), à y au-dessus du sol de la couronne."""
    e = CEINTURE_PAR_ID[ident]
    r = (e["diametre_sol"] or e["largeur"]) / 2 + 3.0
    a = math.radians(e["yaw"])
    fx, fz = -math.sin(a), -math.cos(a)
    return {"id": f"Brume_{ident}", "piece": ident, "x": round(e["x"] + fx * r, 2), "y": NIVEAU_COURONNE + y,
            "z": round(e["z"] + fz * r, 2), "yaw": e["yaw"], "longueur": round(2.8 * (r - 3.0)), "hauteur": hauteur,
            "courbe": round(r, 1), "crochet": crochet, "variante": variante}


# Bandes de brume (STYLE § 4.B3) : Neon atténué, crochet à un bout ; trois couches. `courbe` = rayon de l'arc
# horizontal (centre en (0, 0, +courbe) local : la bande passe par l'origine, tangente à X local, et se replie vers
# l'arrière) ; 0 = droite. `crochet` : +1 bout +X, -1 bout -X, 0 aucun. Jamais entre 5 et 40 au-dessus du praticable.
BRUMES = [
    # sous l'île, devant la racine (y 150-200)
    {"id": "Brume_Ile_O", "x": -150.0, "y": 175.0, "z": -780.0, "yaw": 180, "longueur": 240, "hauteur": 8.0,
     "courbe": 0.0, "crochet": 1, "variante": 0},
    {"id": "Brume_Ile_E", "x": 150.0, "y": 200.0, "z": -800.0, "yaw": 180, "longueur": 220, "hauteur": 8.0,
     "courbe": 0.0, "crochet": -1, "variante": 1},
    {"id": "Brume_Ile_C", "x": 20.0, "y": 150.0, "z": -860.0, "yaw": 180, "longueur": 160, "hauteur": 6.0,
     "courbe": 0.0, "crochet": 1, "variante": 2},
    # derrière la couronne nord (y 60-120) : au-dessus du faîtage du sanctuaire, sous l'île
    {"id": "Brume_Nord_O", "x": -170.0, "y": 80.0, "z": -640.0, "yaw": 180, "longueur": 260, "hauteur": 7.0,
     "courbe": 0.0, "crochet": 1, "variante": 0},
    {"id": "Brume_Nord_E", "x": 170.0, "y": 100.0, "z": -620.0, "yaw": 180, "longueur": 240, "hauteur": 7.0,
     "courbe": 0.0, "crochet": -1, "variante": 1},
    {"id": "Brume_Nord_C", "x": 0.0, "y": 95.0, "z": -600.0, "yaw": 180, "longueur": 180, "hauteur": 5.0,
     "courbe": 0.0, "crochet": 1, "variante": 2},
] + [_brume_piece(i, y, v, c) for (i, y, v, c) in (
    # à la taille de quatre pièces hautes seulement (y 60-80, hauteur 10) : plus nombreuses, elles se lisaient
    # comme des barres de néon
    ("E-T80", 70.0, 1, -1), ("N-T-184", 70.0, 0, 1), ("N-T182", 60.0, 1, -1), ("Coin_NE", 80.0, 2, 1),
)]

# Lanternes volantes (STYLE § 4.B4) : groupes lâches (n lanternes dans un cylindre de rayon et de hauteur donnés,
# centré sur le point), y 60-220, toujours 45 au moins au-dessus du praticable, jamais devant le crâne
LANTERNES_VOLANTES = [
    {"id": "Lanternes_NE", "x": 140.0, "y": 190.0, "z": -600.0, "rayon": 45.0, "hauteur": 30.0, "n": 6, "graine": 1},
    {"id": "Lanternes_NO", "x": -150.0, "y": 170.0, "z": -650.0, "rayon": 40.0, "hauteur": 30.0, "n": 6, "graine": 2},
    {"id": "Lanternes_E", "x": 180.0, "y": 120.0, "z": -300.0, "rayon": 40.0, "hauteur": 25.0, "n": 6, "graine": 3},
    {"id": "Lanternes_O", "x": -200.0, "y": 150.0, "z": -420.0, "rayon": 40.0, "hauteur": 25.0, "n": 5, "graine": 4},
    {"id": "Lanternes_Centre_O", "x": -120.0, "y": 110.0, "z": -120.0, "rayon": 35.0, "hauteur": 20.0, "n": 5,
     "graine": 5},
    {"id": "Lanternes_Centre_E", "x": 130.0, "y": 140.0, "z": 60.0, "rayon": 35.0, "hauteur": 20.0, "n": 4,
     "graine": 6},
]

# Guirlandes de lampions (STYLE § 4.B6, remplacent les tubes de verre) : chaînettes entre deux pièces du rang 2, à y
# au-dessus du sol de la couronne (bouts cachés dans le corps des pièces, voir carte.py : rayon d'âme « ame » du
# résultat de l'asset, sinon 0,35 × diamètre), flèche = 8-12 % de la portée ; ou entre deux points monde.
GUIRLANDES = [
    {"id": "Guirlande_E1", "de": "E-T-320", "vers": "E-T-240", "y": 70.0, "fleche": 0.10},
    {"id": "Guirlande_E2", "de": "E-T-240", "vers": "E-T-160", "y": 58.0, "fleche": 0.10},
    {"id": "Guirlande_E3", "de": "E-T80", "vers": "E-T160", "y": 66.0, "fleche": 0.09},
    {"id": "Guirlande_E4", "de": "E-T160", "vers": "E-T240", "y": 75.0, "fleche": 0.11},
    {"id": "Guirlande_S1", "de": "S-T80", "vers": "S-T160", "y": 60.0, "fleche": 0.10},
    {"id": "Guirlande_O1", "de": "O-T80", "vers": "O-T160", "y": 62.0, "fleche": 0.10},
    # esplanade : du kasagi du grand torii (bouts dans la poutre, y 40,2-43,2) au faîtage du sanctuaire du fond
    # (honden : faîtage y 59,5-61,1 en z -542) ; elle passe 6 au-dessus du faîtage de la salle de culte ; flèche
    # faible : 40 au plus bas
    {"id": "Guirlande_Esplanade", "de": (0.0, 41.7, -414.0), "vers": (0.0, 60.3, -542.0), "fleche": 0.045},
]


def _couronne_lointaine() -> list[dict]:
    """Couronne de falaises lointaines (STYLE § 4.B5, remplace la skyline C07) au-delà du mur de fond : mesas
    (forme 0) et pics à gradins (forme 1), 60-170 de haut, deux rangs (teinte 0 = lointain_1 devant, 1 = lointain_2
    derrière), neige sur le tiers le plus haut, 1-2 filets de cascade (Neon n_cascade_lune) par mesa du premier rang ;
    plus un cône enneigé (forme 2) loin au sud-ouest. Au nord, jamais derrière l'île vue de l'apparition (|x| ≥ 360).
    Coordonnées monde (pose à l'origine) : x, z (centre), h, largeur, profondeur, forme, teinte, neige, cascades."""
    import random
    rng = random.Random(1863)
    out = []

    def massif(x, z, h, larg, prof, rang):
        forme = rng.randrange(2)
        out.append({"x": round(x, 1), "z": round(z, 1), "h": round(h), "largeur": round(larg),
                    "profondeur": round(prof), "forme": forme, "teinte": rang, "neige": False,
                    "cascades": (1 + rng.randrange(2)) if (forme == 0 and rang == 0) else 0})
    for sx in (-1, 1):
        for z in range(-520, 460, 160):                      # est / ouest, premier rang
            massif(sx * rng.uniform(420, 500), z + rng.uniform(-30, 30), rng.uniform(60, 120),
                   rng.uniform(80, 140), rng.uniform(50, 80), 0)
        for z in range(-460, 520, 220):                      # est / ouest, second rang
            massif(sx * rng.uniform(600, 700), z + rng.uniform(-40, 40), rng.uniform(110, 170),
                   rng.uniform(120, 200), rng.uniform(70, 110), 1)
        massif(sx * rng.uniform(380, 430), -rng.uniform(640, 700), rng.uniform(90, 130), 120, 70, 0)   # nord
        massif(sx * rng.uniform(540, 600), -rng.uniform(780, 840), rng.uniform(130, 170), 180, 90, 1)
    for x in (-300.0, 0.0, 300.0):                           # sud, premier rang
        massif(x + rng.uniform(-40, 40), rng.uniform(560, 620), rng.uniform(60, 110), rng.uniform(120, 180), 70, 0)
    for x in (-450.0, -150.0, 150.0, 450.0):                 # sud, second rang
        massif(x + rng.uniform(-40, 40), rng.uniform(760, 860), rng.uniform(110, 160), rng.uniform(160, 220), 90, 1)
    for m in sorted(out, key=lambda m: -m["h"])[: len(out) // 3]:
        m["neige"] = True
    out.append({"x": -1300.0, "z": 1500.0, "h": 380, "largeur": 900, "profondeur": 900, "forme": 2, "teinte": 1,
                "neige": True, "cascades": 0})
    return out


COURONNE_LOINTAINE = _couronne_lointaine()

# Index du ciel (tout ce que posent carte.ciel() et les assets de assets/ciel.py et assets/onigashima.py)
CIEL = {"onigashima": ONIGASHIMA, "nuages": NUAGES, "brumes": BRUMES, "lanternes_volantes": LANTERNES_VOLANTES,
        "guirlandes": GUIRLANDES, "couronne_lointaine": COURONNE_LOINTAINE, "lune": LUNE}

# Esplanade nord (STYLE § 4.E) : le sanctuaire est au rang 1 du fond (RANG1["fond"]) ; ici, ce qui se pose sur
# l'esplanade elle-même (z -402 → -490, |x| < 140) : allée de dalles sur l'axe et cour de gravier (sol : carte.py),
# grand torii, 4 lanternes de pierre, komainu, étang au pont rouge et à la fontaine (ouest), arbres (est) — voir
# MOBILIER (identifiants *_Esplanade, Grand_Torii, Etang_Esplanade).
ESPLANADE = {
    "allee": {"x0": -6.0, "x1": 6.0, "z0": -ESPLANADE_Z, "z1": -ALIGNEMENT_Z_NORD, "couleur": "dalle"},
    "cour": {"x0": -40.0, "x1": 40.0, "z0": -ESPLANADE_Z, "z1": -(ALIGNEMENT_Z_NORD + 30.0), "couleur": "gravier"},
    "etang": {"x": -84.0, "z": -446.0, "largeur": 88.0, "profondeur": 60.0, "yaw": 0},
    "torii": {"x": 0.0, "z": -(ALIGNEMENT_Z_NORD + 12.0), "hauteur": 46.0, "ecart": 26.0},
}

# =====================================================================================================
# 7. Mobilier (listes de poses : id, fonction « module.fonction », variante, x, y, z, yaw, params ; « prov » =
#    bloc provisoire de carte.poser si la fonction manque). Positions d'Egghead gardées, objets japonais.
# =====================================================================================================


def _proche_passage(cote, s, marge=10.0) -> bool:
    return any(p["cote"] == cote and abs(p["s"] - s) < PASSAGE_LARGEUR / 2 + marge for p in PASSAGES_PIETONS)


def _mobilier() -> list[dict]:
    m = []

    def pose(ident, fonction, x, z, yaw, variante=0, y=0.0, prov=None, **params):
        d = {"id": ident, "fonction": fonction, "variante": variante, "x": round(x, 2), "y": y,
             "z": round(z, 2), "yaw": round(yaw % 360, 2), "params": params}
        if prov is not None:
            d["prov"] = prov
        m.append(d)

    yt, yc = NIVEAU_TROTTOIR, NIVEAU_COURONNE
    # 1. Trottoir intérieur : lanternes de pierre (tōrō) tous les 64, côté route, tournées vers la pelouse ; toutes
    #    portent une PointLight (lumiere=True, portée 26, luminosité 1,2 : flaques chaudes aux pieds du joueur ; 64
    #    d'écart, jamais deux allumées à moins de 12) ; lanternes de neige (yukimi, variante 1) le long du nord
    k = 0
    for cote, signe in (("est", 1), ("ouest", -1)):
        for s in range(-320, 300, 64):
            if _proche_passage(cote, s):
                continue
            k += 1
            pose(f"Toro_Int_{k:02d}", "mobilier.toro", signe * (TROTTOIR_INT_X - 4), s, 90 if signe > 0 else 270,
                 variante=0, y=yt, lumiere=True, portee=26.0, luminosite=1.2)
    for zt, yaw in ((TROTTOIR_INT_Z_SUD - 4, 0), (-(TROTTOIR_INT_Z_NORD - 4), 180)):
        for i in range(7):
            k += 1
            pose(f"Toro_Int_{k:02d}", "mobilier.toro", -192 + 64 * i, zt, yaw, variante=1 if zt < 0 else 0, y=yt,
                 lumiere=True, portee=26.0, luminosite=1.2)
    # 2. Trottoir extérieur : lanternes sur poteau (n_doree), côté route, tous les 64, sans PointLight
    k = 0
    for cote, signe in (("est", 1), ("ouest", -1)):
        for s in range(-384, 360, 64):
            if _proche_passage(cote, s):
                continue
            k += 1
            pose(f"Lanterne_Ext_{k:02d}", "mobilier.lanterne_poteau", signe * (ROUTE_X + 2.5), s,
                 270 if signe > 0 else 90, variante=0, y=yt)
    for zt, yaw in ((ROUTE_Z_SUD + 2.5, 180), (-(ROUTE_Z_NORD + 2.5), 0)):
        for i in range(8):
            k += 1
            pose(f"Lanterne_Ext_{k:02d}", "mobilier.lanterne_poteau", -224 + 64 * i, zt, yaw, variante=0, y=yt)
    # 3. Marges de la pelouse (places des arbres de la référence) : bouts de rangées, cerisiers à l'est, pins enneigés
    #    à l'ouest ; au droit des écarts, un petit arbre (prunier à l'est, érable à l'ouest), couronne ≤ 4 (|x| ≥ 194)
    k = 0
    for signe in (1, -1):
        for z in tuple(ECARTS_RANGEES_Z) + (PELOUSE_Z_SUD - 5.0, -(PELOUSE_Z_NORD - 6.0)):
            k += 1
            petit = z in ECARTS_RANGEES_Z
            x = signe * (198.0 if petit else 199.0)
            if petit and signe > 0:
                pose(f"Arbre_Marge_{k:02d}", "nature.prunier", x, z, _yaw_vers(x, z, 0, 0), variante=k % 2,
                     hauteur=10, rayon=4)
            elif petit:
                pose(f"Arbre_Marge_{k:02d}", "nature.erable", x, z, _yaw_vers(x, z, 0, 0), variante=k % 2,
                     hauteur=11, rayon=4)
            elif signe > 0:
                pose(f"Arbre_Marge_{k:02d}", "nature.sakura", x, z, _yaw_vers(x, z, 0, 0), variante=k % 3,
                     hauteur=22, rayon=10)
            else:
                pose(f"Arbre_Marge_{k:02d}", "nature.pin", x, z, _yaw_vers(x, z, 0, 0), variante=k % 3,
                     hauteur=24, rayon=10, neige=True)
    # 4. Écarts entre rangées : un arbre (|x| ≈ 170) et un poteau à lampion au bout extérieur (|x| = 186)
    k = 0
    for signe in (1, -1):
        for z, x in zip(ECARTS_RANGEES_Z, (168.0, 172.0, 168.0)):
            k += 1
            if signe > 0:
                pose(f"Arbre_Ecart_{k:02d}", "nature.sakura", signe * x, z, _yaw_vers(signe * x, z, 0, z),
                     variante=k % 3, hauteur=12, rayon=5)
            else:
                pose(f"Arbre_Ecart_{k:02d}", "nature.pin", signe * x, z, _yaw_vers(signe * x, z, 0, z),
                     variante=k % 3, hauteur=13, rayon=5, neige=True)
    k = 0
    for signe in (1, -1):
        for z in ECARTS_RANGEES_Z:
            k += 1
            pose(f"Chochin_Ecart_{k:02d}", "mobilier.poteau_chochin", signe * 186, z + 15,
                 _yaw_vers(signe * 186, z + 15, signe * 186, z), variante=0)
    # 5. Angles du trottoir intérieur : un grand arbre par angle (cerisier au sud, pin enneigé au nord), 24-26 de
    #    haut : l'hiver de Wano et les cerisiers se lisent de loin
    for i, (sx, sz) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        x, z = sx * (PELOUSE_X + 6), (PELOUSE_Z_SUD + 6 if sz > 0 else -(PELOUSE_Z_NORD + 6))
        if sz > 0:
            pose(f"Arbre_Angle_{i + 1}", "nature.sakura", x, z, _yaw_vers(x, z, 0, 0), variante=i % 3, y=yt,
                 hauteur=24, rayon=11)
        elif sx < 0:      # angle NO : le coin hanté descend jusqu'à la pelouse (arbre mort)
            pose("Arbre_Mort_NO_2", "nature.arbre_mort", x, z, _yaw_vers(x, z, 0, 0), variante=1, y=yt, hauteur=15)
        else:
            pose(f"Arbre_Angle_{i + 1}", "nature.pin", x, z, _yaw_vers(x, z, 0, 0), variante=i % 3, y=yt,
                 hauteur=26, rayon=10, neige=True)
    # 6. Dans le U : deux lanternes de neige au nord du podium ; bancs à ombrelle rouge
    for i, x in enumerate((-30, 30)):      # allumées : flaques chaudes entre le podium et le torii du centre
        pose(f"Yukimi_U_{i + 1}", "mobilier.toro", x, -20, 180, variante=1, echelle=1.4, lumiere=True)
    for i, (x, z, yaw) in enumerate(((-30, 180, 90), (30, 180, 270), (-30, 80, 90), (30, 80, 270))):
        pose(f"Banc_U_{i + 1}", "mobilier.banc_parasol", x, z, yaw, variante=0)
    # 7. Bancs du trottoir intérieur (sans ombrelle), face à la pelouse, au droit du centre de chaque rangée
    k = 0
    for signe in (1, -1):
        for z in RANGEES_Z.values():
            k += 1
            pose(f"Banc_Int_{k:02d}", "mobilier.banc_parasol", signe * (PELOUSE_X + 3), z, 90 if signe > 0 else 270,
                 variante=1, y=yt)
    # 8. Trottoir extérieur : bambous en bac contre un connecteur sur quatre ; banc à ombrelle (et tonneaux un sur
    #    deux) devant les machiya-boutiques larges (assise tournée vers la rue)
    k = 0
    for e in CEINTURE:
        if e["fonction"] != "connecteur" or e["largeur"] != 8:
            continue
        if int(e["id"].split("-")[-1]) % 4 != 1:
            continue
        x, z, yaw = cote_vers_monde(e["cote"], e["s"], -4.0)
        k += 1
        pose(f"Bambou_Ext_{k:02d}", "nature.bambou", x, z, yaw, variante=k % 3, y=yt, largeur=10, profondeur=5,
             hauteur=14)
    k = 0
    for e in CEINTURE:
        if e["fonction"] != "machiya" or e["variante"] != 0 or e["largeur"] < 26:
            continue
        k += 1
        x, z, yaw = cote_vers_monde(e["cote"], e["s"] - 8, -4.5)
        pose(f"Banc_Ext_{k:02d}", "mobilier.banc_parasol", x, z, yaw, variante=0, y=yt)
        if k % 2:
            x, z, yaw = cote_vers_monde(e["cote"], e["s"] + 10, -2.5)
            pose(f"Tonneaux_Ext_{k:02d}", "mobilier.tonneaux", x, z, yaw, variante=k % 3, y=yt, n=3)
    # 9. Passages piétons : un poteau à lampion de chaque côté (à la place des feux et des potelets)
    k = 0
    for p in PASSAGES_PIETONS:
        signe = 1 if p["cote"] == "est" else -1
        for (xa, ds) in ((TROTTOIR_INT_X - 2.5, -(PASSAGE_LARGEUR / 2 + 3.5)),
                         (ROUTE_X + 2.5, PASSAGE_LARGEUR / 2 + 3.5)):
            k += 1
            pose(f"Chochin_Passage_{k:02d}", "mobilier.poteau_chochin", signe * xa, p["s"] + ds,
                 270 if (signe > 0) == (xa < ROUTE_X) else 90, variante=1, y=yt)
    # 10. Carrés d'angle du trottoir extérieur (17 × 17 entre la bordure de la route et les façades, au pied des
    #     pièces d'angle) : un arbre au carrefour (NE pin, SE cerisier, SO pin) ; coin NO hanté : tombes, sotoba, feux
    #     follets, lys rouges (mobilier.cimetiere) et un arbre mort, visibles de la rue (les cours d'angle derrière les
    #     murs dobei ne se voient pas de la carte) ; le second arbre mort remplace le pin de l'angle NO de la pelouse
    for i, (cle, (cx, cz, yaw)) in enumerate(COINS_CENTRES.items()):
        sx, sz = (1 if cx > 0 else -1), (1 if cz > 0 else -1)
        az = ALIGNEMENT_Z_SUD if sz > 0 else ALIGNEMENT_Z_NORD
        x, z = sx * (ALIGNEMENT_X - 8.0), sz * (az - 8.0)          # centre du carré d'angle des planches
        if cle == "no":
            pose("Cimetiere_NO", "mobilier.cimetiere", x, z, yaw, variante=0, y=yt, largeur=12, profondeur=8)
            pose("Arbre_Mort_NO_1", "nature.arbre_mort", x - 5.5, z + 6.5, yaw, variante=0, y=yt, hauteur=14)
        elif cle == "se":
            pose(f"Arbre_Coin_{cle.upper()}", "nature.sakura", x, z, yaw, variante=i % 3, y=yt, hauteur=22, rayon=8)
        else:             # NE : un peu au nord-ouest du centre, hors du banc de la première boutique de l'est
            dx, dz = (-1.5, -2.5) if cle == "ne" else (sx * 0.5, sz * 0.5)
            pose(f"Arbre_Coin_{cle.upper()}", "nature.pin", x + dx, z + dz, yaw, variante=i % 3, y=yt,
                 hauteur=24, rayon=7, neige=True)
    # 11. Gardiens : renards sur piédestal aux quatre angles de la pelouse (trottoir intérieur), komainu de part et
    #     d'autre du torii du centre
    for i, (x, z) in enumerate(((211, 270), (-211, 270), (211, -300), (-211, -300))):
        pose(f"Renard_{i + 1}", "mobilier.renard", x, z, 90 if x > 0 else 270, variante=i % 2, y=yt)
    for i, sx in enumerate((-1, 1)):
        pose(f"Komainu_Portail_{i + 1}", "mobilier.komainu", sx * 14.0, -100.0, 180, variante=i)
    # 12. Tonneaux de saké près du stand (à la place des panneaux du centre)
    for i, (x, z, yaw) in enumerate(((-30, 266, 0), (33, 222, 0))):
        pose(f"Tonneaux_Centre_{i + 1}", "mobilier.tonneaux", x, z, yaw, variante=i, n=4)
    # 13. Petites lanternes de sol (oki-dōrō, variante 2) en bordure intérieure du U, sans PointLight
    k = 0
    for z in (-130, -70, 200):
        for signe in (1, -1):
            k += 1
            pose(f"Lanterne_Sol_{k:02d}", "mobilier.toro", signe * 37, z, 90 if signe > 0 else 270, variante=2)
    # 14. Garde-corps laqués rouge aux quatre angles du trottoir intérieur, le long de la bordure
    k = 0
    for sx, sz in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        k += 1
        pz = PELOUSE_Z_SUD if sz > 0 else PELOUSE_Z_NORD
        tz = TROTTOIR_INT_Z_SUD if sz > 0 else TROTTOIR_INT_Z_NORD
        pose(f"Cloture_{k}a", "mobilier.cloture", sx * (TROTTOIR_INT_X - 1.8), sz * (pz - 9), 90, variante=1, y=yt,
             longueur=16)
        pose(f"Cloture_{k}b", "mobilier.cloture", sx * (PELOUSE_X - 9), sz * (tz - 1.8), 0, variante=1, y=yt,
             longueur=16)
    # 15. Bande arrière des parcelles (±198 ; ±88) : bambous étroits (ils ne débordent pas sur les parcelles)
    k = 0
    for sz in (1, -1):
        for signe in (1, -1):
            k += 1
            x, z = signe * 198.0, sz * 88.0
            pose(f"Bambou_Arriere_{k}", "nature.bambou", x, z, _yaw_vers(x, z, 0, z), variante=k % 3, largeur=6,
                 profondeur=4, hauteur=16)
    # 16. Esplanade nord (STYLE § 4.E) : grand torii (centre.portail variante 1 : shimenawa et zigzags de papier
    #     vierges), 4 lanternes de pierre (les 2 près du sanctuaire allumées), komainu au pied des marches, étang au
    #     pont rouge et à la fontaine (ouest), cerisiers, pruniers et un pin (est)
    T, E = ESPLANADE["torii"], ESPLANADE["etang"]
    pose("Grand_Torii", "centre.portail", T["x"], T["z"], 180, variante=1, y=yc, prov=("rect", 34, 4, 46, 0),
         hauteur=T["hauteur"], ecart=T["ecart"], lumiere=False)
    for i, (x, z, lum) in enumerate(((-16, -438, False), (16, -438, False), (-16, -470, True), (16, -470, True))):
        pose(f"Toro_Esplanade_{i + 1}", "mobilier.toro", x, z, 270 if x < 0 else 90, variante=0, y=yc,
             echelle=1.3, lumiere=lum)
    for i, sx in enumerate((-1, 1)):
        pose(f"Komainu_Esplanade_{i + 1}", "mobilier.komainu", sx * 18.0, -484.0, 180, variante=i, y=yc,
             echelle=1.4)
    pose("Etang_Esplanade", "falaises.etang_pont", E["x"], E["z"], E["yaw"], variante=0, y=yc,
         prov=("rect", E["largeur"], E["profondeur"], 0.3, 0), largeur=E["largeur"], profondeur=E["profondeur"])
    for i, (f, x, z, v, p) in enumerate((("nature.sakura", 52.0, -428.0, 0, {"hauteur": 26, "rayon": 12}),
                                          ("nature.prunier", 84.0, -462.0, 1, {"hauteur": 14, "rayon": 6}),
                                          ("nature.sakura", 116.0, -432.0, 2, {"hauteur": 24, "rayon": 11}),
                                          ("nature.prunier", 40.0, -474.0, 0, {"hauteur": 12, "rayon": 5}),
                                          ("nature.pin", 124.0, -476.0, 1, {"hauteur": 26, "rayon": 10, "neige": True}),
                                          ("nature.rocher", 66.0, -478.0, 0, {"largeur": 6, "hauteur": 4}))):
        pose(f"Arbre_Esplanade_{i + 1}" if f != "nature.rocher" else "Rocher_Esplanade", f, x, z, 180, variante=v,
             y=yc, **p)
    return m


MOBILIER = _mobilier()

# =====================================================================================================
# 8. Repères invisibles du jeu (dossier Reperes)
# =====================================================================================================


REPERE_ZONE_HAUT = 8.0      # hauteur des repères de zone (le bas reste au sol) : la racine du joueur (y ≈ 3) y entre
YAW_PARCELLE = {"E": 90, "W": 270}   # avant (-Z local) des repères Parcelle_* et Entree_* : vers le tapis


def _reperes() -> list[dict]:
    """Repères. Convention : l'avant (-Z local, LookVector) d'un repère Parcelle_X ou Entree_X regarde le tapis
    (côté E : yaw 90, côté W : yaw 270) ; leur taille locale est (profondeur le long de Z monde, hauteur, largeur en
    X monde) : Parcelle (102, 8, 110), Entree (102, 8, 16). Base posée par
    base:PivotTo(Reperes.Parcelle_X.CFrame * CFrame.new(0, -4, 0)) (CFrame au centre de la boîte, 4 au-dessus du
    sol) pour un modèle dont l'entrée regarde -Z et dont le pivot est au sol."""
    hz = REPERE_ZONE_HAUT
    r = [{"nom": "Spawn", "centre": (SPAWN["x"], 0.0, SPAWN["z"]), "taille": (8, 1, 8), "yaw": SPAWN["yaw"]}]
    for p in PARCELLES:
        r.append({"nom": f"Parcelle_{p['id']}", "centre": (p["x"], 0.0, p["z"]),
                  "taille": (PARCELLE_PROFONDEUR, hz, PARCELLE_LARGEUR), "yaw": YAW_PARCELLE[p["cote"]]})
    for p in PARCELLES:
        e = p["escalier"]
        r.append({"nom": f"Entree_{p['id']}", "centre": ((e["x0"] + e["x1"]) / 2, 0.0, p["z"]),
                  "taille": (ESCALIER_LONGUEUR, hz, e["x1"] - e["x0"]), "yaw": YAW_PARCELLE[p["cote"]]})
    # zones de tête (16 × 8 du juge, réduites à la bande) : apparition à l'ouest (regard vers le sud, sens du flux),
    # disparition à l'est (les objets y arrivent en remontant vers le nord)
    ht = 2 * abs(TAPIS_Z_APPARITION - TAPIS_Z_TETE)
    r.append({"nom": "Tapis_Debut", "centre": (TAPIS_AXE[0][0], TAPIS_DESSUS, TAPIS_Z_APPARITION),
              "taille": (TAPIS_BANDE, hz, ht), "yaw": 180})
    r.append({"nom": "Tapis_Fin", "centre": (TAPIS_AXE[-1][0], TAPIS_DESSUS, TAPIS_Z_APPARITION),
              "taille": (TAPIS_BANDE, hz, ht), "yaw": 0})
    for i, (x, z) in enumerate(TAPIS_AXE):
        r.append({"nom": f"Tapis_{i + 1:02d}", "centre": (x, TAPIS_DESSUS, z), "taille": (2, 1, 2), "yaw": 0})
    for nom in ("Vente", "Machine", "Monument", "Vitrine", "Quetes"):
        c = CENTRE[nom]
        r.append({"nom": nom, "centre": (c["x"], 0.0, c["z"]), "taille": (c["emprise"][0], 1, c["emprise"][1]),
                  "yaw": c["yaw"]})
    r.append({"nom": "ZoneVente", "centre": (ZONE_VENTE["x"], 0.0, ZONE_VENTE["z"] - ZONE_VENTE["rayon"] / 2),
              "taille": (2 * ZONE_VENTE["rayon"], hz, ZONE_VENTE["rayon"]), "yaw": 0})
    # un point d'apparition par parcelle (juge), regard vers la parcelle
    for a in APPARITIONS_PARCELLES:
        r.append({"nom": f"Apparition_{a['id']}", "centre": (a["x"], 0.0, a["z"]), "taille": (6, 1, 6),
                  "yaw": a["yaw"]})
    return r


REPERES = _reperes()

# =====================================================================================================
# 9. Vues de rendu (caméra, cible, champ vertical en degrés) ; résolutions conseillées dans SPECS.md
# =====================================================================================================
VUES = {
    # les deux captures de l'utilisateur, à reproduire exactement (2000 × 1077 et 2000 × 1050, ou moitié) : ne
    # jamais les déplacer
    "capture1": ((2.03, 66.1, 319.0), (-2.06, 18.23, 231.29), 70.6),
    "capture2": ((156.2, 52.7, 361.3), (112.97, 16.7, 278.62), 69.3),
    # le joueur à l'apparition, caméra Roblox par défaut (12,5 derrière, regard vers le nord) : les yeux de l'île
    # juste sous le haut du cadre (20,6° pour un haut à 23,7°)
    "joueur": ((0.0, 8.0, 217.5), (0.0, 5.5, 205.0), 70.0),
    # l'île entière vue de l'apparition : lune en haut à gauche derrière la corne ouest, tours de la fenêtre en bas
    "ciel": ((0.0, 8.0, 217.5), (0.0, 420.0, -1000.0), 58.0),
    # l'île de près depuis l'esplanade : yeux, dents, lueur de la bouche, rubans, lanternes de la racine
    "onigashima": ((0.0, 30.0, -250.0), (0.0, 440.0, -1000.0), 50.0),
    # rues et couronne
    # depuis la voie intérieure de la route est, dans le sens de la circulation : rangées de lanternes, poteaux sur
    # les planches, guirlandes au-dessus de 45, le donjon du coin NE au bout de la rue
    "rue": ((228.0, 8.0, 205.0), (236.0, 32.0, -40.0), 66.0),
    # le donjon du coin NE, ses rangées de fenêtres et la brume à sa taille ; l'île au bord gauche
    "coin": ((140.0, 18.0, -225.0), (311.0, 120.0, -442.0), 66.0),
    # pendant de capture1 vers le sud : la ville-château (donjons, pagodes, grande porte), le côté le plus chaud
    "nord": ((0.0, 66.1, -354.0), (0.0, 18.23, -266.3), 70.6),
    # l'esplanade : torii, étang, pont, sanctuaire, et le crâne juste au-dessus (la vue proche la plus effrayante)
    "esplanade": ((-40.0, 9.0, -318.0), (0.0, 150.0, -620.0), 70.0),
    "centre": ((32.0, 34.0, 292.0), (-4.0, 6.0, 170.0), 60.0),
    # vues d'ensemble : la couronne illuminée dans la couronne de falaises, l'île et ses rubans au nord
    "aerienne_sud": ((595.0, 978.0, 980.0), (0.0, 130.0, -300.0), 52.0),
    # (caméra au-dessus de la couronne lointaine, pas au milieu : ses mesas restent au bas du cadre)
    "aerienne": ((-640.0, 820.0, 1000.0), (0.0, 140.0, -380.0), 52.0),
    # dessus quasi orthographique de la carte seule, esplanade et couronne du fond comprises (z -572 → 447 ; le haut
    # de l'image = nord) ; rendre en 1200 × 1500 (plan.RESOLUTIONS)
    "plan_carte": ((0.0, 4500.0, -62.5), (0.0, 0.0, -62.55), 13.4),
}
RESOLUTIONS = {"capture1": (2000, 1077), "capture2": (2000, 1050), "plan_carte": (1200, 1500)}
# Ambiance par défaut de cette carte : « nuit » (ciel indigo, lune du moteur, brume violette, lanternes) ; rendu.py
# et apercu.py la prennent sauf option --ambiance ; carte.meta() la transmet à roblox_export.luau (place de démo).
AMBIANCE = "nuit"

# =====================================================================================================
# 10. Budgets (pièces, Neon, transparentes, lumières) — plafonds par module et par appel ; carte entière ≤ 24 000 /
#     1 500 / 400 / 160 lumières (STYLE § 4.H et § 3.4 ; but ≈ 21 000 pièces réelles)
# =====================================================================================================
BUDGET_CARTE = {"pieces": 24000, "neon": 1500, "transparentes": 400, "cible": 21000}
# Lumières : pièces qui portent une PointLight (champ `lumiere` du kit) dans toute la carte ; carte.py --stats les
# compte (« lumieres ») et signale un dépassement dans « hors_budget ».
BUDGET_LUMIERES = 160
BUDGETS = {
    # module: (pièces, Neon, transparentes) — totaux de tout ce que le module pose sur la carte (somme 22 100)
    "carte": (2800, 20, 60),           # sol, routes, trottoirs, bordures, marquages, mur de fond, limites, repères
    "onigashima": (900, 180, 6),       # l'île (une pose)
    "ciel": (1200, 300, 60),           # nuages, brumes, lanternes volantes, couronne lointaine, guirlandes
    "falaises": (2800, 110, 20),       # pitons (socles), amas rocheux, repères katana et ombrelle, étang de l'esplanade
    "edifices": (5400, 270, 20),       # pagodes, donjons, tours de guet, temples sur pilotis, sanctuaire, tours de baie
    "maisons": (4600, 330, 10),        # front de rue (rang 1) et grande porte du sud
    "tapis+centre": (1400, 110, 12),   # tapis, pièces du centre, grand torii de l'esplanade
    "nature": (1300, 10, 10),          # arbres, bambous, rochers
    "mobilier": (1700, 120, 20),       # lanternes, bancs, tonneaux, clôtures, gardiens, coin hanté
}
# Lumières par module (plafonds ; total 152, 8 de marge sous BUDGET_LUMIERES : les 32 tōrō du trottoir intérieur et
# le torii du portail sont tous allumés)
BUDGET_LUMIERES_MODULE = {"carte": 0, "onigashima": 5, "ciel": 0, "falaises": 28, "edifices": 20, "maisons": 48,
                          "tapis+centre": 11, "nature": 0, "mobilier": 40}
# Plafond par appel (pièces, Neon, transparentes) : nombre, ou formule en L (largeur ou longueur) et n ; un dict
# donne un plafond par variante ; params « coin » = True : × 1,3 (pièces et Neon).
BUDGET_FONCTION = {
    "onigashima.ile_onigashima": (900, 180, 6),
    "ciel.nuage_volute": (40, 6, 0),
    "ciel.bande_brume": (16, 16, 0),
    "ciel.lanternes_volantes": ("3 n", "n", 0),
    "ciel.couronne_lointaine": (300, 30, 0),
    "ciel.guirlande": (32, 14, 0),
    "falaises.piton": (70, 4, 2),
    "falaises.amas_rochers": (190, 8, 4),
    "falaises.repere_katana": (260, 14, 2),
    "falaises.repere_parasol": (260, 18, 2),
    "falaises.etang_pont": (170, 12, 6),
    "edifices.pagode": {0: (140, 8, 0), 1: (170, 10, 0), 2: (100, 6, 0), 3: (150, 8, 1)},
    "edifices.donjon": (210, 18, 0),
    "edifices.yagura": {0: (130, 8, 0), 1: (90, 5, 0)},
    "edifices.temple_pilotis": (170, 10, 0),
    "edifices.sanctuaire": (260, 24, 4),
    "maisons.machiya": ("30 + L", 9, 0),
    "maisons.kura": (40, 0, 0),
    "maisons.auberge": (85, 10, 0),
    "maisons.connecteur": ("10 + 0.5 L", 1, 0),
    "maisons.passage_sanctuaire": ("20 + 0.5 L", 3, 0),
    "maisons.romon": (280, 16, 0),
    "tapis.tapis": (520, 40, 0),
    "centre.stand_vente": (100, 8, 0),
    "centre.machine": (50, 2, 0),
    "centre.monument": (110, 6, 0),
    "centre.panneau_quetes": (27, 0, 0),
    "centre.podium": (70, 8, 0),
    "centre.apparition": (40, 4, 0),
    "centre.portail": {0: (32, 4, 0), 1: (40, 2, 0)},
    "centre.kiosque": (60, 4, 0),
    "nature.sakura": (20, 0, 0),
    "nature.pin": (25, 0, 0),
    "nature.prunier": (30, 0, 0),
    "nature.erable": (14, 0, 0),
    "nature.bambou": (20, 0, 0),
    "nature.arbre_mort": (14, 0, 0),
    "nature.rocher": (10, 0, 0),
    "mobilier.toro": (12, 1, 0),
    "mobilier.lanterne_poteau": (6, 1, 0),
    "mobilier.poteau_chochin": (8, 2, 0),
    "mobilier.banc_parasol": (22, 0, 0),
    "mobilier.tonneaux": ("2 + 3 n", 0, 0),
    "mobilier.cloture": ("2 + 0.75 L", 0, 0),
    "mobilier.komainu": (18, 0, 0),
    "mobilier.renard": (18, 1, 0),
    "mobilier.cimetiere": (70, 6, 0),
}
# Lumières (PointLight) au plus par appel ; « coin » : +1 ; un paramètre lumiere=False doit donner 0
LUMIERES_FONCTION = {
    "onigashima.ile_onigashima": 5,
    "falaises.piton": 1, "falaises.amas_rochers": 1, "falaises.repere_katana": 2, "falaises.repere_parasol": 2,
    "falaises.etang_pont": 1,
    "edifices.pagode": 0, "edifices.donjon": 1, "edifices.yagura": {0: 1, 1: 0}, "edifices.temple_pilotis": 0,
    "edifices.sanctuaire": 1,
    "maisons.machiya": 1, "maisons.kura": 0, "maisons.auberge": 1, "maisons.connecteur": 0,
    "maisons.passage_sanctuaire": 1, "maisons.romon": 2,
    "centre.stand_vente": 2, "centre.machine": 1, "centre.monument": 1, "centre.apparition": 1,
    "centre.portail": {0: 4, 1: 2},
    "centre.kiosque": 1,
    "mobilier.toro": 1, "mobilier.cimetiere": 1,
}


def _formule(v, p: dict) -> float:
    """Plafond numérique : nombre, ou formule « a + b L » / « a n » (L = largeur ou longueur, n = nombre)."""
    if not isinstance(v, str):
        return float(v)
    var = {"L": float(p.get("largeur", p.get("longueur", 8.0))), "n": float(p.get("n", 7))}
    total = 0.0
    for terme in v.split("+"):
        mots = terme.split()
        if len(mots) == 1:
            total += var[mots[0]] if mots[0] in var else float(mots[0])
        else:
            total += float(mots[0]) * var[mots[1]]
    return total


def budget_appel(fonction: str, params: dict | None = None, variante: int = 0) -> tuple[float, float, float]:
    """Plafond (pièces, Neon, transparentes) d'un appel, formules résolues avec ses paramètres."""
    p = params or {}
    b = BUDGET_FONCTION[fonction]
    if isinstance(b, dict):
        b = b[variante % len(b)]
    pieces, neon, transp = (_formule(x, p) for x in b)
    if p.get("coin"):
        pieces, neon = pieces * 1.3, neon * 1.3
    return (pieces, neon, transp)


def lumieres_appel(fonction: str, params: dict | None = None, variante: int = 0) -> int:
    """Plafond de lumières (PointLight) d'un appel."""
    p = params or {}
    v = LUMIERES_FONCTION.get(fonction, 0)
    if isinstance(v, dict):
        v = v[variante % len(v)]
    if p.get("lumiere") is False:
        return 0
    return int(v) + (1 if p.get("coin") else 0)

# =====================================================================================================
# 11. Outils de géométrie (sans bpy)
# =====================================================================================================


def longueur_polyligne(pts) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def point_sur_polyligne(pts, s: float):
    """Point à l'abscisse curviligne s (x, z) et direction unitaire (dx, dz) de la polyligne pts [(x, z), …]."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        L = math.dist(a, b)
        if s <= L or i == len(pts) - 2:
            t = max(0.0, min(1.0, s / L if L else 0.0))
            return ((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])),
                    ((b[0] - a[0]) / L, (b[1] - a[1]) / L))
        s -= L
    raise ValueError("polyligne vide")


def echantillonner(pts, pas: float, debut: float = 0.0, fin_marge: float = 0.0):
    """Points réguliers le long de pts : liste de ((x, z), (dx, dz), s)."""
    out, L, s = [], longueur_polyligne(pts), debut
    while s <= L - fin_marge + 1e-9:
        p, d = point_sur_polyligne(pts, s)
        out.append((p, d, s))
        s += pas
    return out


def yaw_direction(dx: float, dz: float) -> float:
    """yaw qui fait regarder l'avant (-Z local) d'un asset dans la direction (dx, dz)."""
    return math.degrees(math.atan2(-dx, -dz)) % 360


def dans_rect(x, z, x0, x1, z0, z1, marge=0.0) -> bool:
    return x0 - marge <= x <= x1 + marge and z0 - marge <= z <= z1 + marge


def dans_parcelle(x, z, marge=0.0):
    """Id de la parcelle (emprise) qui contient (x, z), sinon None."""
    for p in PARCELLES:
        if dans_rect(x, z, p["x0"], p["x1"], p["z0"], p["z1"], marge):
            return p["id"]
    return None


def dans_escalier(x, z, marge=0.0):
    for p in PARCELLES:
        e = p["escalier"]
        if dans_rect(x, z, e["x0"], e["x1"], e["z0"], e["z1"], marge):
            return p["id"]
    return None


def dans_couloir(x, z, marge=0.0):
    for c in COULOIRS_MARCHE:
        if dans_rect(x, z, c["x0"], c["x1"], c["z0"], c["z1"], marge):
            return c["id"]
    return None


def _dans_bande(x, z, bx, bz_sud, bz_nord) -> bool:
    return abs(x) <= bx and -bz_nord <= z <= bz_sud


def zone_praticable(x, z) -> str | None:
    """Nature du sol praticable sous (x, z) : pelouse, trottoir, route, esplanade, ou None (couronne, hors carte)."""
    if _dans_bande(x, z, PELOUSE_X, PELOUSE_Z_SUD, PELOUSE_Z_NORD):
        return "pelouse"
    if _dans_bande(x, z, TROTTOIR_INT_X, TROTTOIR_INT_Z_SUD, TROTTOIR_INT_Z_NORD):
        return "trottoir_int"
    if _dans_bande(x, z, ROUTE_X, ROUTE_Z_SUD, ROUTE_Z_NORD):
        return "route"
    if _dans_bande(x, z, TROTTOIR_EXT_X, TROTTOIR_EXT_Z_SUD, TROTTOIR_EXT_Z_NORD):
        return "trottoir_ext"
    if abs(x) <= ESPLANADE_X and -ESPLANADE_Z <= z <= -ALIGNEMENT_Z_NORD:
        return "esplanade"
    return None


def profondeur_praticable(x, z) -> float:
    """Distance signée au bord des zones praticables (> 0 dedans, < 0 dans la couronne ou au-delà)."""
    return max(min(x - x0, x1 - x, z - z0, z1 - z) for (x0, x1, z0, z1) in ZONES_PRATICABLES)


def emprise_slot(e: dict):
    """Emprise au sol d'un emplacement de CEINTURE : ("cercle", cx, cz, r) ou ("rect", [(x, z) × 4])."""
    if e["forme"] == "rond":
        r = (e.get("diametre_sol") or e["params"].get("diametre") or min(e["largeur"], e["profondeur"])) / 2
        return ("cercle", e["x"], e["z"], r)
    yaw = math.radians(e["yaw"])
    ux, uz = math.cos(yaw), -math.sin(yaw)        # axe X local (largeur)
    vx, vz = math.sin(yaw), math.cos(yaw)         # axe Z local (+Z local = vers l'arrière)
    hw, hd = e["largeur"] / 2, e["profondeur"] / 2
    pts = []
    for a, b in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)):
        pts.append((e["x"] + a * ux + b * vx, e["z"] + a * uz + b * vz))
    return ("rect", pts)


def _normale_int(d):
    """Normale vers l'intérieur du U (à gauche du sens du flux, vu du dessus nord en haut) : (dz, -dx)."""
    return (d[1], -d[0])


def tapis_bandes() -> list[dict]:
    """Quadrilatères exacts (onglets aux joints) des trois bandes de chaque tronçon du tapis.

    Décalages le long de la normale intérieure : bordure intérieure [+4,95, +8,05], bande [-4,95, +4,95],
    bordure extérieure [-8,05, -4,95]. Chaque quadrilatère : [début côté a, fin côté a, fin côté b, début côté b]
    en (x, z) ; aux têtes nord les bouts sont droits. Les sommets reproduisent TAPIS_VIRAGE_INT et
    TAPIS_VIRAGE_EXT (onglets mesurés) au 1/20 de stud près. Construction : un bloc pour la partie rectangulaire,
    un coin posé à plat (triangle rectangle) à chaque bout biseauté, dessus à TAPIS_DESSUS (bande) ou
    TAPIS_DESSUS_BORDURE (bordures)."""
    tr = TAPIS_TRONCONS
    dirs = []
    for t in tr:
        (x0, z0), (x1, z1) = t["de"], t["a"]
        L = math.dist((x0, z0), (x1, z1))
        dirs.append(((x1 - x0) / L, (z1 - z0) / L))
    h, hb = TAPIS_LARGEUR / 2, TAPIS_BANDE / 2
    bandes = {"bordure_int": (hb, h), "bande": (-hb, hb), "bordure_ext": (-h, -hb)}
    out = []
    for i, t in enumerate(tr):
        n = _normale_int(dirs[i])

        def coin(V, voisin, off):
            if voisin is None:
                return (V[0] + off * n[0], V[1] + off * n[1])
            m = _normale_int(dirs[voisin])
            k = off / (1 + n[0] * m[0] + n[1] * m[1])
            return (V[0] + k * (n[0] + m[0]), V[1] + k * (n[1] + m[1]))
        prec = i - 1 if i > 0 else None
        suiv = i + 1 if i < len(tr) - 1 else None
        item = {"id": t["id"], "direction": dirs[i], "normale_int": n}
        for nom, (a, b) in bandes.items():
            item[nom] = [coin(t["de"], prec, a), coin(t["a"], suiv, a), coin(t["a"], suiv, b), coin(t["de"], prec, b)]
        out.append(item)
    return out


def chevrons() -> list[dict]:
    """Poses des chevrons blancs : centre (x, z) de la pointe du « V », yaw (avant = sens du flux), le long de
    l'axe tous les CHEVRON_PAS, hors des portails (z > TAPIS_Z_TETE - 1 sur les voies droites)."""
    out = []
    for (p, d, s) in echantillonner(TAPIS_AXE, CHEVRON_PAS, debut=CHEVRON_PAS / 2):
        if p[1] < TAPIS_Z_TETE + CHEVRON_PROFONDEUR:
            continue
        out.append({"x": round(p[0], 3), "z": round(p[1], 3), "yaw": round(yaw_direction(*d), 3), "s": round(s, 3)})
    return out


def resume() -> dict:
    from collections import Counter
    par_fonction = Counter(f"{e['module']}.{e['fonction']}" for e in CEINTURE)
    socles = Counter(f"{e['socle']['module']}.{e['socle']['fonction']}" for e in CEINTURE if e.get("socle"))
    return {
        "pelouse": (2 * PELOUSE_X, PELOUSE_Z_SUD + PELOUSE_Z_NORD),
        "facades": (2 * ALIGNEMENT_X, ALIGNEMENT_Z_SUD + ALIGNEMENT_Z_NORD),
        "emprise_totale": (2 * COURONNE_X, COURONNE_Z_SUD + FOND_Z),
        "tapis_longueur_axe": round(longueur_polyligne(TAPIS_AXE), 2),
        "ceinture": len(CEINTURE),
        "ceinture_par_fonction": dict(sorted(par_fonction.items())),
        "socles": dict(socles),
        "nuages": len(NUAGES), "brumes": len(BRUMES), "guirlandes": len(GUIRLANDES),
        "lanternes_volantes": sum(g["n"] for g in LANTERNES_VOLANTES),
        "couronne_lointaine": len(COURONNE_LOINTAINE),
        "mobilier": len(MOBILIER),
        "mobilier_par_fonction": dict(sorted(Counter(m["fonction"] for m in MOBILIER).items())),
        "reperes": len(REPERES),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(resume(), ensure_ascii=False, indent=1))
