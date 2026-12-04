# Conventions de la carte Onigashima (CarteOnigashima)

Chaque asset est une fonction Python qui ajoute des **Parts Roblox** à un `kit.Builder` ; la même liste de pièces
sert aux rendus Blender et au modèle Roblox. À lire avec `OUTILS.md` (API du kit), `CONCEPTION.md` (intention,
composition, budgets), `SPECS.md` (fiche de chaque module) et la bible de style
`/tmp/claude-0/s/468800367381/scratchpad/oni/style/STYLE.md` (recettes des archétypes, palette, pièges). En cas de
désaccord : **SPECS.md > CONCEPTION.md > STYLE.md > OUTILS.md** pour ce qui touche à cette carte ; OUTILS.md fait
foi pour l'API du kit.

## 1. Repère, plan, niveaux

- Repère **Roblox** : X à droite (est), **Y vers le haut**, Z vers le sud (vers la caméra de la capture refEH1) ;
  le nord est **-Z**. 1 unité = 1 stud ; un personnage mesure ≈ 5 de haut et 2 de large ; la caméra Roblox le suit
  à ≈ 12,5 studs.
- **Origine de la carte** : centre de la pelouse, dessus de la pelouse à **y = 0** (pivot du modèle Roblox).
- **Toutes les cotes du plan sont dans `plan.py`** (constantes nommées en français, listes `CEINTURE`,
  `ONIGASHIMA`, `NUAGES`, `BRUMES`, `LANTERNES_VOLANTES`, `GUIRLANDES`, `COURONNE_LOINTAINE`, `MOBILIER`, `REPERES`,
  `VUES`, budgets). Aucun asset ni `carte.py` n'écrit un nombre du plan en dur : ils importent `plan`. Corriger le
  plan = modifier `plan.py`, rien d'autre.
- Niveaux (dessus des surfaces) : pelouse **0** (damier de cases de 32), route **0** (incrustations 0,1),
  trottoirs **0,4** (bordures 0,6 à 0,7), sol de la couronne et esplanade **0,4** (`plan.NIVEAU_COURONNE` : y de pose
  des bâtiments de la couronne), dessus du tapis 0,6 et de ses bordures 1,0. Les dalles de sol descendent à
  y = -2 (-2,09 au plus : dessous décalés de 0 à 0,09, invisibles, pour que la recherche des faces confondues reste
  rapide).
- Bandes (demi-largeurs) : pelouse |x| ≤ 205, |z| ≤ 301 ; trottoir intérieur → 217 / 313 ; route → 253 / 349 ;
  trottoir extérieur → **271 / 367 = ligne des façades** ; couronne jusqu'à 351 / 447 (80 de profondeur).

## 2. Assets : signature, origine, avant, yaw

```python
from kit import Builder, rot_x, rot_y, rot_z, shade, mix, varier
from kit import lumiere, lumiere_lanterne, LANTERNE      # lanternes et braseros qui éclairent (§ 10)
from palette import P, c, schema, SCHEMAS, ZONES
import plan

def tour_galettes(b, variant=0, hauteur=200, diametre=54, quai=None, **params):
    s = schema("tour_galettes", variant)          # couleurs résolues "#RRGGBB"
    with b.group("Fut"):
        ...
    return {"emprise": (diametre, diametre), "hauteur": hauteur, "ame": rayon_du_fut}
```

- Signature : `f(b, variant=0, **params) -> dict`, paramètres **nommés** exactement comme dans `SPECS.md` (on peut
  en ajouter d'autres, facultatifs, avec une valeur par défaut). Le dict renvoyé contient au moins
  `"emprise": (x, z)` et `"hauteur": h` ; les pièces hautes ajoutent `"ame"` (rayon du corps plein, pour accrocher les
  guirlandes) ; le piton ajoute `"sommet"` et `"plateau"`.
- **Origine : centre de l'emprise au sol, y = 0** au sol de l'asset. Un objet volant (nuage, lanterne volante, l'île : niveau de sa
  bouche) a son origine en son centre (ou au point défini dans sa fiche), à l'altitude où `carte.py` le pose.
- **L'avant regarde -Z local.** `carte.py` pose avec `with b.at((x, y, z), yaw=…, group=…)` : l'avant regarde alors
  `(-sin yaw, 0, -cos yaw)` et l'axe X local devient `(cos yaw, 0, -sin yaw)`. Couronne : est **yaw 90**, ouest
  **270**, nord **180**, sud **0**, coins 135 (NE), 225 (NO), 45 (SE), 315 (SO) : l'avant regarde toujours la carte.
- Dans la couronne, la **largeur** suit X local (le long de la façade) et la **profondeur** suit Z local, de
  `-profondeur/2` (avant, sur la ligne des façades) à `+profondeur/2` (arrière). Les façades arrière ne se voient
  pas depuis la carte : elles peuvent rester simples (aplats), mais fermées (pas de vide visible d'en haut).
- Un asset ne pose **jamais de sol** sous lui (carte.py peint tout le sol) ; il pose son propre socle ou ses
  marches s'il en a.
- Aléatoire : `b.rng` uniquement (jamais `random`) ; la carte doit se reconstruire à l'identique.

## 3. Studs

- `studs="top"` sur **tous les dessus plats** : sols, socles, plateaux, rebords, toits plats, assises, marches,
  dessus des disques de chapeau et des galettes de bloc. Dans Roblox : Plastic + SurfaceType.Studs (aucune image).
- **Jamais** de studs sur un mur, un flanc de cylindre, un ellipsoïde (le kit refuse), une pièce Neon ou Glass.
  Sur un cylindre, seuls les disques des bouts en portent.
- Dalles de sol (carte.py) : tailles et coins **entiers** (studs raccordés) ; cases de la pelouse sur les multiples
  de 32, dalles du trottoir intérieur et de l'allée de l'esplanade sur les multiples de 8. Incrustations de la route
  sur des coins entiers aussi (tirets sur [235, 236]).
- Les assets ronds n'ont pas à s'aligner sur les dalles ; leurs dessus portent des studs quand même.

## 4. Groupes (Models Roblox) et repères

- Groupes racine posés par `carte.py` : `Sol` (pelouse en damier, sol de la couronne, esplanade ; découpé en blocs
  de 64), `Trottoirs` (dalles, planches, bordures), `Routes` (voies, tirets, passages), `Tapis` (bande, bordures,
  liserés, chevrons), `Centre` (un sous-modèle par pièce : `Vente`, `Machine`, `Monument`, `Vitrine`, `Quetes`,
  `Apparition`, `Kiosque_Ouest`, `Kiosque_Est`, `Portail`), `Tours` (un sous-modèle par emplacement, nommé par son
  id de `CEINTURE` : `E-T-320`, `N-R1-05`, `Coin_NE`… ; le piton d'une pièce haute dans `Tours/<id>/Socle` ; plus
  `Tours/MurDeFond`, `Tours/Limites` (barrière invisible des façades), `Tours/FondsDeBaie` et `Tours/MursDAngle` ;
  le sanctuaire de l'esplanade est `F-R1-04`), `Ciel` (`Onigashima`, `Nuages`, `Brumes`, `Lanternes`,
  `Guirlandes`, `CouronneLointaine` ; modèle `Persistent` dans Roblox), `Mobilier` (un sous-modèle par pose, nommé
  par son id), `Reperes` (dossier), `TracesParcelles` (facultatif, supprimable).
- Dans un asset, des sous-groupes parlants (`Socle`, `Fut`, `Galettes`, `Dome`, `Hublots`, `Neon`…) aident la
  relecture dans l'Explorer ; noms français génériques, **jamais un nom de la licence**.
- Repères (`plan.REPERES`, posés par carte.py avec `b.repere`) : `Spawn` (0, 0, 205) regard vers le nord ;
  `Parcelle_W1…W4`, `Parcelle_E1…E4` (emprises complètes 110 (x) × 102 (z) au sol) ; `Entree_W1…E4` (bandes d'entrée
  16 (x) × 102 (z), |x| 65 → 81) ; `Tapis_Debut`, `Tapis_Fin`, `Tapis_01…08` (sommets de l'axe du tapis dans le sens
  du flux) ; `Vente`, `Machine`, `Monument`, `Vitrine`, `Quetes`, `ZoneVente` (40 × 20, centre (-15 ; 235)) ;
  `Apparition_W1…E4`. Invisibles, sans collision, détectables ; repères de zone de 8 de haut (bas au sol).
  **Convention des parcelles** : l'avant (-Z local, `LookVector`) de `Parcelle_X` et `Entree_X` regarde le tapis
  (côté E : yaw 90 ; côté W : yaw 270) ; taille locale (102, 8, 110) et (102, 8, 16). Une base dont l'entrée regarde
  -Z se pose par `base:PivotTo(Reperes.Parcelle_X.CFrame * CFrame.new(0, -4, 0))` (le CFrame d'un repère est au
  centre de sa boîte, 4 au-dessus du sol). `carte.verifications` contrôle ces boîtes (0,01 près).
  Plus de `Portail_Ouest` / `Portail_Est` (le juge n'a rien vu de haut sur les têtes du tapis).

## 5. Couleurs et matériaux

- **Uniquement `palette.py`** : `c("orange")`, `rgb(...)`, `schema("tour_galettes", variant)` (variante k = V(k+1) de
  la bible), `ZONES[cote]`, `RAYURES`, `ANNEAUX`. Tons dérivés permis : `shade(c, 0,6 à 1,25)`, `mix(a, b, t)` ;
  `varier(c, b.rng, 0,03)` seulement pour le végétal et les nuages.
- Accord : une dominante (60-70 %) + une secondaire (20-30 %) + un accent (≤ 10 %), plus `blanc_labo` ou `creme`
  pour piliers et socles ; chaud contre froid ; rayures à deux valeurs opposées ; l'or seulement pour anneaux,
  épis, fleurons, chevrons et gardes ; couleurs de `palette.py` seulement (STYLE.md § 2), règles de nuit § 8 bis.
- Matériaux : `SmoothPlastic` (défaut) ; `Plastic` automatiquement quand une pièce porte des studs ; **Neon** pour les
  lanternes, fenêtres (derrière barreaux), liserés, brume et rubans (aucun aplat pâle de plus de 6 × 6 hors des yeux
  du crâne) ; **Glass** ou transparence pour l'eau des étangs (0,3) et les halos d'éclairs, jamais empilés. Interdits : Wood, Brick, Concrete, Slate, Metal,
  Grass, Sand, Fabric, Foil. `Reflectance` 0 (0,1 au plus sur le verre).
- Aucun Neon au sol (pelouse, route, trottoirs) : avec le Bloom de Roblox il éblouit.

## 6. Budgets

- Carte entière : **≤ 24 000 pièces (cible 20 000-22 000), ≤ 1 500 Neon, ≤ 400 transparentes, ≤ 160 lumières**
  (PointLight : `plan.BUDGET_LUMIERES`, § 10).
- Plafonds par module et par appel : `plan.BUDGETS` et `plan.BUDGET_FONCTION` (`plan.budget_appel(fonction,
  params)` les résout). `carte.py` mesure chaque appel (pièces ajoutées) et liste les dépassements (`hors_budget`).
- Chaque constructeur rapporte, par fonction et par variante : pièces, Neon, transparentes, lumières, emprise,
  hauteur.
- Économies (STYLE.md § 3.4 et OUTILS.md) : un grand aplat = un bloc ; `anneau` avec `n` adapté au rayon (12-16
  sous 6, 24 jusqu'à 20, 32-48 au-delà) ; `disque` plein quand le trou ne se voit pas ; détails (fentes, hublots)
  sur la **moitié vue** seulement (l'avant ± 70°) pour la couronne ; le dos des bâtiments de la couronne est simple.

## 7. Pièges et règles de propreté

- **Faces confondues** (scintillement dans Roblox, taches noires dans Cycles) : tout détail posé sur une face
  dépasse de 0,05 à 0,1 au moins ; deux pièces qui se croisent n'ont jamais leur dessus au même niveau. Contrôle :
  `kit.faces_confondues(b.parts)` (liste vide exigée) et `kit.controles(b.parts)["problemes"]` vide.
- **Moitié basse des ellipsoïdes** toujours cachée (tambour ou fût au moins aussi haut que le dôme, ou cloche
  « dessous » : STYLE.md § 3.0) ; `res.info["dessous_visible"]` du kit signale un tambour trop court.
- **Octogones** : jamais deux carrés à 45° (étoile à 8 branches) ; cylindre, ou 2 blocs + 4 coins, ou
  `disque(n=8, rayon_int=…)` / `anneau(n=8)`.
- **Rien ne flotte par accident** : ce qui vole est voulu et lisible (l'île, nuages, brumes, lanternes volantes,
  guirlandes accrochées dans le corps des pièces) ; tout le reste repose sur
  quelque chose. Hublots et cadres collés au mur (épaisseur 0,4 + f²/2R sur un mur courbe).
- **Tailles** : 0,1 au minimum sur chaque axe, 2 048 au maximum. Positions et tailles au 1/10 de stud de préférence.
- **Collisions** : petits détails, halos, antennes, fentes, colliers, palmes : `collide=False` (et
  `shadow=False` pour les très fins ou lumineux). Ellipsoïdes à portée de main : `collide=False`, la collision vient
  du fût ou d'un bloc invisible ajusté. Ce que le joueur touche (socles, comptoirs, marches, murs des boutiques) a
  une collision franche.
- **Hauteur libre** : rien de large (aire horizontale > 64 studs²) suspendu entre 5 et 40 au-dessus d'une zone
  praticable (pelouse, trottoirs, route) — la caméra Roblox sauterait. Permis (liste blanche de
  carte.py) : le toit du stand, les kiosques, les torii, les arbres, bambous, ombrelles de bancs, lanternes sur
  poteau, l'étang. Lanternes volantes et brumes : ≥ 45 au-dessus du praticable ; guirlandes : ≥ 40.
- **Couronne** : rien devant la ligne des façades (d < 0) sauf enseignes plates de moins de 1,5 de saillie au-dessus
  de y = 8 ; une tour reste dans son disque au sol (`diametre`) ; ce qui la dépasse (bords de chapeau, soucoupes,
  halos) est au-dessus de y = 40.
- **Pelouse** : les 8 parcelles et leurs escaliers restent **vides** (seulement la pelouse, les repères et, si on
  les garde, les traces au sol). Rien de solide dans les allées `plan.COULOIRS_MARCHE` (|x| 56,5 → 80 sur toute la
  longueur des rangées). Le décor de pelouse ne va que dans la marge extérieure (|x| 191 → 205), les écarts entre
  rangées (sans barrer le passage), le U autour des pièces du centre et les marges nord et sud.

## 8. Propriété intellectuelle (Roblox retire les contenus sous licence)

Règle du dépôt (CLAUDE.md) : aucun nom, emblème ni personnage de la licence ; éléments génériques seulement.
Liste de contrôle de la bible (STYLE.md § 6.3), à appliquer par chaque constructeur :

- **Aucun texte dans la carte** (pas de `p.label`) : noren, lanternes, bannières, plaques, ema, sotoba, montants de
  torii, tonneaux et enseignes restent **unis** ; pas de kanji, de lettres ni de chiffres. Les mots du jeu (vendre,
  quêtes) sont affichés par l'interface du jeu, pas par le décor.
- **Aucun emblème** : ni drapeau de pirate ou tête de mort d'équipage, ni os croisés près du crâne, ni motif de crâne
  sur une voile ou une bannière, ni blason de clan (les abouts de tuiles et les faces des lanternes sont des disques
  unis). Les nobori, s'il y en a, sont des aplats de couleur sans signe.
- **Aucun personnage ni créature nommée** : pas de dragon, pas de carpe géante, pas d'humain, pas de statue de
  personnage. Permis : komainu, renards, masques d'oni génériques, crâne d'oni rocheux générique (l'île), katana
  générique (aucun sabre nommé), torii, sanctuaires, pagodes, châteaux, maisons de l'époque d'Edo, lanternes, cerisiers,
  pins, bambous, navires de bois à voiles unies.
- **Noms** : groupes et pièces en français simple (« Ile_Crane », « Pagode », « Machiya », « Donjon »…). Jamais
  « Wano », « Kaido », « One Piece », « Beasts », « Flower Capital » ni nom de personnage. « Onigashima » (l'île aux
  démons du conte de Momotarō) seulement comme nom du modèle et des fichiers (`CarteOnigashima`) ; le modèle publié
  pourra prendre un nom neutre : décision de l'utilisateur.
- **Composition** : on recompose des archétypes génériques (ville japonaise de nuit, pitons, pagodes, donjons, île au
  crâne) dans le plan du jeu de l'utilisateur ; on ne recopie ni un plan, ni un décor, ni une image des références
  (aucune décalcomanie ni texture tirée des références).

## 8 bis. Lisibilité de nuit (règle de la carte)

La carte se voit de nuit (`plan.AMBIANCE = "nuit"`). Règles R1-R7 de STYLE.md § 2.1, rappelées dans `palette.py` :
bases non Neon de valeur V ≥ 0,25 ; voisins à ΔV ≥ 0,10 (ou chaud contre froid) ; façades tournées vers la pelouse
claires ou à fenêtres chaudes (la lune est au nord : elles sont en contre-jour) ; liseré clair en haut de ce qui se
découpe sur le ciel ; vapeur (brume, bords de nuages) en Neon atténué ; Neon chaud le plus vif réservé au crâne ;
au plus 10-15 % de chaud et 10 % de violet surnaturel par image. Juger chaque asset dans les deux ambiances
(`apercu.py` nuit par défaut, `--ambiance jour` pour les formes).

## 9. Contrôles et commandes

```bash
cd /home/user/-/roblox/carte-onigashima
PY=/tmp/claude-0/s/468800367381/scratchpad/bvenv/bin/python
$PY apercu.py assets.tours_rondes:tour_galettes --variant 0 --params '{"hauteur": 200, "diametre": 54}' \
    --res 1200x675 --samples 12                       # vues A (3/4 avant) et B (3/4 arrière), de nuit ; lire les PNG avec Read
$PY apercu.py assets.tours_rondes:tour_galettes --ambiance jour --res 1200x675 --samples 12   # formes et couleurs de jour
$PY apercu.py assets.tours_rondes:tour_galettes --cam="0,60,-260" --target-pt="0,90,0" --fov 40   # vue lointaine
$PY carte.py --stats                                  # build/parts.json + vérifications, lumières comprises (sans Blender)
$PY rendu.py --rapide --sans-export --vues capture1 --res 1000x539 --echantillons 12
```

- Processeur partagé (4 cœurs, jusqu'à 6 agents) : aperçus ≤ 1200 × 675, 12 à 16 échantillons, **un seul rendu
  Blender à la fois**, pas de rendu inutile. Fichiers de travail dans
  `/tmp/claude-0/s/468800367381/scratchpad/oni/build/<module>/` (option `--dossier` d'`apercu.py` et de `rendu.py`),
  jamais dans le dossier de la carte.
- Avant de livrer un asset (STYLE.md § 9.2) : rendus A et B regardés ; couleurs de la palette ; aucune moitié basse
  d'ellipsoïde visible, rien qui flotte par erreur ; studs seulement sur les dessus ; Neon ≤ 10 % des pièces de
  l'asset (hors anneaux lumineux voulus) ; verre isolé ; collisions sensées ; aucun texte, logo, visage, personnage ;
  pièces dans le budget ; `faces_confondues` vide.
- Ne jamais lancer git (l'orchestrateur s'en charge). Ne modifier que ses propres fichiers.

## 10. Lumières (PointLight) et nuit

La carte se voit **de nuit** par défaut (`plan.AMBIANCE = "nuit"` : aperçus, rendus et place de démo). Le Neon
brille sans éclairer ses voisins (dans Roblox comme dans les rendus) : ce qui doit **éclairer** (flaque de lumière
chaude au sol, façade qui rougeoie) porte une lumière. API : OUTILS.md, « Lumières (PointLight) ».

- **Porteuse** : la pièce lumineuse elle-même (cœur Neon d'un lampion, braise, fenêtre allumée), jamais le cadre,
  le toit ou le socle : `b.ball(..., material="Neon", lumiere=lumiere_lanterne())`. Sans couleur donnée, la lumière
  prend celle de la pièce. Pour éclairer depuis un point vide (sous un auvent, au centre d'un anneau, dans une
  maison) : `b.point_lumineux(centre, lumiere(couleur, portee, luminosite))`.
- **Budget : ≤ 160 lumières pour toute la carte** (`plan.BUDGET_LUMIERES`, compté par `carte.py --stats`, par
  module dans `par_module`). Les mettre là où le joueur passe et regarde (apparition, allées, devantures) ; dans
  une rangée de lanternes, une sur deux ou trois porte une lumière, les autres restent en Neon seul. Peu ou pas de
  lumières dans le lointain (île du ciel, dos des façades) : de loin, le Neon et le Bloom se voient, une PointLight
  à peine.
- **Réglages** : `lumiere_lanterne()` (14 studs, luminosité 1,2) pour les lanternes ; portée 8-20 en général,
  30-60 pour une grande source rare (brasero, porte rougeoyante) ; luminosité 0,5-2 (au-delà, les surfaces
  proches blanchissent). **`ombres=False`** partout, sauf deux ou trois sources voulues près de l'apparition.
- **Espacement** : pas deux lumières à moins de 6 studs l'une de l'autre (une seule, plus forte). Sans ombres, la
  lumière traverse les pièces : une lanterne contre un mur éclaire aussi l'autre côté, jusqu'à sa portée ; si
  l'autre côté se voit, écarter la lanterne ou réduire sa portée.
- **Lisibilité** : l'ambiance de nuit (lumière d'ambiance violette, jamais noire) suffit à lire la carte ; les
  lumières ajoutent des accents, elles ne rendent pas un passage praticable visible : sols et bords restent
  lisibles par leurs couleurs.
- **Lune** : le ciel de la place de démo montre une lune au nord (entre nord-ouest et nord-nord-est, environ
  25-30° au-dessus de l'horizon vue de l'apparition). Une lune construite en pièces impose `"lune_ciel": False`
  dans `carte.meta()` (sinon deux lunes).
- **Contrôle** : aperçu de nuit (défaut d'`apercu.py`) pour juger les lumières, aperçu `--ambiance jour` pour les
  formes et les couleurs ; `controles(...)["lumieres"]` donne le nombre de lumières de l'asset.
