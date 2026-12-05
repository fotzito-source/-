# Carte Onigashima : ville japonaise de nuit en studs sous l'île au crâne, pour un jeu Roblox à parcelles et tapis roulant

Carte complète d'un **nouveau jeu** (pas une zone du couloir « Volez un œuf ») : un jeu « Steal a … » avec 8 parcelles
de joueurs et un tapis roulant au centre. La **forme et la taille** sont celles du jeu des deux captures envoyées
(pelouse, trottoirs, route, tapis en U, stand, machine, monument, podium, parcelles, couronne de bâtiments), comme la
carte « île du futur » (`roblox/carte-egghead`) qu'elle remplace ; seul l'habillage change. C'est maintenant une
**ville japonaise traditionnelle de nuit**, un peu plus effrayante, sous une **île de roche flottante couronnée d'un
crâne d'oni cornu** aux yeux ardents, prise dans des rubans de flammes violettes (inspirée d'Onigashima et du pays de
Wano, comme demandé ; la carte elle-même ne contient aucun nom, emblème ni personnage). C'est du
décor : aucun script de jeu. **Tout le sol est en studs.** Les **8 parcelles restent vides** : vous y construirez
les bases ; des repères invisibles les marquent.

`CarteOnigashima` n'est qu'un nom de fichier interne, jamais affiché aux joueurs (Onigashima, « l'île des démons »,
est l'île du conte de Momotarō ; voir plus bas pour le renommer avant de publier).

![Vue du joueur à l'apparition](rendus/joueur.png)

| Vue | Fichier |
|---|---|
| Ce que voit le joueur à l'apparition (caméra Roblox par défaut) : fronts de rue chauds, sanctuaire, dessous de l'île, yeux du crâne | [`rendus/joueur.png`](rendus/joueur.png) |
| L'île entière vue de l'apparition, la lune derrière la corne ouest | [`rendus/ciel.png`](rendus/ciel.png) |
| L'île de près depuis l'esplanade | [`rendus/onigashima.png`](rendus/onigashima.png) |
| Même caméra que vos deux captures | [`rendus/capture1.png`](rendus/capture1.png), [`rendus/capture2.png`](rendus/capture2.png) |
| Esplanade nord : grand torii, étang au pont rouge, sanctuaire, et le crâne au-dessus | [`rendus/esplanade.png`](rendus/esplanade.png) |
| La route est vue de la chaussée : lanternes, front de rue, katana planté, l'île au bout | [`rendus/rue.png`](rendus/rue.png) |
| Le donjon de l'angle nord-est, ses rangées de fenêtres et la brume à sa taille | [`rendus/coin.png`](rendus/coin.png) |
| Pendant de la capture 1, vers le sud : la ville-château et sa grande porte | [`rendus/nord.png`](rendus/nord.png) |
| Pièces du centre : échoppe de vente, tronc à offrandes, apparition, masque d'oni, podium | [`rendus/centre.png`](rendus/centre.png) |
| Vues d'ensemble : la couronne illuminée dans les falaises lointaines, l'île au nord | [`rendus/aerienne.png`](rendus/aerienne.png), [`rendus/aerienne_sud.png`](rendus/aerienne_sud.png) |
| Plan de la carte vu de dessus (le nord en haut) | [`rendus/plan_carte.png`](rendus/plan_carte.png) |

Les rendus sont de nuit, comme la place de démonstration (lune au nord, brume violette, halo des Neon, lumières
des lanternes). Comparés à vos captures, le tapis, le stand, la machine, les bords de la pelouse, les trottoirs, la
route et la ligne des façades tombent aux mêmes endroits ; les bases des joueurs et l'interface n'existent que dans
la référence : ici, les parcelles sont vides et attendent vos bases.

## Ce qu'il y a dans la carte

1. **Le sol** (groupes `Sol`, `Trottoirs`, `Routes`) : pelouse en **damier** de cases de 32 (deux verts sombres,
   lisibles de nuit) ; trottoir intérieur en **dalles de pierre** deux tons, 0,4 plus haut ; bordures d'1 stud
   **rouge laqué et pierre sombre** (4 + 4) ; route **pavée** à tirets de pierre claire et deux passages de pierre
   (routes est et ouest) ; trottoir extérieur en **trois bandes de planches** ; sol de pierre sombre sous la couronne.
2. **Le tapis roulant** (`Tapis`) : un U ouvert vers le nord, comme dans la référence. Bande de **laque noire** à
   studs en léger creux, **chevrons d'or** tous les 8 dans le sens du flux, bordures de laque rouge à fin liseré
   Neon orangé, têtes nord sans rien de haut. Flux : on descend la voie ouest vers le sud, on fait demi-tour d'ouest
   en est, on remonte la voie est. Chaque pièce de la bande porte les attributs `Troncon`, `FluxX` et `FluxZ` (sens
   du flux) pour scripter le défilement, par exemple
   `part.AssemblyLinearVelocity = Vector3.new(part:GetAttribute("FluxX"), 0, part:GetAttribute("FluxZ")) * vitesse`.
3. **Le centre, dans le U** (`Centre`, un sous-modèle par pièce), du sud au nord : **charrette-échoppe** (yatai) à
   petit toit violet, noren unis et lampions, devant elle la **zone de vente** en gravier bordé de laque rouge ;
   **tronc à offrandes** sous une cloche dans un petit portique ; **plaque d'apparition** de pierre à anneau d'or (repère `Spawn`) ;
   **masque d'oni de pierre** aux yeux peints sur un socle à gradins (le monument, 20 de haut au plus : il répond
   au crâne du ciel à l'échelle humaine, seul visage aux yeux qui brillent) et le **tableau d'ema** des quêtes
   (cadre de laque rouge, face de papier clair, plaquettes vierges) ; **podium octogonal** de pierre Ø 38
   dont le **centre (Ø 20) reste libre** pour la statue « meilleure unité du serveur » de votre jeu ; au nord, un
   **torii rouge** à deux grands lampions et deux **kiosques hexagonaux** à toit retroussé contre les voies.
4. **La couronne** (`Tours`, un sous-modèle par emplacement), tout autour de la route :
   - **front de rue continu et chaud** : maisons-boutiques (machiya) à auvents, lampions et noren unis, entrepôts
     (kura), maisons de thé et auberges à balcon laqué, passages de sanctuaire à torii, petits murs dobei ; schémas de
     façade alternés, toits violets ou d'ardoise aux coins relevés en cornes ivoire, neige sur un toit sur quatre à
     l'ouest et au nord ;
   - derrière, les **pièces hautes** (115 à 250) : pagodes sur des pitons rocheux, donjons sur leurs murs de pierre,
     tours de guet, amas rocheux à cascades, temples sur pilotis ; chaque côté a son humeur (est : ville marchande et
     son **katana géant planté** ; ouest : montagne et temples, l'**ombrelle rouge** ; nord : rempart de pitons ; sud :
     ville-château et sa **grande porte**) ;
   - aux quatre angles, les plus hautes : donjons à cinq étages (NE, SE), la plus haute pagode sur piton (SO) et le
     **coin hanté** (NO) : pagode en ruine sur un piton sombre, avec tombes, arbres morts et feux follets bleus au
     carrefour ;
   - un mur de fond de pierre sombre à chaperon d'ardoise, des murs dobei autour des cours d'angle, et une
     **barrière invisible** (`Tours/Limites`, 8 blocs, de 0,4 à 40 de haut) sur la ligne des façades : on ne passe
     pas dans les coulisses de la couronne.
5. **L'esplanade nord** : un renfoncement de la couronne au bout de l'axe. Allée de dalles sur l'axe, cour de
   gravier, **grand torii** à corde shimenawa, lanternes de pierre, chiens-lions gardiens, **étang au pont rouge** en
   dos d'âne et à fontaine, cerisiers et pruniers ; au fond, le **sanctuaire** large et bas, symétrique, qui « pointe »
   vers le crâne ; une guirlande de lampions va du torii au sanctuaire.
6. **Le ciel** (`Ciel`) : **l'île au crâne** au nord, au-delà de l'esplanade (bouche à y 365, z -1 000) : falaises
   de roche sombre, crâne cornu aux yeux orange et à la bouche rougeoyante, rangées de lanternes sous la racine,
   pagodes des épaules, katana et éclairs, rubans de flammes violettes ; autour, des **nuages en volutes**, des
   **bandes de brume** violettes à crochet (sous l'île, derrière la couronne nord, à la taille de quatre pièces
   hautes), des **lanternes volantes**, des **guirlandes de lampions** entre les pièces hautes et une **couronne de
   falaises lointaines** (mesas, pics, cascades, un cône enneigé au sud-ouest). La lune est celle du ciel de Roblox
   (au nord, derrière la corne ouest vue de l'apparition). Rien de ce qui vole ne projette d'ombre.
7. **Le mobilier et la nature** (`Mobilier`) : lanternes de pierre (tōrō ; toutes celles du trottoir intérieur éclairent), lanternes sur
   poteau le long des planches, poteaux à lampions aux passages et aux écarts, bancs à ombrelle rouge, tonneaux de
   saké sans inscription, garde-corps laqués, renards et chiens-lions gardiens ; cerisiers, pins enneigés, pruniers,
   érables, bambous, arbres morts du coin hanté.

## Dimensions (studs)

| Élément | Valeur | Réglage dans `plan.py` |
|---|---|---|
| Emprise au sol (couronne comprise) | **702 × 1 019** : x -351 → 351, z -572 (fond de l'esplanade) → 447 | `COURONNE_*`, `FOND_Z` |
| Pelouse | **410 × 637** : \|x\| ≤ 205, z -336 → 301 ; damier de cases de 32 | `PELOUSE_X`, `PELOUSE_Z_SUD`, `PELOUSE_Z_NORD` |
| Trottoir intérieur | **12** (\|x\| 205 → 217 ; z 301 → 313 et -336 → -348), dessus à 0,4 ; dalles de 11 × 8 | `TROTTOIR_INT_*` |
| Route | **36**, deux voies de 18 (\|x\| 217 → 253 ; z 313 → 349 et -348 → -384) | `ROUTE_*` |
| Trottoir extérieur | **18** (\|x\| 253 → 271 ; z 349 → 367 et -384 → -402), dessus à 0,4 ; trois bandes de planches de 6 | `TROTTOIR_EXT_*` |
| Couronne | façades en \|x\| = 271, z = 367 (sud) et z = -402 (nord) ; 80 de profondeur | `ALIGNEMENT_*`, `COURONNE_PROFONDEUR` |
| Esplanade nord | \|x\| < 140, z -402 → -490 ; allée \|x\| < 6, cour de gravier \|x\| < 40 | `ESPLANADE_X`, `ESPLANADE_Z`, `ESPLANADE` |
| Tapis | bande de **16** (bordure 3 + tapis 10 + bordure 3) ; voies en x = ±48,5 ; têtes en z = -294 ; demi-tour de z 258,5 à 294,3 ; dessus de la bande 0,6, des bordures 1,0 | `TAPIS_*` |
| Parcelles (8, vides) | **110 (x) × 102 (z)** chacune, \|x\| 81 → 191 (centres x = ±136), rangées z = 216, 72, -72, -216 (pas de 144, écart de 42) | `PARCELLE_*`, `RANGEES_Z` |
| Bandes d'entrée des parcelles | **16 × 102** côté tapis, \|x\| 65 → 81 | `ESCALIER_X_EXT` |
| Allées libres | \|x\| 56,5 → 81, entre le tapis et les parcelles | `COULOIRS_MARCHE` |
| Couronne : emplacements | 175 : 138 au rang 1 (front de rue), 33 pièces hautes au rang 2 (17 sur un piton), 4 angles | `RANG1`, `RANG2`, `COINS` → `CEINTURE` |
| Hauteurs | front de rue 14 → 32 (tours de baie 75 → 92) ; pièces hautes 120 → 210 ; tours de la fenêtre nord 116 et 120 (sous le dessous de l'île vu de l'apparition) ; angles 232 → 250 ; sanctuaire ≤ 75 | `CEINTURE` |
| L'île | bouche à (0 ; 365 ; -1 000), visage tourné vers la carte ; corps ±264, rubans ±340, de y 203,5 (pointes de la racine) à 640 (cornes) | `ONIGASHIMA`, `ILE_ENVELOPPE` |

L'**origine** du modèle (son pivot) est le **centre de jeu, au niveau du sol** : milieu du tapis et du bloc des
8 parcelles, y = 0 sur le dessus de la pelouse. +X = est (droite de la capture 1), +Z = sud (vers la caméra de la
capture 1), nord = -Z. Comme dans la référence, la pelouse va 35 studs plus loin au nord qu'au sud.

## Les parcelles (vides) et les repères

Les 8 parcelles et leurs bandes d'entrée ne contiennent **que la pelouse** : rien d'autre entre y 0,3 et 80
(vérifié), et rien de solide dans les allées entre le tapis et les parcelles. Le groupe facultatif
`TracesParcelles` (équerres d'or aux coins, liseré et contour de la bande d'entrée en pierre claire, au ras du sol) aide à les voir :
supprimez-le quand vos bases sont posées.

Le dossier `CarteOnigashima.Reperes` contient 41 repères invisibles (transparence 1, sans collision, détectables
par `Touched` et les raycasts). Les repères de zone (parcelles, entrées, zone de vente, têtes du tapis) ont 8 de haut,
le bas au sol (sur la bande pour les têtes du tapis) ; les autres ont 1 de haut.

| Repère | Où (x ; z) | À quoi il sert |
|---|---|---|
| `Spawn` | (0 ; 205), 8 × 8, regard vers le nord | apparition générale (le `SpawnLocation` de la place de démo y est posé) |
| `Parcelle_W1` … `Parcelle_W4`, `Parcelle_E1` … `Parcelle_E4` | emprises complètes 110 × 102 ; W = ouest, E = est, rangée 1 = sud | poser une base ; l'**avant** du repère (`LookVector`) **regarde le tapis** (E : yaw 90, W : yaw 270) |
| `Entree_W1` … `Entree_E4` | bandes 16 × 102 entre la parcelle et l'allée (\|x\| 65 → 81) | rampe, escalier ou porte de la base ; détecter qu'un joueur entre |
| `Apparition_W1` … `Apparition_E4` | (±62 ; rangée), regard vers la parcelle | faire réapparaître un joueur devant sa base |
| `Tapis_Debut` | tête ouest (-48,5 ; -290), regard vers le sud | là où les objets apparaissent sur le tapis |
| `Tapis_01` … `Tapis_08` | sommets de l'axe du tapis **dans le sens du flux**, posés sur la bande (y 0,6) : 01 (-48,5 ; -294) tête ouest → 02 (-48,5 ; 258,5) → 03 (-40,5 ; 276,3) → 04 (-28,75 ; 286,3) → 05 (28,75 ; 286,3) → 06 (40,5 ; 276,3) → 07 (48,5 ; 258,5) → 08 (48,5 ; -294) tête est | trajet des objets, de point en point |
| `Tapis_Fin` | tête est (48,5 ; -290), regard vers le nord | là où les objets disparaissent |
| `Vente` | échoppe de vente (-16,5 ; 244,5), 28 × 24 | PNJ ou `ProximityPrompt` de vente |
| `ZoneVente` | demi-disque de rayon 20 centré en (-15 ; 245), ouvert vers le nord : boîte 40 × 20 | savoir si un joueur est dans la zone de vente |
| `Machine` | (25 ; 240), 12 × 10 | la machine du jeu (le tronc à offrandes) |
| `Monument` | (0 ; 126), 34 × 36 | PNJ des quêtes (le masque d'oni) |
| `Quetes` | (14 ; 151), 12 × 4 | tableau des quêtes ; le texte reste dans l'interface du jeu |
| `Vitrine` | (0 ; 35,5), podium Ø 38 | statue « meilleure unité du serveur », au centre libre (Ø 20) |

**Poser une base sur une parcelle.** Construisez la base avec son entrée vers -Z et son pivot au centre de son
emprise, au sol. Le `CFrame` d'un repère est au centre de sa boîte, donc 4 studs au-dessus du sol :

```lua
local reperes = workspace.CarteOnigashima.Reperes
local rep = reperes.Parcelle_E1
base:PivotTo(rep.CFrame * CFrame.new(0, -rep.Size.Y / 2, 0))   -- entrée tournée vers le tapis
```

Les bases de l'est et de l'ouest sont alors des copies tournées d'un demi-tour, comme dans la référence. Avec
`StreamingEnabled`, un LocalScript ne reçoit que les repères proches : lisez-les depuis un script serveur (ou avec
`WaitForChild`).

## Importer dans Roblox Studio

**Tester tout de suite :** ouvrir `export/CarteOnigashima-demo.rbxl` (File › Open from File), puis Play. On apparaît
sur la plaque de pierre, face au nord, au sanctuaire et à l'île au crâne.

**Dans votre jeu :**
1. Explorer › clic droit sur `Workspace` › **Insert from File…** › `export/CarteOnigashima.rbxm` (ou glisser le
   fichier dans la fenêtre de Studio).
2. Placer la carte, dans la barre de commande : `workspace.CarteOnigashima:PivotTo(CFrame.new(0, 0, 0))` (le pivot
   est le centre de jeu au sol). **Baseplate** : le dessus du sol est à y = 0, comme celui de la Baseplate par
   défaut ; supprimez la Baseplate, ou posez la carte plus haut (`CFrame.new(0, 2, 0)`) et montez d'autant votre
   `SpawnLocation`.
3. **Streaming** : la carte est prête pour `StreamingEnabled`. Le modèle `Ciel` (l'île, les nuages, les brumes, les
   lanternes volantes, les guirlandes, les falaises lointaines : pièces sans collision) est réglé en
   **`ModelStreamingMode = Persistent`** : il est toujours envoyé au client, sinon l'île, à plus de 1 000 studs du
   sud de la carte, disparaîtrait du ciel. La place de démo porte aussi `StreamingTargetRadius` à 1 200.
4. **Studs** : intégrés à Roblox (matériau `Plastic` + `SurfaceType.Studs` sur les faces du dessus), aucune image à
   importer. Texture HD facultative : téléversez `textures/stud.png`, puis
   `require(workspace.CarteOnigashima.Outils.AppliquerStuds)("rbxassetid://VOTRE_ID")` ;
   `{ mode = "materiau" }` en second argument crée à la place le MaterialVariant `StudsCarte` ;
   `require(...)(nil)` revient aux studs intégrés.
5. **Éclairage de nuit** : la place de démo est réglée pour une nuit inquiétante mais lisible (`Lighting` en
   `Future`, `ClockTime` 21,5 et `GeographicLatitude` -36,5 : grande lune au nord, derrière la corne ouest du crâne
   vue de l'apparition ; ambiances violettes jamais noires ; `Atmosphere` violette ; `BloomEffect` qui fait rayonner
   les Neon). Le modèle apporte ses PointLight (lanternes, fenêtres, yeux du crâne) mais pas l'éclairage : copiez
   les réglages de `Lighting` et ses enfants (`CielNuit`, `Atmosphere`, `Couleurs`, `Lueur`) de la place de démo
   dans votre jeu (réglages livrés : `OutdoorAmbient` (100, 92, 150), `ExposureCompensation` 0,3). Plus effrayant :
   baissez `OutdoorAmbient` (80, 70, 135) et `ExposureCompensation` (0) ; plus lisible : montez `OutdoorAmbient`
   (110, 100, 168).
6. **Avant de publier, renommez le modèle** `CarteOnigashima` en un nom neutre, par exemple **`IleDesDemons`** :
   c'est le seul nom propre du fichier. Adaptez ensuite les chemins (`workspace.IleDesDemons:PivotTo(…)`,
   `workspace.IleDesDemons.Reperes`…).

## Pièces, lumières et performances

| Groupe | Pièces |
|---|---|
| `Tours` (couronne : front de rue, pièces hautes et leurs pitons, angles, mur de fond, murs d'angle, fonds de baie, barrière invisible) | 11 434 |
| `Mobilier` (lanternes, bancs, gardiens, arbres, étang de l'esplanade, grand torii) | 2 743 |
| `Ciel` (l'île, nuages, brumes, lanternes volantes, guirlandes, falaises lointaines) | 1 457 |
| `Trottoirs` (dalles, planches, bordures) | 1 016 |
| `Centre` (pièces du U) | 466 |
| `Sol` (rangé en blocs de 64 × 64) | 430 |
| `Tapis` | 383 |
| `Routes` | 200 |
| `TracesParcelles` (facultatif) | 88 |
| `Reperes` (invisibles) | 41 |
| **Total** | **18 258** |

| Module (fichier) | Pièces | Neon | Transparentes | Lumières | Plafonds (pièces / Neon / transp. / lumières) |
|---|---|---|---|---|---|
| `carte.py` (sol, murs, limites, repères) | 1 833 | 0 | 0 | 0 | 2 800 / 20 / 60 / 0 |
| `assets/onigashima.py` | 738 | 157 | 5 | 5 | 900 / 180 / 6 / 5 |
| `assets/ciel.py` | 719 | 292 | 0 | 0 | 1 200 / 300 / 60 / 0 |
| `assets/falaises.py` | 1 997 | 99 | 5 | 27 | 2 800 / 110 / 20 / 28 |
| `assets/edifices.py` | 5 211 | 262 | 0 | 17 | 5 400 / 270 / 20 / 20 |
| `assets/maisons.py` | 4 333 | 330 | 0 | 47 | 4 600 / 330 / 10 / 48 |
| `assets/tapis.py`, `assets/centre.py` | 885 | 48 | 0 | 9 | 1 400 / 110 / 12 / 9 |
| `assets/nature.py` | 918 | 0 | 0 | 0 | 1 300 / 10 / 10 / 0 |
| `assets/mobilier.py` | 1 624 | 106 | 0 | 21 | 1 700 / 120 / 20 / 22 |

- 1 294 pièces Neon, 10 transparentes (5 en verre), 380 ellipsoïdes (une `Part` + un
  `SpecialMesh` Sphere chacun) ; plafonds de la carte : 24 000 pièces, 1 500 Neon, 400 transparentes.
- **144 lumières** (`PointLight`, sans ombres) sur 160 permises : lanternes des boutiques, lanternes de pierre
  (une sur deux le long du trottoir intérieur), fenêtres basses des pièces hautes, lanternes au pied des pitons,
  pièces du centre, sanctuaire, fontaine de l'étang, feux follets du coin hanté, yeux et bouche du crâne. Le Neon
  brille sans éclairer ; les lumières font les flaques chaudes au sol et sur les façades.
- 10 109 pièces sans collision (décor fin, Neon, hauteurs, tout le ciel) : moins de calcul physique. Ce que
  les joueurs touchent (socles, marches, troncs, murs du front de rue, ponts) a une collision franche.
- Aucune face confondue (pas de scintillement), aucune pièce de moins de 0,1 stud, rien qui flotte par erreur : ce
  qui est en l'air (l'île, les nuages, les brumes, les lanternes volantes, les guirlandes) l'est exprès.
- Rien de large entre 5 et 40 studs au-dessus des zones où l'on marche (la caméra Roblox ne saute pas) : seuls
  les arbres, les ombrelles, les torii, les kiosques et l'étang au pont y ont droit ; lanternes volantes et brumes
  sont à 45 ou plus, les guirlandes à 40 ou plus.

## Contrôles

- `python carte.py --stats` : 18 258 pièces, aucun bloc provisoire, liste `problemes` vide : parcelles et bandes
  d'entrée vides, allées libres, hauteur libre de 40 au-dessus des zones de marche, rien devant la ligne des façades
  (1,5 de saillie au plus entre 8 et 40 de haut), repères des parcelles conformes au plan, sol entièrement à studs,
  aucune face confondue (le sol vérifié même entre pièces de même teinte), budgets par appel, par module et pour la
  carte (pièces, Neon, transparentes et lumières).
- Visée de l'île depuis l'œil d'apparition (0 ; 8 ; 217,5) : les bâtiments de la fenêtre nord montent à
  4,36° au plus, le dessous du corps de l'île commence à 9,14° (9° exigés) ; les pièces hautes dans le cône du corps de l'île (les
  deux tours de la fenêtre) restent sous cette ligne ; rien d'autre que l'île
  dans le cône du visage (azimut ±6°, élévation 15-25°) ; le masque d'oni du monument reste sous 20 de haut.
- Export Lune relu : chaque pièce du `.rbxm`, du `.rbxmx` et de la place est comparée à sa ligne de `parts.json`
  (classe, taille, position, rotation, matériau, transparence, collision, `SpecialMesh`), chaque `PointLight`
  aussi ; pivot à l'origine ; `Ciel` en Persistent ; `SpawnLocation` sur le repère `Spawn` ; éclairage de nuit relu.

## Fichiers

| Fichier | Rôle |
|---|---|
| `plan.py` | **Toutes les cotes** : bandes du sol, tapis, centre, parcelles, couronne (rang 1, rang 2, coins, socles), ciel, mobilier, repères, vues, budgets |
| `carte.py` | Assemble la carte (sol, couronne, ciel, mobilier, repères), contrôles (`--stats`), export Lune sans Blender (`--export`) |
| `assets/onigashima.py` | L'île au crâne : visage, yeux, bouche, dents, cornes, falaises, racine à lanternes, pagodes des épaules, rubans de flammes, katana et éclairs |
| `assets/ciel.py` | Nuages en volutes, bandes de brume, lanternes volantes, couronne de falaises lointaines, guirlandes de lampions |
| `assets/falaises.py` | Pitons rocheux (socles des pièces hautes), amas rocheux à cascades, katana planté, ombrelle rouge, étang au pont |
| `assets/edifices.py` | Pagodes, donjons, tours de guet, temples sur pilotis, sanctuaire de l'esplanade, tours de baie |
| `assets/maisons.py` | Front de rue : machiya, kura, maisons de thé et auberges, murs et ruelles, passages de sanctuaire, grande porte |
| `assets/tapis.py`, `assets/centre.py` | Tapis roulant ; échoppe de vente, tronc à offrandes, masque d'oni, tableau d'ema, podium, apparition, torii, kiosques |
| `assets/nature.py`, `assets/mobilier.py` | Cerisiers, pins enneigés, pruniers, érables, bambous, arbres morts, rocher ; lanternes, bancs, tonneaux, clôtures, gardiens, tombes |
| `assets/exemple.py`, `assets/test_primitives.py` | Asset de référence et vitrine des formes du kit (outillage) |
| `kit.py`, `palette.py`, `textures.py` | Kit en Parts Roblox (formes rondes, lumières), palette de nuit et schémas de couleurs, texture stud |
| `blender_scene.py`, `rendu.py`, `apercu.py` | Scène Blender (nuit par défaut), rendus et exports de la carte, aperçu d'un asset |
| `roblox_export.luau` | Conversion en fichiers Roblox avec [Lune](https://github.com/lune-org/lune), place de démo de nuit, relecture et contrôles |
| `CONCEPTION.md`, `CONVENTIONS.md`, `SPECS.md`, `OUTILS.md` | Intention et composition, règles, fiches des modules, mode d'emploi des outils |
| `export/` | `CarteOnigashima.rbxm` (modèle), `CarteOnigashima-demo.rbxl` (place de démo), `CarteOnigashima.blend` (scène Blender, non suivie par git) |

## Régénérer

```bash
cd roblox/carte-onigashima
python3.13 -m venv .venv && .venv/bin/pip install bpy==5.2.3 numpy pillow     # Lune 0.10 dans le PATH pour l'export
.venv/bin/python carte.py --stats                       # build/parts.json + tous les contrôles, sans Blender
.venv/bin/python carte.py --export /tmp/essai           # export Roblox seul (Lune), sans Blender
.venv/bin/python apercu.py assets.edifices:pagode --variant 0 --res 1200x675 --samples 12   # aperçu d'un asset, de nuit
.venv/bin/python rendu.py --rapide --sans-export --vues capture1,joueur,ciel   # rendus de contrôle (moitié de taille)
.venv/bin/python rendu.py --res 1600x900 --echantillons 16 \
    --vues joueur,ciel,onigashima,esplanade,rue,coin,nord,centre,aerienne,aerienne_sud
                                                        # rendus finaux + export/ (.blend, .rbxm, -demo.rbxl ; .glb, .rbxmx)
.venv/bin/python rendu.py --sans-export --echantillons 16 --vues capture1,capture2,plan_carte
                                                        # à leur format : 2000 × 1077, 2000 × 1050, 1200 × 1500
.venv/bin/python rendu.py --sans-rendu                  # export seul : .blend, .glb, puis .rbxm, .rbxmx, -demo.rbxl
```

Les rendus sont de nuit par défaut (`plan.AMBIANCE`) ; `--ambiance jour` montre les formes et les couleurs en plein
jour. Le fichier `export/CarteOnigashima.blend` est ignoré par git : `rendu.py --sans-rendu` le recrée (avec les
autres exports). Une correction du plan (une cote, une hauteur, une variante, une position) se fait dans `plan.py`
seulement : tout le reste suit. Un asset absent ou en erreur est remplacé par un bloc provisoire lavande (listé par
`--stats`) : la carte se construit toujours.

## Propriété intellectuelle

Uniquement des éléments génériques de folklore et d'architecture japonaise : maisons de l'époque d'Edo, pagodes,
donjons, torii, sanctuaires, lanternes, cerisiers, pins, bambous, chiens-lions (komainu) et renards de pierre, un
masque d'oni générique, un katana générique, et une île rocheuse couronnée d'un crâne d'oni cornu générique (ce
n'est la copie d'aucun drapeau ni d'aucun décor). **Aucun texte** dans la carte (noren, lanternes, bannières, ema,
tablettes et tonneaux sont unis ; même pas « VENDRE » : l'interface du jeu l'affiche), aucun nom de la licence, de
ses lieux ou de ses personnages dans les pièces et les groupes (noms français simples : `Pagode`, `Machiya`,
`Ile_Crane`… ; le MaterialVariant s'appelle `StudsCarte`), aucun emblème (ni drapeau de pirate, ni os croisés, ni
blason), aucun personnage, aucune créature nommée, aucune statue de personnage. Rien n'est copié des images de
référence (ni plan, ni décor, ni texture) ni du jeu de référence en dehors de la forme et des dimensions du
terrain. Renommez le modèle avant de publier (voir plus haut) et évitez le nom de la licence dans le titre, les
miniatures et la description du jeu.
