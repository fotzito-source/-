# CONCEPTION — carte Onigashima (CarteOnigashima)

Directeur artistique, 4 décembre 2026. La carte d'Egghead (le jeu de l'utilisateur : pelouse, tapis en U, centre,
8 parcelles **vides**, couronne de bâtiments) devient une **ville japonaise de nuit sous l'île au crâne**. Même
géométrie au stud près (`plan.py`), nouveau décor. Bible : `SP/style/STYLE.md` ; fiches : `SPECS.md` ; règles :
`CONVENTIONS.md` (SP = `/tmp/claude-0/s/468800367381/scratchpad/oni`).

## 1. Intention

- Une ville de fête, chaude à hauteur d'homme, qui vit sous une menace froide : lanternes rouges, shoji, laque rouge
  au ras du sol ; au-dessus, un ciel indigo, une grande lune au nord, et **Onigashima**, île de roche sombre couronnée
  d'un crâne d'oni cornu aux yeux orange, prise dans des rubans de flammes violettes, qui regarde le joueur.
- « Un peu plus terrifiant » : 85-90 % de chaque image en tons froids (indigo, violet, ardoise) ; les seuls grands
  points chauds du ciel sont les yeux et la bouche du crâne. Jamais de gore, jamais de noir boueux : un monde de
  jouet lisible sur un téléphone (règles de nuit R1-R7, `palette.py`).
- Saveur One Piece / Wano : proportions exagérées (toits lourds aux bouts relevés en cornes ivoire, lanternes
  énormes), aplats d'estampe, nuages en volutes, une touche d'hiver (neige sur les pins et un toit sur quatre à
  l'ouest et au nord). Éléments génériques seulement (aucun texte, emblème ni personnage).

## 2. Composition

| Couche (vue de l'apparition, vers le nord) | Contenu | Élévation |
|---|---|---|
| L0 | damier de la pelouse, tapis laqué noir à chevrons d'or et liserés orange | < 0° |
| L1 | fronts de rue chauds à gauche et à droite (rang 1, 16-32 de haut) | |
| L2 | couronne haute (115-250) : pitons à pagodes, donjons, tours de guet, amas à cascades, fenêtres en colonnes ; elle monte vers les deux tours de la fenêtre (240-245 à x ±106) | ≤ 17,8° |
| L3 | la fenêtre nord : le sanctuaire de l'esplanade (≤ 75, toits larges et bas), une bande de brume derrière | ≤ 5° |
| L4 | l'île : dessous 9,2°, rebord 17°, yeux 20,6°, cornes 28° ; la lune derrière la corne ouest | 9-28° |
| L5 | nuages en volutes et couronne de falaises lointaines, dans la brume violette | |

- **Humeurs des côtés** (`palette.ZONES`) : est = ville marchande et portuaire (machiya, auberges, guirlandes, le
  **katana planté**) ; ouest = montagne et temples (amas à cascades, temples sur pilotis, neige, l'**ombrelle
  rouge**) ; nord = rempart de pitons et sanctuaire sous l'île ; sud = ville-château, la plus chaude (donjons, la
  **grande porte**), celle à laquelle le joueur tourne le dos pour faire face à la menace.
- **Coins** : NE donjon à 5 étages (245) ; SE donjon (232) ; SO la plus haute pagode sur piton (250) ; NO le **coin
  hanté** : pagode en ruine sur un piton sombre, arbres morts, tombes, feux follets bleus.
- **Silhouettes** : tout sommet est couronné (toits empilés, flèches, pointes de roche) ; voisins à 10 % d'écart de
  hauteur au moins ; rien de haut derrière le crâne vu de l'apparition (nuages sur les côtés, couronne lointaine à
  |x| ≥ 360 au nord).
- **Accents** : chaud = lanternes, shoji, laque, guirlandes, cerisiers (0-40 de haut, fronts de rue) ; effrayant =
  yeux, bouche, rubans, éclairs, pitons sombres, coin hanté (haut et loin).

| Vue (`plan.VUES`) | Ce qu'elle montre |
|---|---|
| joueur | fronts chauds qui convergent vers la fenêtre ; au-dessus du sanctuaire, le dessous de l'île à lanternes, le ruban bas, les yeux 3° sous le haut du cadre |
| ciel, onigashima | l'île entière (lune en haut à gauche, ruban haut au-dessus des cornes) ; l'île de près depuis l'esplanade |
| capture1, capture2 | damier, tapis, deux fronts de rue, couronne à fenêtres et brumes ; l'île effleure le bord haut |
| rue, coin, nord | rangées de lanternes et guirlandes ; donjon NE et sa brume ; la ville-château du sud |
| esplanade | torii, étang, pont rouge, sanctuaire, et le crâne juste au-dessus : la vue proche la plus effrayante |
| centre, aerienne, aerienne_sud, plan_carte | centre chaud ; la couronne illuminée dans les falaises lointaines ; couleurs du sol |

## 3. Plan des modules

![plan](/tmp/claude-0/s/468800367381/scratchpad/oni/conception/plan_conception.png)

`SP/conception/plan_conception.png` (nord en haut) : chaque emplacement coloré par module ; cercle gris = piton
(`falaises.piton`) sous un édifice ; cône jaune = visage de l'île vu de l'œil (±6°).

| Module (propriétaire) | Contenu | Poses |
|---|---|---|
| `onigashima.py` (île) | l'île au crâne, variante 1 (katana et éclairs) en (0, 365, -1000), yaw 180, F 170 | 1 |
| `ciel.py` (1) | nuages en volutes, bandes de brume (sous l'île, derrière le nord, à la taille d'une pièce sur trois), lanternes volantes, couronne lointaine, guirlandes | 8 + 15 + 6 groupes + 36 massifs + 7 |
| `falaises.py` (2) | pitons (socles), amas rocheux à cascades, repères katana (est) et ombrelle (ouest), étang au pont de l'esplanade | 17 + 5 + 2 + 1 |
| `edifices.py` (3) | pagodes (5 / 7 / 3 toits, ruine), donjons, tours de guet, temples sur pilotis, sanctuaire de l'esplanade | 20 + 7 + 8 + 3 + 1 |
| `maisons.py` (4) | machiya, kura, auberges, connecteurs, passages de sanctuaire, grande porte du sud | 34 + 12 + 11 + 66 + 5 + 1 |
| `centre.py`, `tapis.py` (5) | tapis, stand (yatai), tronc à offrandes, masque d'oni, tableau d'ema, podium, apparition, torii (et grand torii), kiosques | 1 + 10 |
| `nature.py`, `mobilier.py` (6) | cerisiers, pins enneigés, pruniers, érables, bambous, arbres morts, rocher ; lanternes, bancs à ombrelle, tonneaux, clôtures, komainu, renards, cimetière | 191 objets |
| intégrateur | `carte.py` (sol, mur de fond, limites, ciel, mobilier, contrôles), poses de `plan.py` | |

## 4. Repères clés

- **Île** : `plan.ONIGASHIMA` (0, 365, -1000), yaw 180, F = 170, variante 1 ; enveloppe `plan.ILE_ENVELOPPE` (corps ±264,
  rubans ±340, y 203,5 → 640, visage z ≈ -949). **Lune** : celle du moteur (az 350, él. 28, Ø 18°), aucune pièce.
- **Esplanade** : sanctuaire 100 × 60 au fond (z -490 → -550, ≤ 75), grand torii H 46 en (0, -414), étang au pont
  (-84, -446), 4 lanternes, komainu, cerisiers et pruniers ; guirlande torii → sanctuaire (44 au plus bas).
- **Visée** (`plan.VISEE_ILE`, contrôlée par `carte.verifications()["visee_ile"]`) : bâtiments de la fenêtre |x| < 70
  ≤ 100 ; dessous du corps de l'île ≥ 9,0° ; rien dans le cône du visage (|az| ≤ 6°, él. 15-25°) ; monument ≤ 20.
  Ébauche : bâtiments 5,0°, île (rubans) 7,8°, aucun masque du visage.

## 5. Budgets (plan.BUDGETS ; carte ≤ 24 000 / 1 500 / 400, ≤ 160 lumières)

| Module | Pièces | Neon | Transparentes | Lumières |
|---|---|---|---|---|
| carte (sol, murs, repères) | 2 800 | 20 | 60 | 0 |
| onigashima | 900 | 180 | 6 | 5 |
| ciel | 1 200 | 300 | 60 | 0 |
| falaises | 2 800 | 110 | 20 | 28 |
| edifices | 5 400 | 270 | 20 | 20 |
| maisons | 4 600 | 330 | 10 | 48 |
| tapis + centre | 1 400 | 110 | 12 | 9 |
| nature | 1 300 | 10 | 10 | 0 |
| mobilier | 1 700 | 120 | 20 | 22 |
| **Total des plafonds** | **22 100** | **1 450** | **218** | **132** |

But réel ≈ 21 000 pièces. Plafonds par appel : `plan.BUDGET_FONCTION`, `plan.LUMIERES_FONCTION`.

## 6. Ébauche (validation des masses)

`$PY carte.py --stats` construit la carte avec des blocs provisoires (430 à l'ébauche, l'île déjà construite) ; rendus
d'ébauche 960 × 540, 12 échantillons, nuit : `SP/conception/{capture1,joueur,ciel,aerienne}-ebauche.png`, planche
`SP/conception/planche_ebauche.png`. Constats : la couronne ferme bien la pelouse, la ligne de toits varie, l'île flotte
au-dessus de la fenêtre nord avec la lune derrière la corne ouest et effleure le haut de capture1 ; les tours de la
fenêtre ont été écartées à x ±106 pour sortir du cône du visage.
