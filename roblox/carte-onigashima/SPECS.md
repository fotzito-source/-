# SPECS — carte Onigashima (CarteOnigashima) : fiches des constructeurs

Directeur artistique, 4 décembre 2026. Bible de style : `SP/style/STYLE.md` (SP = `/tmp/claude-0/s/468800367381/scratchpad/oni`),
esquisses validées : `SP/style/sketches/esquisses.py` (aides réutilisables : `_toit`, `_toit_auvent`, `_corne`, `_chochin`,
`_toro`, `_torii`, `_sakura`, `_machiya`, `_kura`, `_crane`, `_ruban2`, `_fleche`, `_pagode`, `_rocher`, `ile3`, `piton` ;
copiez-les dans votre module, n'importez pas `esquisses`). Rendus : `SP/style/sketches/rendus/` (planche :
`planche_esquisses.png`). Toutes les cotes sont dans `plan.py`, les couleurs dans `palette.py` ; intention : `CONCEPTION.md`.

## 0. Répartition (à distribuer telle quelle)

| Agent | Fichiers (propriété exclusive) | Sections de ce document |
|---|---|---|
| **constructeur 1** | `assets/ciel.py` | § 1, § 3 |
| **constructeur 2** | `assets/falaises.py` | § 1, § 4 |
| **constructeur 3** | `assets/edifices.py` | § 1, § 5 |
| **constructeur 4** | `assets/maisons.py` | § 1, § 6 |
| **constructeur 5** | `assets/centre.py`, `assets/tapis.py` | § 1, § 7 |
| **constructeur 6** | `assets/nature.py`, `assets/mobilier.py` | § 1, § 8 |
| constructeur de l'île (déjà lancé) | `assets/onigashima.py` | § 1, § 2 |
| **intégrateur** | `carte.py`, les poses de `plan.py` (après la conception) | § 1, § 9 (et toutes les interfaces) |

Paires de workflows : (1, 2), (3, 4), (5, 6). Les fichiers `assets/centre.py`, `tapis.py`, `ciel.py` et `mobilier.py`
contiennent encore le code d'Egghead : leurs constructeurs les **réécrivent** (le tapis garde sa géométrie, voir § 7).
`exemple.py` et `test_primitives.py` restent (outillage). Aucun autre module d'Egghead n'existe plus.

## 1. Règles communes (tous)

- **Signature** : `f(b, variant=0, **params) -> dict` avec au moins `{"emprise": (largeur, profondeur), "hauteur": h}`.
  Les paramètres nommés ci-dessous sont **exacts** (mêmes noms, mêmes défauts) ; vous pouvez en ajouter (avec défaut),
  jamais en retirer. Acceptez `**params` et ignorez ce que vous ne connaissez pas.
- **Repère** : origine au centre de l'emprise, au sol (y = 0 local) ; avant = **-Z local** (côté pelouse / côté joueur) ;
  la carte tourne l'asset par `b.at(pos, yaw)`. Pour une pièce posée sur un piton, y = 0 local = dessus du plateau.
- **Imports permis** : `kit`, `palette`, `plan`, `textures`, `numpy`, `math` ; un autre module d'assets seulement derrière
  un import gardé avec repli à vous (les autres modules s'écrivent en même temps que le vôtre).
- **Studs** : `studs="top"` sur les dessus visibles ou praticables des pièces Plastic (pentes de toits, faîtages, terrasses,
  plateaux, dessus de roches, chaperons, linteaux de torii, chapeaux de lanternes de pierre). Jamais sur un mur, du Neon, du
  verre, une pièce transparente, une `ellipsoid`, une `ball`, une pièce SmoothPlastic décorative, les nuages, la brume, les
  falaises lointaines (STYLE § 6.1).
- **Nuit** (STYLE § 2.1, R1-R7) : bases non Neon V ≥ 0,25 ; voisins ΔV ≥ 0,10 ; façades vers la pelouse claires ou à
  fenêtres chaudes ; liseré clair (`rive`, `ivoire`, `neige`, `roche_claire`) en haut de ce qui se découpe sur le ciel ;
  vapeur en Neon atténué ; `n_oeil_coeur`, `n_oeil` et `n_bouche` réservés au crâne ; aucun aplat de Neon pâle > 6 × 6.
- **Neon** : `material="Neon"`, `collide=False`, `shadow=False`. **Fenêtre allumée** = panneau Neon `n_shoji` 0,15-0,3
  derrière des barreaux sombres (`bois_sombre`, 0,36-0,4 de large, tous les 0,9-1,0) ; surface minimale : 2 × 3 vue à 50,
  3 × 5 à 150-500. **Épaisseur minimale d'un Neon vu de loin** : 1,2 à 150, 4 à 500, 10 à 1 200.
- **Toits** (STYLE § 4.0 R1) : avant-toits concaves à coins relevés, planches de rive `rive` sur chaque toit, cornes
  `ivoire` ; versions **R1-rue** (≈ 23 pièces) et **R1-loin** (≈ 15 pièces) obligatoires hors pièces maîtresses (un R1
  complet coûte 46 pièces). Toit enneigé (`neige=True`) : pentes raides et faîtage en `neige`, jupe et rive gardées
  (palette `SCHEMAS["toit"][2]`), sans pièce de plus.
- **Lumières** (STYLE § 3.4) : `lumiere=kit.lumiere(palette.LUMIERES[...], portee, luminosite)` sur la pièce Neon qui
  « émet », ombres False, au plus le nombre indiqué par fonction (`plan.LUMIERES_FONCTION`, `plan.lumieres_appel`) ;
  `lumiere=False` en paramètre = aucune lumière. Jamais deux lumières à moins de 12 le long d'une rue.
- **Budgets par appel** : `plan.BUDGET_FONCTION` (pièces, Neon, transparentes ; formules en L = largeur, n = nombre ;
  `coin=True` : × 1,3) et `plan.budget_appel(f, params, variante)`. Par module : `plan.BUDGETS`,
  `plan.BUDGET_LUMIERES_MODULE`. Carte entière ≤ 24 000 / 1 500 / 400, ≤ 160 lumières ; but ≈ 21 000 pièces.
- **Propreté** : toute taille ≥ 0,1 ; aucune face confondue (`kit.faces_confondues` sur vos assets ; décalez de 0,02-0,05) ;
  rien ne flotte par accident ; détails < 2 studs `collide=False, shadow=False` ; collisions sensées pour ce que les
  joueurs touchent (socles, murs, troncs, piliers, ponts).
- **Caméra Roblox** : rien de large (aire > 64 studs² par pièce) dont le dessous est entre 5 et 40 au-dessus d'une zone
  praticable (pelouse, trottoirs, route, esplanade), sauf ce que l'intégrateur met en liste blanche (arbres, ombrelles,
  torii, kiosques). Rien du rang 1 ne franchit la ligne des façades (local z < -profondeur/2) ; entre 8 et 40 de haut,
  1,5 de saillie au plus (avant-toits, lanternes, noren entre d 0,2 et le mur).
- **Propriété intellectuelle** (CONVENTIONS.md § 8) : aucun texte (noren, lanternes, ema, sotoba, plaques, tonneaux :
  unis), aucun emblème, aucun drapeau, aucun personnage ni créature nommée ; noms de pièces et de groupes en français
  simple (« Pagode », « Machiya »…), jamais « Wano », « Kaido », « One Piece »…
- **Méthode** : `$PY apercu.py <module> <fonction> [variante]` (nuit par défaut ; `--ambiance jour` pour les formes),
  au moins 4 tours rendu → correction sur vos fonctions principales ; aperçus ≤ 1200 × 675, 12-16 échantillons, un seul
  rendu Blender à la fois. Fichiers de travail dans `SP/build/<module>/`. Ne lancez pas git. Script de contrôle final :
  chaque fonction, chaque variante (comptes, emprises, hauteurs contre cette fiche).

## 2. L'île d'Onigashima — `assets/onigashima.py` (constructeur de l'île, déjà en cours)

Recette complète : **STYLE.md § 4.A** (A1 visage, yeux, nez, bouche, dents ; A2 cornes ; A3 falaise et épaules ; A4 racine ;
A5 rangées de lanternes ; A6 édifices des épaules ; A7 rubans de flammes ; A8 katana et éclairs).

- `ile_onigashima(b, variant=0, F=170.0, **params) -> dict` ; origine = **niveau de la bouche (ym)** sur l'axe du visage ;
  avant = -Z local. Retour : `{"emprise", "hauteur", "bas", "haut", "plan_visage_z", "yeux", …}` (repère local).
- Variantes : 0 = A1-A7 ; 1 = + katana et éclairs (**posée sur la carte**) ; 2 = ombrelle à la place de l'édifice de
  l'épaule ouest.
- Pose (plan.ONIGASHIMA) : monde (0, 365, -1000), yaw 180, F = 170 ; enveloppe monde : plan.ILE_ENVELOPPE (corps ±264,
  rubans ±340, stalactites ≥ y 203,5, cornes ≤ 640, plan du visage z ≈ -949).
- Plafonds : 900 pièces, 180 Neon, 6 transparentes, 5 lumières (yeux 2, bouche 1, édifices des épaules ≤ 2).
- Contrôles de la carte qui le concernent (carte.verifications()["visee_ile"]) : corps (hors Neon) au-dessus de 9,0° vu
  de l'œil (0, 8, 217,5), donc **pointes des stalactites à y local ≥ -0,95 F** ; rien d'autre que l'île dans le cône du
  visage (|az| ≤ 6°, él. 15-25°). État au 4/12 22 h 54 : la carte
  construite avec l'île n'a aucun problème (corps à 9,07°, bâtiments de la fenêtre à 5,0°, cône du visage libre).
- Sans ombre portée : l'intégrateur règle `shadow=False` sur tout le ciel (carte.ciel()).

## 3. Constructeur 1 — `assets/ciel.py` : le ciel (STYLE § 4.B)

Module « ciel » : 1 200 pièces, 300 Neon, 60 transparentes, **0 lumière** (tout en Neon). Tout est `collide=False` ; la
carte met `shadow=False`. Aucune pièce devant le crâne vue de l'apparition ou de l'esplanade (cône du visage).

| Fonction (signature exacte) | Emprise, hauteur | Budget / appel | Poses (plan.py) |
|---|---|---|---|
| `nuage_volute(b, variant=0, largeur=150.0, **params)` | largeur × ≈ 0,5 largeur, face vers -Z local | 40 / 6 / 0 | `NUAGES` (8) |
| `bande_brume(b, variant=0, longueur=120.0, hauteur=6.0, courbe=0.0, crochet=1, **params)` | longueur × 1, hauteur | 16 / 16 / 0 | `BRUMES` (15) |
| `lanternes_volantes(b, variant=0, n=6, rayon=40.0, hauteur=30.0, graine=0, **params)` | Ø 2 rayon × hauteur | 3 n / n / 0 | `LANTERNES_VOLANTES` (6 groupes, 32) |
| `couronne_lointaine(b, variant=0, massifs=None, **params)` | monde | 300 / 30 / 0 | `COURONNE_LOINTAINE` (36 massifs) |
| `guirlande(b, variant=0, depart=(0, 0, 0), arrivee=(10, 0, 0), fleche=0.1, **params)` | monde | 32 / 14 / 0 | `GUIRLANDES` (7) |

- **nuage_volute** (B2, réf. 5) : 2-3 anneaux concentriques `b.anneau(..., section="plat", n=10-12)` sur un arc de
  270-300°, à 0,2 d'écart en profondeur, `nuage_ombre` → `nuage` ; un disque intérieur ; un corps de 4-8 ellipsoïdes
  plates ; une queue de 3-5 ellipsoïdes décroissantes sur 2-3 diamètres de volute. L'anneau extérieur et le bord haut
  du corps en Neon `brume_claire` (R5). Variantes 0-2 : volute à gauche, à droite, double. Origine au centre du corps.
- **bande_brume** (B3, réf. 2) : segments `bloc_entre` de 30-60 de long, 1 d'épaisseur, hauteur variant de 0,6 à 1,2 ×
  `hauteur` le long de la bande, `brume` ; un bout en crochet (6-7 segments sur un arc serré de rayon 2-4 hauteurs,
  `brume_claire`). La bande passe par l'origine, tangente à X local ; `courbe` > 0 : arc horizontal de ce rayon centré
  en (0, 0, +courbe) (elle s'enroule vers l'arrière autour d'une pièce de la couronne) ; `crochet` : +1 au bout +X, -1
  au bout -X, 0 sans. Variantes : 0-2 rythmes de hauteur différents. Tout Neon.
- **lanternes_volantes** (B4) : n lanternes (`ellipsoid` ou `ball` r 1,2-2,5, Neon `n_coeur` ou `n_lanterne` ; un
  petit fond sombre `noir_lanterne` en option) tirées avec `random.Random(graine)` dans un cylindre (rayon, hauteur)
  centré sur l'origine ; écart mini 6 entre lanternes.
- **couronne_lointaine** (B5, remplace la skyline C07) : posée à l'origine, coordonnées monde ; `massifs` = liste de
  plan.COURONNE_LOINTAINE (x, z, h, largeur, profondeur, forme 0 mesa / 1 pic à gradins / 2 cône enneigé, teinte 0
  `lointain_1` / 1 `lointain_2`, neige, cascades). SmoothPlastic, sans studs ; mesas en 2-3 blocs étagés, pics en
  `cone_etage` ou gradins ; calottes `lointain_neige` si neige ; 1-2 filets de cascade Neon `n_cascade_lune` (≥ 3 de
  large) par mesa à cascades. Le cône (forme 2) : `cone_etage` à 6-8 étages, sommet enneigé. ≈ 7 pièces par massif.
  `collide=False` ; aucune studs.
- **guirlande** (B6, remplace les tubes) : posée à l'origine, `depart` et `arrivee` en monde (calculés par la carte dans
  l'âme des pièces) ; chaînette de 6-10 segments de cordon (`cyl_entre` r 0,25, `cordon`) sur une parabole de flèche
  `fleche` × portée ; une boule Neon (r 0,8-1,0) tous les 6-8 studs, `n_coeur` et `n_lanterne` alternées. ≤ 8 boules.
- Vérifiez vos poses avec plan.NUAGES / BRUMES / LANTERNES_VOLANTES (ébauche : `SP/conception/*-ebauche.png`).

## 4. Constructeur 2 — `assets/falaises.py` : roches, eau et deux repères (STYLE § 4.C, § 4.E)

Module « falaises » : 2 800 pièces, 110 Neon, 20 transparentes, 28 lumières. Palette : `SCHEMAS["roche"]` (v0 ardoise et
mousse, v1 enneigée, v2 sombre du coin hanté). Roches en tranches de 2 blocs tournés à studs (`_rocher`), deux tons
`roche` / `roche_ombre`, liserés `roche_claire` en haut des ressauts (R4), mousse ou neige sur les gradins.

| Fonction (signature exacte) | Emprise, hauteur | Budget / appel (lumières) | Poses |
|---|---|---|---|
| `piton(b, variant=0, hauteur=100.0, diametre=50.0, plateau=30.0, lumiere=True, neige=False, cascades=0, **params)` | disque Ø diametre ; plateau à **exactement** y = hauteur | 70 / 4 / 2 (1) ; coin × 1,3 | 17 socles (`CEINTURE[...]["socle"]`) |
| `amas_rochers(b, variant=0, hauteur=150.0, diametre=50.0, cascades=2, neige=True, **params)` | disque Ø diametre, 120-180 | 190 / 8 / 4 (1) | 5 (O-T-376, O-T-160, O-T160, N-T-240, N-T182) |
| `repere_katana(b, variant=0, hauteur=210.0, diametre=48.0, **params)` | disque Ø diametre, 210 | 260 / 14 / 2 (2) | E-T0 (d 26) |
| `repere_parasol(b, variant=0, hauteur=205.0, diametre=50.0, **params)` | disque Ø diametre (l'ombrelle déborde en hauteur), 205 | 260 / 18 / 2 (2) | O-T0 (d 27) |
| `etang_pont(b, variant=0, largeur=88.0, profondeur=60.0, **params)` | largeur × profondeur, ≤ 13 | 170 / 12 / 6 (1) | Etang_Esplanade (-84, -446) |

- **piton** (C1, esquisse `piton`, `piton-nuit2-a.png`) : 5-6 tranches s'affinant d'environ 30 % jusqu'au plateau ;
  **plateau** carré (ou octogonal) de côté `plateau` en `pierre_sombre` à studs, dessus à y = `hauteur` exactement
  (l'édifice y est posé par la carte), bord `roche_claire` 0,3 plus bas ; l'édifice posé dessus a un diamètre de
  `plateau + 8` (ses avant-toits débordent). Âme pleine (rayon ≥ 0,3 diamètre) : les guirlandes s'y accrochent. Si
  `lumiere` : une lanterne de porte côté pelouse (-Z local) au pied (y 3-8 : petit tōrō ou lampion sous une niche) qui
  porte la lumière (`LUMIERES["lanterne"]`, portée 24, luminosité 1,8). `cascades` 0-3 : rideaux opaques `cascade`
  (SmoothPlastic, 2-3 de large) d'une encoche au sol, écume `ecume` en ellipsoïdes au pied (côtés ou face). Tout reste
  dans le disque Ø diametre sous y 40. Retour : `{"emprise", "hauteur", "sommet": hauteur, "plateau": plateau, "ame": r}`.
- **amas_rochers** (C3) : 3-5 colonnes à 0,5-1,0 H, 2-3 rideaux de cascade jusqu'au sol avec écume, 2-4 pins enneigés
  sur les ressauts (vos propres petits pins de ≤ 8 pièces), un petit sanctuaire (hokora) ou un torii sur le ressaut le
  plus haut avec la lumière de la pièce (portée 30, luminosité 2) ; au moins 4 niches chaudes de 3 × 5 côté pelouse
  (Neon `n_shoji` derrière barreaux, ou lanternes de pierre dans des grottes). Sommet en pointe (jamais plat).
- **repere_katana** (C7 est) : piton de 0,35-0,45 H (Ø diametre) ; un katana générique planté, incliné de 8-15° vers
  l'arrière : lame ≥ 12 de large et 140 de long (`acier`, fil pâle 2 de large, SmoothPlastic), garde dorée à 4 lobes
  (`or`), poignée enroulée (`poignee` avec losanges sombres), pommeau ; une lanterne au pied côté pelouse (lumière 1) et
  un petit autel au pied de la lame (lumière 2). Aucun sabre nommé, aucun motif.
- **repere_parasol** (C7 ouest, réf. 3) : piton de 0,45 H ; mât sombre ; ombrelle rouge (wagasa) de rayon 30 en 16
  coins `laque_rouge` à studs (dessous `laque_rouge_ombre`, baleines sombres), couronne de 12 chōchin pendus au bord
  (Neon, bas ≥ 40 au-dessus du sol), fleuron ; lumière sous l'ombrelle et au pied. L'ombrelle peut déborder du disque
  au-dessus de y 40 (au-dessus de la rue : jamais sous 40).
- **etang_pont** (E4) : sur le sol de l'esplanade (pas de trou) : bord irrégulier de pierres (`pierre`, `roche_claire`,
  0,6-1 de haut, studs), eau `eau` (Glass 0,3, dessus à 0,15) sur un fond `eau_profonde`, nénuphars (`nenuphar`, disques
  minces), reflets `n_reflet` sous les lanternes ; **pont rouge en dos d'âne** le long de Z local au milieu de l'étang
  (portée 24, flèche 10-12 : 12 segments de tablier `planche` à studs sur un arc, collision ; garde-corps `laque_rouge`,
  poteaux à chapeau en oignon) ; **fontaine à tête de komainu** sur le bord -Z local (posé en yaw 0 : côté nord, vers le
  sanctuaire) crachant un filet Neon `n_jade` (lumière `jade`, portée
  20, luminosité 1,5). Chaque pièce du tablier < 64 studs² (règle caméra).

## 5. Constructeur 3 — `assets/edifices.py` : pagodes, donjons, tours de guet, temples, sanctuaire (STYLE § 4.C, § 4.E)

Module « edifices » : 5 400 pièces, 270 Neon, 20 transparentes, 20 lumières. Chaque pièce haute : sommet couronné
(jamais plat), ≥ 4 fenêtres chaudes de 3 × 5 côté pelouse (-Z local), liseré clair en haut, lumière au pied côté pelouse
(sauf posée sur un piton : c'est le piton qui la porte). Palette : `SCHEMAS["pagode"]`, `["donjon"]`, `["yagura"]`,
`["toit"]`.

| Fonction (signature exacte) | Emprise, hauteur | Budget / appel (lumières) | Poses |
|---|---|---|---|
| `pagode(b, variant=0, hauteur=120.0, diametre=40.0, neige=False, penche=0.0, coin=False, largeur=None, profondeur=None, **params)` | disque Ø diametre (portée du toit le plus bas) ; v2 : largeur × profondeur | v0 140 / 8 / 0, v1 170 / 10 / 0, v2 100 / 6 / 0, v3 150 / 8 / 1 ; coin × 1,3 (0 ; coin 1) | 14 sur pitons (12 rang 2, coins SO et NO) + 6 tours de baie (v2) |
| `donjon(b, variant=0, hauteur=160.0, diametre=48.0, etages=4, neige=False, coin=False, **params)` | disque Ø diametre, 150-245 | 210 / 18 / 0 ; coin × 1,3 (1 ; coin 2) | 5 rang 2 + coins NE (v3, 5 étages) et SE (v1, 5 étages) |
| `yagura(b, variant=0, hauteur=125.0, diametre=40.0, schema=0, neige=False, largeur=None, profondeur=None, **params)` | v0 disque Ø diametre, 115-150 ; v1 largeur × profondeur, 70-95 | v0 130 / 8 / 0 (1), v1 90 / 5 / 0 (0) | 5 rang 2 (v0) + 3 tours de baie (v1) |
| `temple_pilotis(b, variant=0, hauteur=70.0, diametre=48.0, neige=False, **params)` | disque Ø diametre (= plateau + 8), 60-75 | 170 / 10 / 0 (0) | 3 sur pitons (O-T-320, O-T-80, O-T240) |
| `sanctuaire(b, variant=0, largeur=100.0, profondeur=60.0, hauteur=70.0, **params)` | largeur × profondeur, ≤ 75 (100 au plus) | 260 / 24 / 4 (1) | F-R1-04 (fond de l'esplanade) |

- **pagode** (C1, `_pagode`, `piton-nuit2-a.png`) : origine sur le plateau (ou au sol pour v2). Socle 0,15-0,2 H ; corps
  `laque_rouge` (v1, v3 : bois sombre) réduits de 0,86 par étage, poteaux d'angle sombres, un panneau Neon `n_shoji`
  côté pelouse par étage ; consoles ; toits R1 (le plus bas R1-rue, les autres R1-loin) de portée 2,15 × le corps,
  × 0,88 par étage, bouts relevés de 0,32 h ; flèche = `cone_etage` à 9 étages `or` / sombre + boule, ≈ 27 % de la
  hauteur. Toits : v0 5, v1 7, v2 3, v3 4-5. `diametre` = portée du toit le plus bas (le corps fait diametre / 2,15).
  `penche` (degrés, + vers +X local) : la flèche et les deux toits du haut penchent (tours de la fenêtre : ±4° vers
  l'axe). **v2, tour de baie** (D4) : 75-95 de haut sur un socle de pierre ; avec `largeur`, `profondeur` (intervalle du
  rang 1) un mur bas de pierre (4-8 de haut, à chaperon) ferme toute la largeur côté rue, avant à d 2,5-3 (local z
  -profondeur/2 + 2,5), rien devant z = -profondeur/2 ; 0 lumière. **v3, ruine du coin hanté NO** : 4-5 toits dont
  deux brisés (jupes manquantes, pans inclinés de 10-20°), bois sombre, toits `ardoise` assombris, fenêtres Neon
  `n_onibi` (bleu froid) ; avec `coin=True` une lumière `onibi` (portée 30, luminosité 1,5). **Coin SO** (v0, coin=True) :
  la plus haute pagode, 140 au-dessus d'un piton de 110, une lumière (lanterne du premier étage, portée 30). Retour :
  `{"emprise", "hauteur", "ame": demi-largeur du corps}`.
- **donjon** (C2) : base de pierre fruitée (ishigaki) 0,2-0,25 H : 2-3 blocs étagés `pierre` / `pierre_sombre` avec une
  rangée de coins en talus, studs dessus ; 4-5 étages `enduit` réduits de 0,8, chacun avec une rangée de 3-5 fenêtres
  allumées ; jupes R1 ardoise ou violettes avec un pignon chidori à l'avant (2 coins + rive) ; toit irimoya en haut avec
  épis dorés en coins (génériques, pas de poisson) ; cornes ivoire sur le toit le plus bas seulement. Lumière au pied
  côté pelouse (porte ou fenêtre basse, `fenetre` portée 30, luminosité 2) ; coin : + une fenêtre du 2e étage.
  Variantes = schémas `SCHEMAS["donjon"]` 0-3 (v3 : coin NE). Neige : toits enneigés.
- **yagura** (C4) : socle de pierre ; 4 poteaux sombres contreventés en X (`bloc_entre`) tous les 12-16 ; cabine de guet
  en haut avec toit R1-rue, fenêtres allumées sur 3 côtés et un grand chōchin (r 2) qui porte la lumière (portée 30,
  luminosité 2). `schema` 0/1 = `SCHEMAS["yagura"]`. **v1 tour de baie** (70-95) : même recette en petit, mur bas sur toute
  la `largeur` côté rue comme la pagode v2, sans lumière.
- **temple_pilotis** (C5) : posé sur le plateau d'un piton (plateau 40-44) : grande salle (toit irimoya R1, cornes) sur une
  grille de pilotis (poteaux tous les 6, 2 niveaux de longrines) dont l'avant (véranda) déborde du plateau vers la
  pelouse de 4 au plus ; véranda éclairée côté pelouse (≥ 4 panneaux `n_shoji` derrière treillis). Sans lumière (le
  piton la porte). Toit enneigé si neige.
- **sanctuaire** (E1, repère de l'esplanade) : salle de culte (haiden) ≈ 70 × 34 sur une plateforme de pierre (3-5 de
  haut, studs) : poteaux `laque_rouge`, murs `enduit` avec un bandeau Neon `n_shoji`, toit irimoya R1 **complet**
  (avant-toits 84 × 46, h 22, bouts relevés 0,32 h, cornes ivoire, épis dorés), pignon karahafu au-dessus de l'entrée
  (3 arcs `bloc_entre` + rive), symétrique autour de l'axe (x local 0 : il « pointe vers le crâne ») ; 5 marches
  `pierre_sombre` à nez `pierre_inlay` jusqu'au bord avant (local z = -profondeur/2 = la ligne z -490) ; 2 petites
  lanternes de pierre aux marches, un tronc à offrandes. Lumière : façade de la salle (`fenetre`, portée 30, luminosité
  2). **Hauteur ≤ 100** (VISEE_ILE fenêtre ; viser 60-75). Rien au-dessus de 40 dans les 10 premiers studs (garde de
  la guirlande de l'esplanade qui arrive à (0, 60, -505)).

## 6. Constructeur 4 — `assets/maisons.py` : le front de rue et la grande porte (STYLE § 4.D, § 4.C7)

Module « maisons » : 4 600 pièces, 330 Neon, 10 transparentes, 48 lumières (≈ 45 bâtiments de 14 de large et plus +
la grande porte). Chaque élément **remplit exactement** `largeur` × `profondeur` (côtés retirés de 0,05 : pas de face
confondue avec le voisin), avant à local z = -profondeur/2 (ligne des façades). **Mur de façade à d 2,5-3** (local z
-profondeur/2 + 2,5 à + 3) ; auvents, lanternes, noren entre d 0,2 et le mur ; bas des lanternes ≥ 6 au-dessus du sol ;
rez-de-chaussée chaud partout (sauf kura). Schémas de façade `palette.SCHEMAS["facade"]` S1-S4 = paramètre `schema`
0-3 ; toits violets ou ardoise selon le schéma, `neige=True` → `SCHEMAS["toit"][2]`.

| Fonction (signature exacte) | Emprise, hauteur | Budget / appel (lumières) | Poses |
|---|---|---|---|
| `machiya(b, variant=0, largeur=16.0, profondeur=14.0, hauteur=16.0, schema=0, neige=False, lumiere=True, **params)` | largeur 14-30 × 14, 16 / 24 | 30 + L / 9 / 0 (1) | 34 |
| `kura(b, variant=0, largeur=14.0, profondeur=14.0, hauteur=18.0, neige=False, **params)` | 14-24 × 14-20, 18-20 | 40 / 0 / 0 (0) | 12 |
| `auberge(b, variant=0, largeur=28.0, profondeur=28.0, hauteur=30.0, schema=0, neige=False, lumiere=True, **params)` | 27-34 × 28, 28-32 | 85 / 10 / 0 (1) | 11 (baies) |
| `connecteur(b, variant=0, largeur=8.0, profondeur=12.0, hauteur=16.0, neige=False, **params)` | 8-16 × 12, 14-18 | 10 + 0,5 L / 1 / 0 (0) | 66 |
| `passage_sanctuaire(b, variant=0, largeur=16.0, profondeur=16.0, lumiere=False, **params)` | 27-34 × 16-22 | 20 + 0,5 L / 3 / 0 (≤ 1) | 5 |
| `romon(b, variant=0, largeur=44.0, profondeur=40.0, hauteur=150.0, **params)` | 44 × 40, 150 | 280 / 16 / 0 (2) | S-T0 (repère sud, d 2 → 42) |

- **machiya** (D1, `_machiya`, `rue-nuit-proche-a.png`) : socle de pierre ; rez-de-chaussée de 8 à poteaux ; une
  ouverture de boutique (Neon `n_shoji` + 2 noren unis en boîtes) à côté d'un treillis koshi (4-7 barreaux sombres devant
  un panneau Neon) ; auvent hisashi (R2, `_toit_auvent`) à 8,6 avec 3-5 chōchin (celui du milieu porte la lumière :
  `lanterne`, portée 16, luminosité 1,3 ; dessous de l'auvent `laque_rouge_ombre`) ; étage bas de 6 en `etage` du schéma
  avec 2 fenêtres mushiko (4-6 barreaux sur Neon) ; toit R1-rue h 5-6, faîtage parallèle à la rue. Hauteur 24 : étage
  plus haut ou 3e niveau. Variantes : 0 boutique (noren + treillis), 1 maison à treillis, 2 double boutique. L'esquisse
  fait 113 pièces : fusionnez les barreaux, réduisez les lanternes.
- **kura** (D2, `_kura`) : murs épais `enduit` (v0) ou `enduit_noir` (v1) de 14, soubassement `namako` de 4 à 4-8 joints
  en diagonale, porte et volet lourds sombres, toit R1-rue d'ardoise sans cornes. Accent volontairement sombre, sans Neon.
- **auberge** (D3) : 2 (v0, maison de thé) ou 3 (v1, auberge) niveaux, balcon de laque rouge (garde-corps + 4-6 poteaux)
  au 1er étage avec une rangée de lanternes, pignon karahafu au-dessus de la porte, toits R1 empilés à 0,8 par niveau.
- **connecteur** (D6) : v0 mur dobei `enduit` sur socle de pierre avec petit chaperon (2 coins + 1 rive), v1 le même en
  `enduit_ocre`, v2 palissade de bambou et petit pin (neige si neige), v3 entrée de ruelle à noren (fond fermé). Un
  chōchin ou une petite fenêtre allumée (1 Neon). Mur à d 2,5-3, fond fermé (on ne voit jamais les coulisses).
- **passage_sanctuaire** (D5) : torii (écart 6-8, `_torii`) à d 1-3, deux petites lanternes de pierre, allée de dalles,
  clôture basse ; fond fermé par un mur de pierre ≥ 12 ou (v1) un petit sanctuaire fermé (hokora). Lumière seulement si
  `lumiere=True`.
- **romon** (C7 sud, grande porte de la ville-château, à l'échelle exagérée de Wano) : base de pierre fruitée 0,2 H avec un
  grand passage voûté fermé au fond par une porte sombre (aucune vue vers les coulisses) ; niveau bas à poteaux
  `laque_rouge` où pend un **énorme chōchin** (r 5-6, Neon `n_lanterne`, lumière 1 : portée 40, luminosité 2,5) ;
  balcon ; niveau haut à fenêtres allumées (≥ 4 de 3 × 5, lumière 2 `fenetre`) ; deux toits R1 superposés avec cornes et
  épis dorés. Remplit 44 × 40, avant sur la ligne des façades. Sur la vue « nord », au centre.

**Rythme** (STYLE § 4.D) : les séquences de plan.RANG1 alternent déjà schémas, hauteurs 16 / 24 / 32 et toits enneigés ;
respectez `schema`, `hauteur` et `neige` reçus. Une guirlande (§ 3) passe au-dessus du rang 1 est à 58-75 : rien du rang 1
au-dessus de 40.

## 7. Constructeur 5 — `assets/centre.py` et `assets/tapis.py` : le centre et le tapis (STYLE § 4.F)

Module « tapis+centre » : 1 400 pièces, 110 Neon, 12 transparentes, 9 lumières. Positions et emprises : plan.CENTRE (clés
= noms des repères du jeu : ne pas les changer), ZONE_VENTE, VITRINE_RAYON_LIBRE, SPAWN. Tout est petit et proche du
joueur : soignez l'échelle d'un personnage de 5 (portes 7-8).

| Fonction (signature exacte) | Emprise, hauteur | Budget / appel (lumières) |
|---|---|---|
| `tapis.tapis(b, variant=0, **params)` | géométrie de plan (bandes, virage, têtes), ≤ 1,2 | 520 / 40 / 0 (0) |
| `centre.stand_vente(b, variant=0, **params)` | 28 × 24 (+ demi-disque ZONE_VENTE), ≤ 16 | 100 / 8 / 0 (2) |
| `centre.machine(b, variant=0, **params)` | 12 × 10, ≤ 15 | 50 / 2 / 0 (1) |
| `centre.monument(b, variant=0, hauteur=19.0, **params)` | ≥ 20 × 20 dans 34 × 36, **≤ 20** | 110 / 6 / 0 (1) |
| `centre.panneau_quetes(b, variant=0, **params)` | 12 × 4, ≤ 12 | 25 / 0 / 0 (0) |
| `centre.podium(b, variant=0, diametre=38.0, **params)` | octogone Ø 38, 1,5-2,5 (+ poteaux) | 70 / 8 / 0 (0) |
| `centre.apparition(b, variant=0, rayon=4.0, **params)` | Ø 2 rayon + 2, ≤ 3 | 40 / 4 / 0 (1) |
| `centre.portail(b, variant=0, hauteur=26.0, ecart=14.0, lumiere=True, **params)` | (ecart + 6) × 4, hauteur | v0 24 / 2 / 0 (2), v1 40 / 2 / 0 (0) |
| `centre.kiosque(b, variant=0, largeur=20.0, hauteur=24.0, **params)` | hexagone dans largeur², hauteur | 60 / 4 / 0 (1) |

- **tapis** (validé dans `rue-nuit2-a.png`) : réécrivez l'actuel `assets/tapis.py` en gardant sa géométrie (plan.tapis_bandes(),
  plan.chevrons(), TAPIS_*) : bande `laque_noire` à studs ; chevrons `or` (`bloc_entre` 1,2 de large, studs) ; bordures
  `laque_rouge` de 3 ; un liseré Neon `n_coeur` de 0,3 le long de l'arête intérieure de chaque bordure ; têtes nord : une
  bande `pierre_inlay` en travers, **rien de haut** (pas de portail : plan.PORTAILS est vide). Pas de faces confondues avec
  les dalles de la pelouse (bas décalés).
- **stand_vente** : yatai (charrette de bois `bois` / `bois_clair`, 2 roues, comptoir), petit toit violet R1-rue, noren
  unis, 3 chōchin (2 lumières `lanterne` portée 16) ; demi-disque de vente (ZONE_VENTE en monde : convertir dans le
  repère du stand posé en (-16,5 ; 244,5), yaw 0) en dalles `dalle_claire` à bordure `laque_rouge` (≤ 0,3 de haut,
  studs) avec 4 poteaux à lampion ; l'avant regarde le nord.
- **machine** : tronc à offrandes (saisen-bako : coffre à lattes `bois`) sous une cloche (`or` assombri `shade(…, 0,75)`)
  et sa corde (`laque_rouge` et `papier`) dans un petit portique couvert (2 poteaux rouges, auvent R2) ; une lanterne sur
  poteau à côté porte la lumière.
- **monument** (0, 126 ; l'avant regarde le sud, vers l'apparition) : masque d'oni de pierre (visage `crane`, pommettes
  `crane_eclaire`, cornes `corne` / `ivoire`, dents `dent`, petits yeux Neon `n_oeil_bord`, **jamais** `n_oeil_coeur`)
  sur un socle à 2-3 gradins `pierre` / `pierre_sombre` à studs ; **≤ 20 de haut** (contrôle VISEE_ILE) ; une lumière basse
  devant (portée 20, luminosité 1,5). Il fait écho au crâne de l'île à l'échelle humaine.
- **panneau_quetes** : cadre de bois à petit toit (R2), 10-16 plaquettes `bois_clair` **vierges** pendues en rangées.
- **podium** : octogone de pierre Ø 38 (studs), poteaux de garde-corps `laque_rouge` sur le bord, 8 petites lanternes Neon
  `n_papier` ; **rien au-dessus du dessus du podium dans r 10** (la statue du jeu).
- **apparition** : disque de pierre r 4, anneau `laque_rouge`, 4 lanternes basses (≤ 3) ; une lumière (portée 16, 1,2).
- **portail** (torii myōjin, `_torii`, STYLE § 4.0) : piliers ronds `laque_rouge` sur pieds `noir_kasagi`, nuki à 0,70 H qui
  traverse les piliers, montant central court et **vierge**, shimaki rouge sous un kasagi noir de 3 pièces aux bouts
  relevés (studs dessus). v0 : H 26, écart 14, deux lampions sur poteaux au pied (2 lumières si `lumiere`) ; **v1 grand
  torii de l'esplanade** (posé par MOBILIER « Grand_Torii », H 46, écart 26, `lumiere=False`) avec une shimenawa unie
  (corde épaisse en segments) et des zigzags de papier vierges (`papier`, ≥ 0,1 d'épaisseur).
- **kiosque** (deux, au nord du U, tournés vers l'axe) : pavillon hexagonal (6 poteaux rouges sur un socle de pierre),
  toit hexagonal retroussé (6 coins à studs, 6 rives, 6 cornes `ivoire`, fleuron) : v0 toit `laque_rouge`, v1 `tuile` ;
  une lanterne pendue au centre (1 lumière).

## 8. Constructeur 6 — `assets/nature.py` et `assets/mobilier.py` : arbres et mobilier (STYLE § 4.G)

Modules « nature » (1 300 / 10 / 10, 0 lumière) et « mobilier » (1 700 / 120 / 20, 22 lumières). Feuilles, fleurs,
pétales, flammes : `collide=False` ; troncs, socles, bancs : collision. Les poses (plan.MOBILIER, 191 objets) gardent les
places d'Egghead : pas d'objet dans les allées (plan.COULOIRS_MARCHE) ni sur les parcelles.

| Fonction (signature exacte) | Hauteur, emprise | Budget / appel (lumières) | Poses |
|---|---|---|---|
| `nature.sakura(b, variant=0, hauteur=14.0, rayon=7.0, **params)` | 12-18, Ø 2 rayon | 20 / 0 / 0 | 10 |
| `nature.pin(b, variant=0, hauteur=16.0, rayon=6.0, neige=True, **params)` | 13-20, Ø 2 rayon | 25 / 0 / 0 | 10 |
| `nature.prunier(b, variant=0, hauteur=10.0, rayon=5.0, **params)` | 10-11 | 30 / 0 / 0 | 5 |
| `nature.erable(b, variant=0, hauteur=12.0, rayon=5.0, **params)` | 11-12 | 14 / 0 / 0 | 3 (1 arbre sur 6 au plus) |
| `nature.bambou(b, variant=0, largeur=8.0, profondeur=4.0, hauteur=14.0, **params)` | largeur × profondeur, 14-16 | 20 / 0 / 0 | 15 |
| `nature.arbre_mort(b, variant=0, hauteur=14.0, **params)` | 13-16 | 14 / 0 / 0 | 2 (coin NO) |
| `nature.rocher(b, variant=0, largeur=6.0, hauteur=4.0, **params)` | largeur × ≈ 0,7 largeur | 10 / 0 / 0 | 1 |
| `mobilier.toro(b, variant=0, echelle=1.0, lumiere=False, **params)` | ≈ 5,5 × echelle (v2 ≤ 2,5) | 12 / 1 / 0 (1) | 44 |
| `mobilier.lanterne_poteau(b, variant=0, hauteur=9.0, **params)` | 9 | 6 / 1 / 0 (0) | 38 |
| `mobilier.poteau_chochin(b, variant=0, hauteur=8.0, **params)` | 8 | 8 / 2 / 0 (0) | 10 |
| `mobilier.banc_parasol(b, variant=0, parasol=True, **params)` | 5 × 2 (ombrelle Ø 7) | 22 / 0 / 0 | 25 |
| `mobilier.tonneaux(b, variant=0, n=4, **params)` | ≤ 4 × 4, ≤ 4 | 2 + 3 n / 0 / 0 | 9 |
| `mobilier.cloture(b, variant=0, longueur=16.0, **params)` | longueur × 0,6, ≤ 3 | 2 + 0,75 L / 0 / 0 | 8 |
| `mobilier.komainu(b, variant=0, echelle=1.0, **params)` | ≈ 3 × 4, ≈ 5 × echelle | 18 / 0 / 0 | 4 |
| `mobilier.renard(b, variant=0, echelle=1.0, **params)` | ≈ 3 × 3, ≈ 5 × echelle | 18 / 1 / 0 | 4 |
| `mobilier.cimetiere(b, variant=0, largeur=14.0, profondeur=10.0, **params)` | largeur × profondeur, ≤ 5 | 70 / 6 / 0 (1) | 1 (coin NO) |

- **sakura** (`_sakura`, `rue-nuit2-a.png`) : tronc sombre `tronc` à 3 branches, 7-14 boules en 3 roses (`sakura_ombre`
  dessous et dedans, `sakura`, `sakura_claire` dessus) ; mauve la nuit, c'est voulu. Variantes 0-2 : silhouettes.
- **pin** : tronc en S de 3-5 `cyl_entre` ; 3-5 plateaux plats (`pin_ombre` dessous, `pin` / `pin_clair` dessus, studs) ;
  calottes de neige bosselées `neige` qui débordent de chaque plateau si `neige`.
- **prunier** : branches nues et tordues, disques de fleurs séparés (`prunier`, cœur `prunier_clair`), chacun avec une petite
  calotte de neige. **erable** : boules `momiji`. **bambou** : 5-9 cannes en deux verts à nœuds, feuilles en coins, bac bas.
  **arbre_mort** : tronc et branches nus `tronc` assombri. **rocher** : blocs empilés tournés, dessus moussu.
- **toro** (`_toro`) : v0 Kasuga (base à studs, fût, plateforme, 4 poteaux, foyer Neon `n_papier`, chapeau large + 2 coins,
  fleuron ; 12 pièces) ; v1 yukimi (bas, 3 pieds courbes, très large chapeau enneigé) ; v2 oki-dōrō (petite lanterne de
  sol ≤ 2,5). Lumière si `lumiere` (`lanterne`, portée 16 × echelle, luminosité 1,3).
- **lanterne_poteau** : poteau sombre de 9, `ellipsoid` Neon `n_doree` r 0,9 h 2,6, chapeau, base. **poteau_chochin** :
  poteau sombre à potence, v0 un chōchin, v1 deux.
- **banc_parasol** : banc de bois à drap rouge (`laque_rouge`, 5 × 2, h 1,5) ; v0 avec ombrelle rouge nodate-gasa (8 coins
  + mât, Ø 7, `collide=False`), v1 sans ombrelle. **tonneaux** : n tonneaux de saké `bois_clair` à cercles sombres et
  dessus `papier`, **sans inscription**. **cloture** : v0 palissade de bambou (yotsume-gaki, 1 + 3 par 4 studs), v1
  garde-corps laqué rouge (poteaux tous les 4, 2 lisses, chapeaux giboshi), ≤ 3 de haut.
- **komainu** : chien-lion de pierre `pierre` sur piédestal, assis, crinière en blocs ; v0 gueule ouverte, v1 fermée (une
  paire = v0 + v1). **renard** : renard blanc (`pierre` / `ivoire`) sur un piédestal à 3 gradins, queue en flamme, bavoir
  `laque_rouge`, un petit joyau Neon. Gardiens génériques, aucun personnage.
- **cimetiere** (coin hanté NO) : 3-5 tablettes sotoba à sommet cranté (planches `bois_clair` minces, vierges), petites
  tombes de pierre empilées, 2-3 feux follets Neon `n_onibi` (boule + flamme en coin) dont un porte la lumière `onibi`
  (portée 20, luminosité 1,2), lys rouges (coins minces `laque_rouge`, `collide=False`).

## 9. Intégrateur — `carte.py` et les poses de `plan.py`

L'ébauche de la conception (`carte.py` minimal, état au 4/12) construit déjà toute la carte avec des blocs provisoires
(`carte.poser`) : `$PY carte.py --stats` tourne. À vous de la finir, pendant et après les constructeurs :

1. **Sol** (STYLE § 4.F, `rue-nuit2-a.png`) : pelouse en damier de cases de 32 (`pelouse` / `pelouse_claire`, studs ; plus de
   lignes de grille) sans faces confondues (cases claires 0,02 plus hautes ou dalles découpées) ; trottoir intérieur en
   dalles de pierre deux tons (`dalle` / `dalle_claire`, 6-8 de long en travers) ; bordures d'1 en `bordure_rouge` /
   `pierre_sombre` 4 + 4 ; route `pave` à tirets `pierre_inlay` (1 × 6 tous les 16) et passages en bandes `pierre_inlay` ;
   trottoir extérieur en 3 bandes de planches (`planche` / `planche_claire`) ; sol de la couronne sombre ; esplanade :
   allée de dalles sur l'axe et cour de gravier (plan.ESPLANADE) ; mur de fond en pierre sombre à chaperon d'ardoise et
   rive (plus de bande vitrée) ; barrière invisible inchangée ; fonds de baie (`enduit`) derrière le katana et l'ombrelle
   seulement ; traces des parcelles discrètes (ou supprimées) ; repères inchangés.
2. **Couronne** : `couronne()` pose déjà le piton puis l'édifice (`CEINTURE[...]["socle"]`, `y0`) ; gardez cette mécanique.
3. **Ciel** (`ciel()`) : île, nuages, brumes, lanternes, guirlandes (bouts calculés dans l'âme des pièces : rayon « ame »
   du résultat, sinon 0,35 × diamètre), couronne lointaine ; `shadow=False` sur tout le ciel. Pas de lune en pièces
   (`meta()` sans « lune_ciel »).
4. **Mobilier** : plan.MOBILIER (clé « prov » = bloc provisoire). Liste blanche de la règle caméra déjà élargie aux arbres,
   bambous, bancs, lanternes, poteaux, grand torii, étang, kiosques, torii du centre ; ajustez-la, ne l'étendez pas aux
   bâtiments.
5. **Contrôles** (`verifications()`) : `fenetre_ile` et `visee_ile` (remplacent l'œuf) sont en place ; ajoutez le plafond
   de lumières par appel (`plan.lumieres_appel`) et par module (`plan.BUDGET_LUMIERES_MODULE`) dans « hors_budget » ;
   `faces_par_module` : rangez « Ciel/Onigashima » sous « onigashima ». `problemes` doit finir vide.
6. **Budgets** : à la fin, ≈ 21 000 pièces, ≤ 1 500 Neon, ≤ 400 transparentes, ≤ 160 lumières (plan.BUDGETS et
   BUDGET_FONCTION ; si un module dépasse, rééquilibrez avec lui, jamais en relevant le plafond de la carte).
7. **Rendus** : vues plan.VUES (capture1 et capture2 ne bougent jamais ; « ciel » et « onigashima » visent l'île) ;
   exports `.rbxm` / `-demo.rbxl` (place de démo de nuit, lune du moteur). Docs : README.md et OUTILS.md (chemins, nom
   CarteOnigashima), la partie technique seulement.
