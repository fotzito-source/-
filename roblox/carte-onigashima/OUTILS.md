# Outils de la carte Onigashima (CarteOnigashima)

Carte autonome d'un nouveau jeu Roblox (pas une zone de couloir), **sol entièrement en studs**, décrite en Parts
Roblox par des scripts Python. Même chaîne que les zones précédentes, étendue aux formes rondes et aux **lumières**
(PointLight des lanternes) ; ambiance de **nuit** par défaut (`plan.AMBIANCE`) pour les rendus et la place de démo :

```
carte.py + assets/*.py ──► kit.Builder ──► build/parts.json ──┬──► blender_scene.py ──► rendus PNG, .blend, .glb
                                                              └──► roblox_export.luau (Lune) ──► .rbxm, .rbxmx, -demo.rbxl
```

`CarteOnigashima` est le nom du modèle et des fichiers, jamais affiché aux joueurs (Onigashima, « l'île des
démons », est l'île du conte de Momotarō : nom de folklore, permis ; aucun autre nom de la licence).

## Fichiers

| Fichier | Rôle |
|---|---|
| `kit.py` | Le kit : `Builder`, primitives (bloc, coin, cylindre, boule, **ellipsoïde**), assemblages arrondis, **lumières** (`lumiere=`, `point_lumineux`), repères, découpage, contrôles, export Lune |
| `carte.py` | La carte complète : sol, routes, couronne, barrière invisible des façades, tapis, centre, ciel, mobilier, repères ; `--stats` (pièces, budgets, lumières, contrôles) et `--export DOSSIER` (Lune) |
| `assets/exemple.py` | Asset de référence : kiosque rond (conventions, budget, panneau) |
| `assets/test_primitives.py` | Vitrine de toutes les formes du kit (contrôle visuel et d'export) |
| `blender_scene.py` | Scène Blender : maillages des pièces, matériau stud, ambiances (nuit par défaut, jour, crépuscule), lampes des pièces éclairées, brume, caméras, rendu Cycles, exports |
| `rendu.py` | Rendus de la carte (vues aerienne, plan, joueur…) et exports (.blend, .glb, puis Lune) |
| `apercu.py` | Aperçu d'un asset isolé sur un petit sol stud (une ou plusieurs caméras) |
| `roblox_export.luau` | Conversion en fichiers Roblox avec Lune : modèle (PointLight comprises), place de démo éclairée de nuit (ou de jour), relecture et contrôles |
| `textures.py` | Texture stud (calque) et images des panneaux de texte ; polices téléchargées depuis google/fonts |

Dossiers produits : `build/` (parts.json), `apercus/`, `.cache/` (polices), `textures/panneaux/` : ignorés par git ;
`rendus/` (images finales) : suivi ; les comparaisons avec les captures de l'utilisateur restent hors du dépôt (public) ; `export/` : `.rbxm` et `-demo.rbxl` suivis,
`.blend`, `.rbxmx` et `.glb` ignorés (le `.blend` reste dans le dossier, il se régénère).

## Repère et conventions

- Repère **Roblox** : X à droite, **Y vers le haut**, Z vers l'arrière ; **1 unité = 1 stud**. Un personnage mesure
  environ 5 studs de haut et 2 de large ; la caméra Roblox le suit d'environ 12 studs.
- **Origine de la carte = centre de la carte, au niveau du sol (y = 0)** : c'est le pivot du modèle Roblox
  (`workspace.CarteOnigashima:PivotTo(CFrame.new(X, Y, Z))` pose ce centre en (X, Y, Z)). Le dessus du sol est à
  y = 0.
- **Origine d'un asset : centre de son emprise au sol, y = 0.** Un objet en lévitation se décrit par son centre,
  à la hauteur voulue, et doit être relié à une source visible (faisceau, socle, câble : voir `boule_flottante`).
- **L'avant d'un asset regarde -Z local.** La carte l'oriente avec `b.at(pos, yaw=…)` : la direction de l'avant
  dans le monde vaut `R_y(yaw) · (0, 0, -1) = (-sin yaw, 0, -cos yaw)` (yaw 90 : l'avant regarde -X ; yaw 180 : +Z).
- **Rotations libres** : matrices `rot_x(deg)`, `rot_y(deg)`, `rot_z(deg)`, composées de droite à gauche :
  `rot_y(30) @ rot_x(20)` incline d'abord de 20° autour de X, puis tourne de 30° autour de Y. Partout où un
  paramètre `rot=` existe, un nombre seul vaut un yaw en degrés. `repere_normale(n)` (axe Y local = `n`) et
  `repere_direction(d, haut)` (axe X local = `d`, axe Y au plus près de `haut`) construisent des rotations à partir
  de directions. Les matrices sont celles des `CFrame` Roblox : colonnes = axes X, Y, Z locaux dans le monde
  (`RightVector`, `UpVector`, `-LookVector`).
- **Groupes** : `b.group("Toit")` et `b.at(..., group="Labo")` deviennent des `Model` imbriqués dans Roblox et des
  collections dans Blender. Le groupe racine `Reperes` devient un `Folder`. Le groupe `Sol` est rangé en blocs
  de 64 × 64 (`b.decouper`) : avec StreamingEnabled, Roblox envoie de toute façon les pièces une à une selon leur
  position ; les blocs rangent l'Explorer par quartiers et permettent de régler un quartier d'un coup
  (`ModelStreamingMode`).
- **Précision** : tailles et positions arrondies à 4 décimales, matrices de rotation à 6. Lune range ensuite les
  flottants des propriétés sur une grille de 2^-16 (≈ 0,000015 stud) : sans effet visible.
- **Couleurs** : `"#RRGGBB"`, `"#RGB"` ou tuple `(r, g, b)` 0-255 (`hexrgb` convertit) ; `shade(c, 0.85)`
  assombrit, `shade(c, 1.2)` éclaircit, `mix(a, b, t)` mélange, `varier(c, b.rng, 0.05)` tire une nuance voisine
  (casse les grands aplats).
  La palette de la carte viendra de la bible de style (`palette.py`) ; les fichiers de l'atelier utilisent des
  constantes locales provisoires.
- **Aléatoire** : `b.rng` (numpy, graine fixe) ; jamais `random` : la carte doit se reconstruire à l'identique.

## API du kit (`kit.py`)

```python
from kit import Builder, rot_x, rot_y, rot_z, shade, mix, varier, VERRE, NEON_CYAN, BLANC_LABO
from kit import lumiere, lumiere_lanterne, LANTERNE                 # lumières (PointLight), voir « Lumières »

def mon_asset(b, variant=0, **params):
    with b.group("Corps"):
        ...
    return {"emprise": (largeur_x, profondeur_z), "hauteur": h}     # résumé affiché par apercu.py
```

### Builder, repères, groupes

| Appel | Effet |
|---|---|
| `b = Builder(seed=7)` | Liste de pièces vide ; `b.parts`, `b.rng` |
| `with b.at(pos, yaw=0, group=None, rot=None):` | Sous-repère : translation, rotation autour de Y puis `rot` (matrice), sous-groupe facultatif |
| `with b.group("Nom"):` | Sous-groupe (Model Roblox) |
| `b.to_world(p)` | Point du repère courant → repère de la carte |
| `b.stats()` | Pièces par groupe racine |
| `b.save_json(chemin, meta)` | Écrit parts.json (lu par Blender et par Lune) |

Toutes les positions données aux primitives et aux assemblages sont dans le **repère courant** (`b.at`).

### Primitives (1 pièce chacune)

```python
b.box((x0, y0, z0), (x1, y1, z1), couleur, studs="top")          # bloc par deux coins (aligné sur les axes)
b.boxc((cx, cy, cz), (sx, sy, sz), couleur, yaw=30)              # bloc par centre et taille, tourné autour de Y
b.wedge(a, b_, couleur, down="-z", studs="top")                  # coin qui remplit la boîte ; pente vers `down`
b.wedge_under(a, b_, couleur, down="-z")                         # coin retourné (console, sous-face d'avancée)
b.cyl((cx, cy, cz), rayon, longueur, couleur, axis="y", studs="top")   # cylindre (axis x, y ou z)
b.ball((cx, cy, cz), rayon, couleur)                             # boule (un seul diamètre)
b.ellipsoid((cx, cy, cz), (dx, dy, dz), couleur, rot=None)       # ellipsoïde de diamètres dx, dy, dz
b.part("block", taille, centre, rot_z(35), couleur)              # forme et rotation libres ("block", "wedge", "cyl", "ball", "ellipsoid")
```

Options communes : `studs=` (`"top"`, `"all"`, `"sides"`, `"top+sides"`, `"none"` ou tuple de faces `("Top",
"Front")` ; sur un cylindre, seuls les disques des bouts en reçoivent), `material=` (`SmoothPlastic` par défaut,
`Plastic`, `Wood`, `WoodPlanks`, `Slate`, `Concrete`, `Brick`, `Cobblestone`, `Rock`, `Sand`, `Grass`, `Fabric`,
`Metal`, `Neon`, `Glass`), `transparency=`, `reflectance=`, `collide=False`, `shadow=False`, `name=`, `attrs={}`
(attributs Roblox), `lumiere=` (PointLight portée par la pièce : voir « Lumières »). Chaque primitive renvoie la
`Part`. Panneau texte sur un **bloc** : `p.label = {"face": "Front",
"text": "INFO", "color": (r, g, b), "bg": None, "font": "rond"}` (SurfaceGui dans Roblox). Polices : `rond`
(Fredoka / FredokaOne dans Roblox, par défaut), `futur` (Michroma), `sans` (GothamBlack), `serif` (Garamond),
`brush` (GothamBold). Pour un texte lisible des deux côtés : deux pièces dos à dos.

**Studs et matériau** : une pièce à studs est exportée en `Plastic` (seul matériau où Roblox affiche les studs
intégrés), quel que soit son `material`, et le rendu Blender fait de même. Le kit **refuse les studs sur `Neon` et
`Glass`** (ils perdraient leur aspect) ; pour un sol transparent à studs : `material="Plastic", transparency=0.5`.

**L'ellipsoïde** est une `Part` de forme Block qui porte un `SpecialMesh` (MeshType `Sphere`, Scale 1, 1, 1, sans
décalage) : Roblox dessine l'ellipsoïde inscrit dans la boîte de la pièce, ses diamètres sont `Part.Size`
(redimensionner la pièce dans Studio redimensionne l'ellipsoïde). À savoir :
- **collision = la boîte entière** de la pièce, pas la forme : un joueur bute sur les coins invisibles. Le kit ne
  coupe rien tout seul : `collide=False` pour un décor, ou `dome(..., collision="gradins")` pour un dôme praticable ;
- **jamais de studs** (refusés par le kit, contrôlés à l'export) ni de panneau texte (le maillage cache les
  surfaces de la pièce) ;
- `Neon` et `Glass` + `transparency` fonctionnent comme sur les autres pièces (le verre peut paraître un peu plus
  « plastique transparent » que sur un bloc) ;
- ne pas changer `Part.Shape` dans Studio (une boule force un diamètre unique).

### Outils de placement

```python
b.cyl_entre(p0, p1, rayon, couleur)                      # barre / conduite tendue entre deux points (1 pièce)
b.bloc_entre(p0, p1, largeur, epaisseur, couleur, haut=(0, 1, 0), studs="top")   # passerelle, rampe (1 pièce)
b.repere("Spawn", (x, 0, z), taille=(6, 1, 6), yaw=0)    # repère invisible du jeu (dossier Reperes), 1 pièce
b.decouper(("Sol",), taille=64)                          # range Sol/… en Sol/Bloc_i_j/… (quartiers de 64 × 64)
```

`repere` range toujours la pièce dans le dossier racine `Reperes`, quel que soit le groupe courant ; `centre` est
le point au sol (bas de la boîte) et l'avant (-Z tourné de `yaw`) donne la direction du regard. Dans Roblox :
`Transparency` 1, `CanCollide` false, `CanTouch` et `CanQuery` true (détectable par `.Touched` et les raycasts).
Le repère **`Spawn`** place le `SpawnLocation` de la place de démo (même point, même orientation).

### Assemblages arrondis

Ce sont des méthodes du `Builder`, faites uniquement de primitives. Chacune renvoie un objet **`Pieces`** : la
liste des `Part` créées (`len(res)` = nombre de pièces) plus `res.info` (repères utiles : `sommet`, `segments`…,
dans le repère courant). `res.regler(collide=False, shadow=False)` change un attribut sur toutes ses pièces.
Les `**kw` (material, transparency, collide, shadow, name…) passent aux pièces principales.

Orientation des assemblages plans (`anneau`, `disque`, `cone_etage`, `dome`) : `axe="y"` (à plat, normale +Y),
`"z"` (debout, face à Z), `"x"` (debout, face à X) ou un vecteur normal quelconque, puis `rot=` pour incliner.

#### `anneau` — tore, arche, rail courbe
```python
b.anneau(centre, rayon, epaisseur, couleur, n=24, *, axe="y", rot=None, arc=360, depart=0,
         section="rond", largeur=None, **kw)
b.anneau((0, 9, 0), 12, 0.6, NEON_CYAN, 24, material="Neon", collide=False)        # halo lumineux horizontal
b.anneau((0, 0, 0), 6, 1.0, ["#FFFFFF", "#E8423F"], 20, axe="z", arc=180, section="carre")   # arche rayée au sol
b.anneau((0, 6, 0), 6.4, 0.6, "#FF7EB6", 24, rot=rot_x(18) @ rot_z(10), material="Neon")    # anneau incliné
```
`rayon` = ligne médiane ; `section` : `"rond"` (cylindres de diamètre `epaisseur`), `"carre"`, `"plat"` (blocs :
`epaisseur` le long de la normale, `largeur` dans le rayon). Angles (`depart`, `arc`), dans le plan de l'anneau :
`axe="y"` : 0 = +X, 90 = -Z ; `axe="z"` : 0 = +X, 90 = +Y ; `axe="x"` : 0 = -Z, 90 = +Y (pour `"z"` et `"x"`,
`arc=180` donne une arche posée au sol). Couleur unique ou liste alternée.
**Pièces : `round(n × arc / 360)`** (24 pour un anneau complet). Les segments sont allongés pour fermer les joints
extérieurs ; aux bouts d'un arc, le coin extérieur de la face extrême tombe exactement sur l'angle de départ ou
d'arrivée (une arche dont le centre est au niveau du sol a les pieds entièrement dans le sol, sans jour). En
`"carre"` et `"plat"`, deux segments qui se recouvrent ont toujours des épaisseurs différentes (paliers de +0,04)
pour qu'aucune face ne soit confondue (`res.info["paliers"]`) ; ces paliers laissent de fines lèvres de 0,02 aux
joints.

#### `disque` — plateau rond, bord de chapeau, auvent, rondelle
```python
b.disque(centre, rayon, epaisseur, couleur, *, rayon_int=0, n=24, axe="y", rot=None, **kw)
b.disque((0, 0.4, 0), 8, 0.8, "#C9D1DE", studs="top")          # socle rond stud : 1 pièce
b.disque((0, 12, 0), 9, 0.4, "#FFFFFF", rayon_int=5, n=24)     # bord plat autour d'une tour de rayon 5 : 24 pièces
```
`centre` = milieu de l'épaisseur. Plein : 1 cylindre (`studs="top"` sur le dessus). Percé : `n` blocs ; le bord
intérieur est inscrit dans le cercle `rayon_int` (caché dans une colonne de ce rayon). Si le trou est minuscule
devant la largeur, préférer un disque plein (moins de pièces, pas de paliers).

#### `cone_etage` — tour conique, flèche, cône rayé
```python
b.cone_etage(base, rayon_bas, rayon_haut, hauteur, couleurs, etages=8, *, axe="y", rot=None,
             pointe=None, profil="milieu", hauteurs=None, **kw)
b.cone_etage((0, 0.6, 0), 5, 0.4, 16, ["#E8423F", "#FFFFFF"], etages=8, pointe="#FFC93C")   # cône rayé
```
Cylindres empilés de plus en plus fins ; `profil="milieu"` (silhouette au plus près du cône) ou `"bas"` (gradins
marqués) ; `hauteurs=[…]` pour des rayures inégales ; `pointe` = couleur ou `(couleur, rayon)` ; `studs="top"` sur
les marches. **Pièces : `etages` (+1 pointe).** `res.info["sommet"]`.

#### `dome` — coupole sans couture
```python
b.dome(base, rayon, hauteur, couleur, *, rebord=None, tambour=0, couleur_tambour=None,
       materiau_tambour="SmoothPlastic", studs_tambour=(), axe="y", rot=None, collision="boite", **kw)
b.dome((0, 5, 0), 7, 6, "#FFFFFF", tambour=5, couleur_tambour="#FF7EB6", studs_tambour="top")
b.dome((0, 1, 0), 7.5, 6.5, VERRE, material="Glass", transparency=0.4)                       # dôme de verre
```
`base` = centre du plan d'appui, `rayon` = rayon du **support** (tambour créé ici ou tour existante) : le dôme
mesure `rayon - rebord` (rebord par défaut max(0,2 ; 4 % du rayon)), ce qui évite la couture dentelée et le
scintillement au raccord avec le cylindre. L'ellipsoïde est entier : **sa moitié basse descend de `hauteur` sous
`base` et doit être cachée** dans un volume plein (tambour ≥ hauteur, tour, bâtiment, sol épais) ;
`res.info["dessous_visible"]` signale un tambour trop court. `collision` : `"boite"` (la boîte de l'ellipsoïde
bloque, selon `collide`), `"aucune"`, `"gradins"` (+4 cylindres invisibles en escalier : dôme praticable).
**Pièces : 1 (+1 tambour, +4 gradins).** `res.info["sommet"]` pour poser une flèche.

#### `oeuf` — bâtiment en œuf
```python
b.oeuf(base, rayon, hauteur, couleur, *, ventre=0.4, enfonce=0, rot=None, **kw)
b.oeuf((0, 0.8, 0), 4, 11, "#FFFFFF", ventre=0.38, enfonce=0.6)
```
`base` = point le plus bas, `rayon` = rayon maximal (à mi-hauteur). Deux ellipsoïdes : un « ventre » bas et rond
et un grand ellipsoïde sur toute la hauteur ; sous la ligne du ventre, le grand reste caché dans le petit (vérifié
par le kit). `ventre` 0,5 = ellipsoïde simple ; 0,35-0,42 = œuf franc. `enfonce` pose l'œuf sur une assise plate.
**Pièces : 2 (1 si `ventre` = 0,5).** Un œuf est aussi, plus simplement, `b.ellipsoid` plus haut que large.

#### `tube` — tube de verre, couloir vitré, conduite
```python
b.tube(p0, p1, rayon, couleur=VERRE, *, materiau="Glass", transparence=None, colliers=0,
       couleur_collier=BLANC_LABO, epaisseur_collier=None, longueur_collier=None, coeur=None, creux=0, **kw)
b.tube((-9, 10.5, 0), (9, 8, 0), 1.3, colliers=3, coeur=NEON_CYAN)       # tube de verre, bagues, fil Neon
b.tube((-12, 4.2, 0), (12, 4.2, 0), 4.2, creux=12, colliers=2)          # couloir vitré où l'on peut marcher
b.tube(a, b_, 0.6, "#8A93A6", materiau="SmoothPlastic", colliers=2)     # conduite opaque
```
Plein : 1 cylindre (verre à 0,45 de transparence par défaut). `creux=n` (8-16) : n lames, une lame à plat au fond ;
**praticable si `rayon` ≥ 4** (hauteur intérieure ≈ 2 × (rayon − 0,08 × rayon), un personnage mesure ≈ 5 studs ;
le sol du couloir est à `rayon − épaisseur` sous l'axe). `colliers` : nombre (1 = milieu, 2 = bouts, k = régulier)
ou liste de fractions ; une bague posée à un bout dépasse de 0,05 (sa face ne se confond pas avec le bout du
tube) ; sur un tube creux, chaque bague est creuse (`anneau` plat de `creux` segments posés sur les lames : le
couloir reste ouvert) et une lame sur deux est plus longue de 0,04 (bouts jamais dans le même plan). `coeur` :
fil Neon dans l'axe, arrêté 0,05 avant chaque bout (tube plein seulement).
**Pièces : plein 1 + colliers (+1 cœur) ; creux `creux` × (1 + colliers)** (12 lames et 2 bagues : 36).

#### `boule_flottante` — capsule en lévitation
```python
b.boule_flottante(centre, rayon, couleur, *, aplatissement=0.8, hublot=VERRE, ceinture=None,
                  halo=NEON_CYAN, faisceau=True, socle=BLANC_LABO, sol=0.0, **kw)
b.boule_flottante((0, 9, 0), 4, "#FF8A3D", ceinture="#FFFFFF")
```
Coque ellipsoïdale, bulle de verre dessus, halo Neon dessous, faisceau lumineux jusqu'à un socle émetteur posé au
sol (`sol` = hauteur du sol dans le repère courant) : rien ne flotte « par erreur ». Chaque élément se retire avec
`None` / `False`. **Pièces : 6 par défaut (+16 avec la ceinture).**

### Lumières (PointLight)

Le Neon brille sans éclairer ses voisins (dans Roblox comme dans les rendus) : ce qui doit **éclairer** (flaque de
lumière chaude sous une lanterne, mur rougeoyant près d'un brasero) porte une **lumière** : une `PointLight`
enfant de la pièce dans Roblox, une lampe ponctuelle au centre de la pièce dans Blender. Toutes les primitives,
les outils de placement et les assemblages acceptent `lumiere=` :

```python
b.ball((0, 6, 0), 0.9, LANTERNE, material="Neon", lumiere=lumiere_lanterne())          # lampion : lueur orangée
b.boxc((0, 3, 0), (1, 1.6, 1), "#FFB766", material="Neon", lumiere=lumiere(portee=10, luminosite=0.8))
b.cyl((0, 2, 0), 0.6, 1.2, "#FF5A2E", material="Neon", lumiere={"portee": 24, "luminosite": 2})   # dict permis
b.point_lumineux((0, 4, 0), lumiere(LANTERNE, 18, 1.5))      # lumière seule en un point (pièce invisible)
```

| Clé (`parts.json`) | PointLight | Valeurs permises | Défaut |
|---|---|---|---|
| `couleur` | `Color` | `"#RRGGBB"`, `"#RGB"` ou `(r, g, b)` ; écrite `[r, g, b]` entiers 0-255 | couleur de la pièce |
| `portee` | `Range` (studs) | 4 à 60 (Roblox plafonne à 60) | 16 |
| `luminosite` | `Brightness` | 0,1 à 5 | 1 |
| `ombres` | `Shadows` | `True` / `False` | `False` |

- `lumiere(couleur=None, portee=16.0, luminosite=1.0, ombres=False) -> dict` : réglage contrôlé tout de suite
  (ValueError hors bornes) ; `couleur=None` = couleur de la pièce porteuse (un lampion Neon orange éclaire en
  orange).
- `lumiere_lanterne(couleur=None, portee=14.0, luminosite=1.2) -> dict` : préréglage lampion, lanterne de pierre,
  fanal ; sans ombres. `LANTERNE = "#FF8A3D"` : lueur chaude conseillée (la palette peut la remplacer).
- `b.point_lumineux(centre, lumiere, name="Lumiere") -> Part` : lumière seule (centre d'un anneau, intérieur d'une
  maison, dessous d'un auvent) portée par un bloc invisible de 0,2 stud (`Transparency` 1, sans collision ni
  ombre) ; la couleur est obligatoire. 1 pièce, comptée ni dans les Neon ni dans les transparentes.
- Aussi permis : un dict partiel (clés inconnues refusées), `True` (réglage par défaut), `None` ou `False`
  (aucune lumière). `Part.lumiere` est mise au format de `parts.json` dès la création ; une valeur posée à la main
  après coup (`p.lumiere = {...}`) est remise au format par `save_json` (ou refusée, avec le nom de la pièce) et
  signalée par `controles()` (`problemes["lumieres_invalides"]`).
- **Une lumière par appel.** Un assemblage la donne à une seule de ses pièces : `anneau` → le premier segment ;
  `disque` → le disque (percé : le premier segment) ; `cone_etage` → l'étage du milieu ; `dome` → l'ellipsoïde ;
  `oeuf` → le grand ellipsoïde ; `tube` → le cœur s'il y en a un, sinon le tube (creux : la lame du fond) ;
  `boule_flottante` → la coque. Pour une lumière au centre exact d'un anneau ou d'un tube : `point_lumineux`.
  `res.regler(lumiere=…)` est refusé (une lumière sur chacune des 24 pièces d'un anneau crèverait le budget) ;
  `res.regler(lumiere=None)` les éteint toutes.
- `b.lumieres()` : pièces éclairées ; `controles(...)["lumieres"]` : leur nombre. **Budget : `plan.BUDGET_LUMIERES`
  (160) pour toute la carte**, contrôlé par `carte.py`.
- Sans ombres (`ombres=False`, le défaut), la lumière traverse les pièces, dans Roblox comme dans Blender : une
  lanterne posée contre un mur éclaire aussi l'autre côté du mur si la portée l'atteint. Les ombres de PointLight
  coûtent cher dans Roblox : à réserver à quelques sources voulues. Avec `ombres=True`, la pièce porteuse est
  écrite sans ombre portée (`CastShadow` false, dans Roblox comme dans Blender) : elle n'arrête pas sa propre
  lumière, placée en son centre.

### Contrôles et export

```python
from kit import bornes, bornes_part, controles, faces_confondues, exporter_roblox
lo, hi = bornes(b.parts)          # boîte englobante des pièces visibles
controles(b.parts)                # comptes (formes, Neon, verre, transparentes, lumières, studs, repères) + "problemes"
faces_confondues(b.parts)         # faces de deux pièces dans le même plan, du même côté, qui se recouvrent
exporter_roblox("build/parts.json", "export")   # lance roblox_export.luau, renvoie son résumé (lève si échec)
exporter_roblox("build/parts.json", "export", "--ambiance", "jour")     # options passées au script Lune
```
`controles(...)["problemes"]` doit rester vide : pièces > 2048 studs (taille maximale Roblox) ou < 0,05,
ellipsoïdes à studs, studs sur Neon ou verre, panneaux hors d'un bloc, boules non rondes, repères visibles ou
solides, lumières hors format (`lumieres_invalides`), **faces confondues** (scintillement : deux faces planes de
pièces différentes dans le même plan, tournées du même côté, qui se recouvrent). Les paires de même couleur, matériau et transparence, sans studs, ne sont pas
des problèmes (le scintillement ne se voit pas dans Roblox) mais font des taches noires dans les rendus Cycles :
elles sont listées à part, pour information, dans `controles(...)["faces_confondues_meme_teinte"]`. Une seule
recherche remplit les deux listes : 4 à 8 s pour 20 000 pièces.

## Interface de `carte.py`

`rendu.py` attend, et la conception doit garder :
- `build_carte(seed=7) -> Builder` : toute la carte (sol, assets posés, repères, puis `b.decouper(("Sol",), 64)`) ;
- `meta() -> dict` : `{"nom": "CarteOnigashima", "version": "…", "ambiance": plan.AMBIANCE}` (nom du modèle et
  des fichiers ; éclairage de la place de démo, `"nuit"` ou `"jour"`) ; facultatif `"lune_ciel": False` quand la
  carte construit sa propre lune en pièces : la place de démo cache alors la lune et le soleil du ciel Roblox
  (sinon deux lunes) ;
- `verifications(b) -> dict` : contrôles imprimés par `rendu.py` et `python carte.py` (y garder `"problemes"` ;
  `"lumieres"` = nombre de PointLight, détaillé par module dans `"par_module"`) ;
- facultatif `VUES = {nom: ((x, y, z) caméra, (x, y, z) cible, champ vertical)}` : vues ajoutées ou remplacées.

La carte actuelle : pelouse 410 × 637, routes, couronne de tours, esplanade nord, repère `Spawn` en (0, 0, 205)
tourné vers le nord (-Z) ; budgets dans `plan.BUDGET_CARTE` (24 000 pièces, 1 500 Neon, 400 transparentes) et
`plan.BUDGET_LUMIERES` (**160 lumières** pour toute la carte ; un dépassement s'ajoute à
`problemes["hors_budget"]`). Ambiance des rendus et de la place de démo : `plan.AMBIANCE` (`"nuit"`).

## Studs

- Sol et planchers : **`studs="top"` sur tous les dessus de sol**, comme dans les zones. Dans Roblox : studs
  intégrés (matériau `Plastic` + `SurfaceType.Studs` sur la face), aucune image, aucune instance en plus, teinte =
  `Part.Color`. Chaque pièce à studs porte aussi l'attribut `Studs` (liste des faces).
- Pour que les studs se raccordent d'une dalle à l'autre : tailles entières (de préférence paires) et coins sur des
  coordonnées entières.
- Texture HD facultative : `require(workspace.CarteOnigashima.Outils.AppliquerStuds)("rbxassetid://ID")` (image
  `textures/stud.png` à téléverser) ; `{ mode = "materiau" }` crée le MaterialVariant `StudsCarte` ; `(nil)` revient
  aux studs intégrés. L'export peut aussi poser les textures directement : `--stud-id ID`.
- Studs aussi sur les dessus praticables (socles, plateaux, rebords, passerelles), jamais sur les ellipsoïdes ; sur
  un cylindre, seulement sur les disques des bouts.

## Aperçu, rendus, export

Python avec `bpy` 5.2 : `PY=/tmp/claude-0/s/468800367381/scratchpad/bvenv/bin/python` (ou `python3.13 -m venv
.venv && .venv/bin/pip install bpy==5.2.3 numpy pillow`). Lune 0.10 : variable `LUNE`, ou `lune` dans le PATH, ou
la copie de l'atelier (`kit.LUNE_SCRATCH` = `/tmp/claude-0/s/468800367381/scratchpad/tools/lune/lune`). Fichiers
de travail (essais, images de contrôle, exports d'essai) : `/tmp/claude-0/s/468800367381/scratchpad/oni/build/<module>/`,
jamais dans le dossier de la carte.

```bash
cd /home/user/-/roblox/carte-onigashima
PY=/tmp/claude-0/s/468800367381/scratchpad/bvenv/bin/python
B=/tmp/claude-0/s/468800367381/scratchpad/oni/build/mon_module      # dossier de travail (un par module)
$PY apercu.py assets.exemple:kiosque --variant 1 --res 1200x675 --samples 12 --dossier $B        # de nuit (défaut)
$PY apercu.py assets.exemple:kiosque --ambiance jour --res 1200x675 --samples 12 --dossier $B   # formes, couleurs
$PY apercu.py assets.test_primitives:vitrine --res 1200x675 --samples 12 --fov 42 --dossier $B \
    --cam="-28,36,-82;34,34,78" --target-pt="2,3,-2;-2,3,0"      # plusieurs caméras : images -a, -b…
$PY carte.py --stats                                  # build/parts.json + vérifications (lumières comprises), sans Blender
$PY carte.py --export $B/export                       # + export Roblox avec Lune, sans Blender (rapide)
$PY rendu.py --sans-export --res 1200x675 --echantillons 12 --dossier $B/controle    # vues de contrôle (nuit)
$PY rendu.py --rapide --sans-export --vues joueur --ambiance jour --suffixe=-jour --dossier $B/controle
$PY rendu.py --res 1600x900 --echantillons 16 --sans-export          # rendus finaux dans rendus/
$PY rendu.py --sans-rendu                             # export : .blend, .glb, puis .rbxm, .rbxmx, -demo.rbxl
```

- `apercu.py` : sans `--cam`, vue A en 3/4 avant et vue B en 3/4 arrière ; `--cam` / `--target-pt` acceptent
  plusieurs points séparés par `;` (écrire `--cam="-8,13,-44"` avec `=` quand la valeur commence par un signe
  moins) ; `--sol "#RRGGBB"`, `--fov`, `--dossier`, `--out`, `--no-ground`, `--params '{"rayon": 8}'`,
  `--ambiance jour|nuit` (nuit par défaut : vérifier les lumières ; jour : lire les formes et les couleurs). Il
  imprime pièces, boîte, triangles et `controles` (dont `lumieres`). Regarder les images avec l'outil Read.
- `rendu.py` : vues `aerienne` (3/4 plongeante cadrée sur l'emprise), `plan` (dessus orthographique cadré sur
  l'emprise, -Z en haut), `joueur` (12 studs derrière et 7 au-dessus du repère Spawn) et les
  `carte.VUES` (= `plan.VUES`, qui remplacent `aerienne` et `joueur`). Sans `--res`, les vues de
  `plan.RESOLUTIONS` prennent leur propre taille (captures 2000 × 1077 et 2000 × 1050, `plan_carte` 1200 × 1500) ;
  options `--vues`, `--rapide`, `--sans-rendu`, `--sans-export`, `--dossier`, `--export`, `--res`, `--echantillons`,
  `--ambiance nuit|jour|crepuscule` (défaut : `plan.AMBIANCE`, la nuit), `--suffixe`. L'export Roblox de
  `rendu.py` prend l'ambiance de `carte.meta()` (place de démo de nuit).
- Processeur partagé : aperçus en 1200 × 675 au plus, 12 à 16 échantillons, **un seul rendu Blender à la fois**.
- Rendu Blender fidèle à Roblox : pièces sans biseau, cylindres, boules et ellipsoïdes lissés (sphère UV avec un
  anneau de sommets sur l'équateur et aux quatre extrémités : étendue exacte = `Size`), pièces à studs rendues en
  `Plastic` comme dans l'export, **le Neon brille sans éclairer ses voisins** (comme dans Roblox ;
  `blender_scene.NEON_ECLAIRE = True` pour l'effet « ambiance »), ombres éclairées par la lumière d'ambiance
  (proche d'`OutdoorAmbient`). Les pièces qui portent une lumière reçoivent une lampe ponctuelle (portée et
  luminosité converties, sans ombres sauf `ombres=True`). De nuit, halo des pièces lumineuses (nœud Glare du
  compositeur, l'équivalent du `BloomEffect` de la place de démo) ; pas de halo de jour.
- `rendu.py --sans-export` écrit son parts.json dans un dossier temporaire (rien n'est laissé dans le projet).

### Ce que l'export Roblox écrit et vérifie

`roblox_export.luau` écrit `NOM.rbxm` (binaire), `NOM.rbxmx` (XML) et `NOM-demo.rbxl`
(`lune run roblox_export.luau -- parts.json dossier [--stud-id ID] [--tuile 1] [--ambiance nuit|jour]`) :
- modèle `CarteOnigashima` : pivot à l'origine ; groupes en `Model` (sol découpé en `Sol/Bloc_i_j`) ; dossier
  `Reperes` ; dossier `Outils` avec le module `AppliquerStuds` ; attribut `Version` ;
- **lumières** : chaque pièce qui porte `lumiere` reçoit un enfant `PointLight` nommé `Lumiere` (`Color`, `Range`,
  `Brightness`, `Shadows`, `Enabled` true) ; bornes revérifiées par le script (portée 4-60, luminosité 0,1-5) ;
  pièce porteuse d'une lumière à ombres : `CastShadow` false ;
- ellipsoïdes : `Part` Block + enfant `SpecialMesh` (`Ellipsoide`, Sphere, Scale 1, 1, 1, Offset 0 ; le type par
  défaut d'un SpecialMesh est Head, d'où le réglage explicite) ;
- pièces à studs : `Plastic` + `SurfaceType.Studs` sur les faces marquées (Neon et verre refusés) ;
- pièces sans collision : `CanQuery` false ; `CanTouch` false partout sauf les repères ;
- place de démo : `StreamingEnabled` (`ModelStreamingBehavior` Improved, `StreamingTargetRadius` 1 200,
  `StreamingMinRadius` 128), modèle `Ciel` en `Persistent` ; `SpawnLocation` « Apparition » sur le repère `Spawn`
  (ou au centre) ; éclairage de l'ambiance choisie : `--ambiance`, sinon `meta.ambiance`, sinon la nuit.

**Nuit** (par défaut) : inquiétante mais lisible ; chaque valeur est commentée dans le script, avec le sens dans
lequel la régler dans Studio (Explorer › `Lighting`) :

| Objet | Réglages |
|---|---|
| `Lighting` | `Technology` Future, `LightingStyle` Realistic, `PrioritizeLightingQuality` true (les PointLight éclairent finement) ; `ClockTime` 21,5 et `GeographicLatitude` -36,5 (nuit noire, lune levée au nord) ; `Brightness` 2 ; `ExposureCompensation` 0,2 ; `Ambient` (58, 46, 98) et `OutdoorAmbient` (92, 82, 152) : violet-bleu, jamais noirs (lisible sur mobile) ; `ColorShift_Top` (190, 180, 255), `ColorShift_Bottom` (36, 22, 66) ; `EnvironmentDiffuseScale` 0,4, `EnvironmentSpecularScale` 0,55 ; `ShadowSoftness` 0,25 ; `GlobalShadows` true |
| `Sky` `CielNuit` | ciel par défaut assombri par la nuit ; `StarCount` 4 000 ; `CelestialBodiesShown` true (lune visible ; false si `meta.lune_ciel` vaut false) ; `MoonAngularSize` 18 (grosse lune ; 11 par défaut) |
| `Atmosphere` | `Density` 0,3 (au-delà de 0,35 l'île du ciel se perd), `Offset` 0,22, `Color` (128, 98, 196) brume violette, `Decay` (52, 30, 92), `Glare` 0,35, `Haze` 1,8 |
| `ColorCorrectionEffect` `Couleurs` | `TintColor` (238, 230, 255), `Contrast` 0,12, `Saturation` 0,12, `Brightness` 0,02 |
| `BloomEffect` `Lueur` | `Intensity` 1, `Size` 30, `Threshold` 0,9 : le Neon (lanternes, yeux du crâne) rayonne |

Plus de peur : baisser `OutdoorAmbient` et `ExposureCompensation` ; plus de lisibilité : les monter. **La lune** :
sa direction dépend de `ClockTime` et `GeographicLatitude` et Lune ne sait pas la calculer ; d'après les formules
du moteur, elle se tient au nord, entre nord-ouest et nord-nord-est, à environ 25-30° au-dessus de l'horizon, vue de
l'apparition. Pour la voir : `print(game.Lighting:GetMoonDirection())` dans la barre de commande de Studio ; la
déplacer : `ClockTime` (20,5 à 23, d'est en ouest ; au-delà de 23,5 elle descend derrière la couronne) et
`GeographicLatitude` (-25 la monte, -45 la baisse).

**Jour** (`--ambiance jour`, ou `"ambiance": "jour"` dans `meta()`) : plein soleil des cartes précédentes
(`ClockTime` 13,4, `GeographicLatitude` 6, `Brightness` 3,2, `ColorShift_Top` chaud, `Atmosphere` limpide,
`ColorCorrectionEffect` Saturation +0,22, `BloomEffect` léger, `SunRaysEffect`), sans `Sky`.

Relecture automatique (l'export s'arrête sur la première erreur), dans le `.rbxm`, le `.rbxmx` et la place :
**chaque pièce relue est comparée à sa ligne de parts.json** (ordre de création conservé par `GetChildren`) :
classe et forme, nom, `Size`, `CFrame` (position à 0,001 près, matrice à 0,0001 près : une matrice transposée ou un
axe permuté est refusé), matériau, transparence, `CanCollide`, `CastShadow`, présence du `SpecialMesh` et du panneau, nombre de
pièces par groupe ; puis chaque `SpecialMesh` sous une `Part` Block, Sphere, Scale 1, Offset 0, sans studs ; pivot à
l'origine ; repères invisibles, sans collision, détectables ; repère `Spawn` cohérent ; `SpawnLocation` au bon
endroit ; **chaque PointLight** (exactement une `Lumiere` sous chaque pièce éclairée et aucune ailleurs ; couleur,
portée, luminosité, ombres, allumée ; total égal au nombre de lumières de parts.json) ; **chaque réglage de
`Workspace` et de l'éclairage relu dans la place** (classe et valeur ; les enfants de `Lighting` sont exactement
ceux écrits) ; module `AppliquerStuds` intact et compilable. Le résumé JSON donne pièces, ellipsoïdes, Neon et verre
(matériaux réellement écrits), faces stud, panneaux, lumières, repères, apparition, pivot, emprise, ambiance,
`lune_ciel` et nombre de réglages relus.

**Dans Studio** : ouvrir `export/CarteOnigashima-demo.rbxl` puis Play ; ou, dans un jeu, Explorer › clic droit sur
`Workspace` › Insert from File… › `export/CarteOnigashima.rbxm`, puis
`workspace.CarteOnigashima:PivotTo(CFrame.new(X, Y, Z))`. Le modèle apporte ses PointLight mais pas l'éclairage :
pour la nuit dans un autre jeu, reprendre les réglages de `Lighting` de la place de démo et copier ses enfants
(`CielNuit`, `Atmosphere`, `Couleurs`, `Lueur`).

## Pièces et performances

| Élément | Pièces |
|---|---|
| Primitive (bloc, coin, cylindre, boule, ellipsoïde) | 1 (l'ellipsoïde ajoute un `SpecialMesh`, sans coût notable) |
| `anneau` complet | `n` (24 par défaut) : 12-16 sous 6 studs de rayon, 24 jusqu'à 20, 32-48 au-delà (segments de 4-5 studs au plus) |
| `disque` | 1 (plein) ou `n` (percé) |
| `cone_etage` | `etages` (+1 pointe) : 6-10 suffisent |
| `dome` | 1 (+1 tambour, +4 gradins) |
| `oeuf` | 2 |
| `tube` | plein : 1 + colliers (+1 cœur) ; creux : `creux` × (1 + colliers) |
| `boule_flottante` | 6 (+16 ceinture) |
| `point_lumineux` | 1 (invisible ; 1 lumière) |
| Sol 200 × 200 en dalles de 50 | 16 |

Repères pour toute la carte : **≤ 24 000 pièces** (cible 20 000-22 000 ; la zone Black Clover, la plus riche, en
compte 13 275), dont **≤ 1 500 Neon** et **≤ 400 pièces transparentes** (verre, faisceaux : coûteuses en tri et en surimpression ;
éviter d'empiler plusieurs verres l'un derrière l'autre), et **≤ 160 lumières** (`plan.BUDGET_LUMIERES` : chaque
PointLight a un coût de rendu, ses ombres bien plus). Conseils :
- un grand aplat = un seul bloc ; des dalles de sol de 50 à 64 studs, découpées en blocs de 64 ;
- `collide=False` pour tout décor hors de portée ou très fin (anneaux Neon, halos, faisceaux, antennes, colliers),
  `shadow=False` pour les éléments très fins ou lumineux : moins de calcul physique et d'ombres ;
- les grands ellipsoïdes praticables : `collision="gradins"` (dôme) ou des blocs invisibles ajustés, sinon
  `collide=False` ;
- les assemblages arrondis coûtent vite : un anneau de 24 sur chaque bâtiment, c'est 24 pièces de plus par
  bâtiment ; préférer `n` adapté au rayon, et `disque` plein quand le trou ne se voit pas ;
- garder des tailles entières ou au demi-stud, 0,1 stud au minimum ; une pièce ne dépasse pas 2048 studs ;
- lumières : `ombres=False`, portée juste suffisante (8-20 studs pour une lanterne), pas deux lumières à quelques
  studs l'une de l'autre (une seule, plus forte), peu ou pas dans le lointain : de loin une PointLight se remarque
  à peine (et la qualité graphique de l'appareil peut l'ignorer), le Neon et le Bloom y suffisent.

## Pièges connus

- **Faces confondues** (scintillement dans Roblox, taches noires dans Cycles) : un détail posé sur une face
  dépasse d'au moins 0,05 à 0,1 stud ; deux blocs qui se recouvrent ne partagent pas une face au même endroit.
  `anneau`, `disque` percé et `tube` le gèrent seuls ; `controles()` les détecte (`faces_confondues`).
- **Verre qui se recouvre** : là où deux pièces de verre se superposent (arêtes des lames d'un tube creux), le
  verre paraît un peu plus foncé (fines lignes le long du tube) : c'est le prix d'un couloir en lames.
- **Moitié basse des ellipsoïdes** : toujours cachée dans un volume plein (dômes, capsules, œufs posés) ; un dôme
  de verre sur une dalle mince montre sa moitié basse sous la dalle.
- **Raccord dôme / cylindre** : garder le `rebord` par défaut (un dôme de même rayon que sa tour fait une couture
  dentelée).
- **Ombrage lisse** : corrigé ici (`use_smooth`) ; les zones précédentes (`roblox/zone-*`) rendent encore leurs
  cylindres et boules à facettes dans Blender (le jeu, lui, n'est pas concerné).
- **Verre** : rendu par transparence simple dans Blender comme dans Roblox ; sur un ellipsoïde, Roblox peut
  l'afficher comme un plastique transparent un peu plus terne que sur un bloc.
- **Vue `joueur`** : celle de `plan.VUES` (caméra Roblox par défaut derrière l'apparition) remplace la vue calculée.
- **Lanterne qui n'éclaire rien** : la lumière est sur le cadre ou le toit (souvent caché dans du bois) au lieu du
  cœur lumineux, ou elle manque : le Neon seul n'éclaire pas. Porter la lumière par la pièce Neon, ou
  `point_lumineux` juste dessous.
- **Lumière au mauvais endroit** : un assemblage porte sa lumière sur une seule pièce (le premier segment d'un
  anneau, l'étage du milieu d'un cône…) ; pour un point précis, `point_lumineux`.
- **Lumière à travers les murs** : sans ombres, une PointLight éclaire aussi derrière un mur proche ; écarter la
  lanterne du mur ou réduire sa portée.
- **Deux lunes** : une lune construite en pièces impose `"lune_ciel": False` dans `carte.meta()`.

## Dans Studio : pose de la carte (finition)

- **Baseplate** : le dessus du sol de la carte est à y 0, exactement comme le dessus de la Baseplate par défaut
  (y -16 → 0) : tout scintillerait. Dans une place créée depuis le modèle Baseplate, **supprimer la Baseplate**, ou
  poser la carte plus haut : `workspace.CarteOnigashima:PivotTo(CFrame.new(0, 2, 0))` (les dalles, de y -2 à 0,
  reposent alors sur la Baseplate) et monter d'autant le `SpawnLocation` du jeu.
- **Streaming** : le modèle `Ciel` est en `ModelStreamingMode = Persistent` (l'île lointaine du ciel reste visible
  de partout) ; la place de démo règle `StreamingTargetRadius` à 1 200. Le dossier `Reperes` est un Folder
  ordinaire : avec StreamingEnabled, un LocalScript ne reçoit que les repères proches ; lire les repères depuis un
  script serveur (ou `WaitForChild`).
- **Nom du modèle** : le Model racine s'appelle `CarteOnigashima` (nom de travail, comme les fichiers). Avant de
  publier le jeu, on peut le renommer en un nom neutre (par exemple `IleDesDemons`) : c'est le seul nom propre du
  .rbxm (décision de l'utilisateur).
- **Éclairage** : la place de démo est de nuit ; dans un autre jeu, reprendre ses réglages de `Lighting` (voir plus
  haut). Sur les appareils modestes, Roblox baisse lui-même la qualité : les PointLight peuvent y paraître plus
  grossières, d'où des ambiances jamais noires.
- **Fichier .blend** : `export/CarteOnigashima.blend` n'est pas suivi par git (`.gitignore`) ; il se régénère avec
  `python rendu.py --sans-rendu` (écrit aussi .glb, .rbxm, .rbxmx et la place de démo dans export/).
- **Barrière des façades** : `Tours/Limites` (8 blocs invisibles à collision, y 0,4 → 40) ferme la couronne au niveau
  de la rue ; la caméra Roblox (Popper) ignore les pièces transparentes.

