# Incruster la mascotte 3D dans une vidéo filmée au téléphone

La mascotte de l'app est ajoutée en 3D dans un plan filmé à l'iPhone (9,5 s, vertical, 4K). Elle sort de la trousse, salue, lit la feuille, fait un tour sur elle-même au-dessus du clavier, lit l'écran, sursaute au vrai bruit entendu dans la vidéo, revient saluer, puis repart vers la trousse : la vidéo peut tourner en boucle.

- `analyse-reference.md` : analyse de la vidéo qui a servi d'inspiration, et ce qu'on en reprend.
- `scripts/` : les programmes utilisés (ordre d'emploi plus bas).

**Ce dépôt est public.** La vidéo de la chambre, les images, le rendu final et les fichiers de la mascotte n'y sont donc pas. Ils ont été remis directement.

## La méthode en huit étapes

| Étape | Ce qu'on fait | Contrôle |
|---|---|---|
| 1. Caméra | Retrouver la position du téléphone à chaque image, à partir de points suivis dans la vidéo. L'échelle vient du clavier (19,05 mm entre deux touches) | Cônes et contours virtuels collés aux vrais objets : rien ne glisse |
| 2. Objets | Refaire en volumes simples et invisibles tout ce qui est sur le bureau : clavier touche par touche, classeur, manga, trousse, feuille, écrans | Contours projetés sur la vidéo |
| 3. Lumière | Retrouver les spots du plafond d'après les ombres et les zones claires du bureau | Boule grise et boule miroir posées à côté de vrais objets |
| 4. Image | Mesurer l'exposition, la mise au point et le flou de bougé, image par image | Flou de la mascotte comparé à celui du décor |
| 5. Jeu | Écrire les positions, les regards et les gestes | Bandes de vignettes, une par image |
| 6. Rendu | Deux calculs Blender (Cycles) par image : la mascotte seule, puis ce qu'elle change sur le décor (ombres, lueur). Son reflet dans l'écran est calculé à part (`reflet.py`), avec la brillance mesurée sur la vraie dalle | Une image sur huit d'abord, pour contrôler tout le plan tôt |
| 7. Assemblage | Tout remettre ensemble en lumière linéaire, avec la légère déformation de l'objectif, les noirs un peu relevés du téléphone et une netteté qui suit la vraie mise au point (`reglages.py`, `monter.py`) | La vidéo d'origine reste identique au bit près loin de la mascotte |
| 8. Relecture | Cinq relectures séparées (lumière, suivi, netteté, jeu, regard de spectateur), puis un tri | Corrections avant le rendu final |

## Ce qui fait la différence

Classé du plus visible au moins visible, d'après les relectures :

1. **Passer derrière et devant de vrais objets** : elle sort de la trousse, puis passe devant le cadre noir de l'écran. Une mascotte entièrement devant une surface unie a l'air collée.
2. **Les ombres sur le bureau et les touches**, dans la même direction que les vraies.
3. **Les mêmes noirs et les mêmes blancs que la vidéo** : les noirs du téléphone ne sont jamais tout à fait noirs, et la coque se règle sur les touches du clavier.
4. **Le reflet dans l'écran**, environ 4 % de lumière : discret, mais son absence se sent.
5. **Des lumières qui virent au blanc** : des yeux très lumineux ont un cœur blanc et un bord coloré, comme dans un vrai capteur.
6. **La même netteté** que les objets réels à la même distance, image par image.
7. **Rester à sa place dans la pièce** : quand le téléphone recule, la mascotte rapetisse avec le décor. Si elle garde la même taille, elle a l'air accrochée à l'objectif.

## Les programmes, dans l'ordre

| Étape | Programmes | Pour contrôler |
|---|---|---|
| 1. Caméra | `sfm_run.py`, `sfm_map2.py`, puis `klt.py`, `ba_klt.py`, `refine.py` pour la précision | `test_suivi.py` |
| 2. Objets | `geo.py` (volumes, à refaire pour chaque bureau), `textures.py` (couleurs renvoyées sur la mascotte) | `test_suivi.py` |
| 3. Lumière | `lum1.py` à `lum4.py` | `billes.py` |
| 4. Image | `photometric.py` (exposition), `focus1.py`, `focus2.py` (mise au point), `shutter.py` (temps de pose), `plancher.py` (écran sans reflet) | — |
| 5. Jeu | `traj.py` (**tout se règle ici**), `anim.py` | `cles.py` |
| 6. Rendu | `lance.sh`, qui appelle `rendu.py` et `scene.py` ; `reflet.py` | `compo_fin.py`, `voir_fin.py` |
| 7. Assemblage | `reglages.py`, `monter.py`, `encoder.sh` | `comparer.py` |
| Fichier Blender | `exporter_blend.py` | — |

Il faut Python 3.13, `bpy`, `pycolmap`, OpenCV, SciPy, OpenEXR et ffmpeg, sans carte graphique. Le dossier de travail reste hors du dépôt. Il contient `video.mov`, `mascotte/mascotte.blend`, et les programmes y rangent leurs calculs.

Une fois les étapes 1 à 4 faites, voici tout ce qu'il faut pour refaire la vidéo après une retouche du jeu :

```bash
export PROJET=/chemin/du/dossier/de/travail
export MASCOTTE_RACINE="nom de l'objet vide qui porte la mascotte dans le fichier Blender"
P=$PWD/scripts; cd "$PROJET"
python $P/anim.py                                   # positions, image par image
$P/lance.sh A rendu 1 32                            # la mascotte seule (environ 50 min sur 4 cœurs)
$P/lance.sh B rendu .375 12                         # ombres et lueurs (environ 40 min)
python $P/reflet.py poses.npz reflets 80:285:1      # reflet dans l'écran
python $P/monter.py rendu montage 0 286 reflets     # assemblage en 4K
$P/encoder.sh montage video-finale                  # 4K et 1080p, son d'origine, aucune métadonnée
```

`lance.sh` reprend là où il s'est arrêté : pour refaire quelques images, effacer leurs fichiers et le relancer.

## Pour la prochaine vidéo : comment filmer

- **Bouger lentement** et s'arrêter une ou deux secondes là où la mascotte doit jouer.
- **Verrouiller la mise au point et l'exposition** (appui long sur l'écran de l'iPhone).
- **Garder au moins un objet de taille connue** dans le champ : clavier, carte, feuille A4.
- **Laisser de la place libre** au milieu de l'image pour la mascotte.
- **Ranger ce qui est privé** : messages, prénom, cours, fenêtres ouvertes.
- Filmer en plus, si possible, **trois secondes avec un petit objet blanc posé à la place de la mascotte** : on obtient la vraie ombre à imiter.
- Éviter le HDR (Réglages > Appareil photo > Enregistrer une vidéo) : la vidéo normale suffit.
