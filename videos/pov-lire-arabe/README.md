# POV : « Tu veux lire l'arabe, mais… »

Vidéo promotionnelle verticale de 43 s pour Nuraq. Il bute sur un mot arabe, la mascotte sort de l'écran du PC, saute dans son téléphone et lui montre l'app. À la fin, il relit le mot sans effort, et la vidéo boucle.

| Fichier | Contenu |
|---|---|
| `nuraq-pov.mp4` | La vidéo à publier, 1080 × 1920, 30 i/s |
| `nuraq-pov-sans-choeur.mp4` | La même, avec les voix et les bruitages seulement : pour poser un autre anachid dessus |
| `scenario.json` | Textes, temps, mot arabe : **le fichier à modifier en premier** |
| `plans/` | Les plans 3D déjà calculés, réutilisés par le montage |
| `images/` | La planche du découpage et les cadres à tourner |
| `blender/fichiers/` | Les scènes à ouvrir dans Blender 5, avec toute l'animation en images clés |

## Bande-son

Il n'y a **aucune musique et aucun instrument**. Ce qui porte la vidéo est un anachid original : quatorze voix d'hommes, sans paroles.

| Élément | Ce que c'est |
|---|---|
| L'homme | Erwan (Cartesia), accent parisien |
| La mascotte | Solène (Cartesia), la voix du spot Nuraq |
| Les lettres et le mot arabes | Rania (Cartesia) |
| Le chœur | Voyelles tenues par des voix de synthèse, reposées sur une mélodie écrite pour la vidéo (`son/choeur.py`) |
| Les bruitages | Souffles, bulles et gouttes, sans note tenue : ni clochette, ni carillon, ni percussion |

Le chœur n'a pas de paroles : il n'y a donc aucun texte religieux à vérifier.

- **Plus ou moins de chœur** : dans `son/son.py`, `C_DB` règle son niveau général et `MARGE` la distance qu'il garde sous la voix pendant une réplique (en décibels).
- **Un autre anachid** : pose-le sur `nuraq-pov-sans-choeur.mp4`, à condition d'en avoir les droits et qu'il soit sans instrument.
- **Une autre voix** : voir l'en-tête de `voix/voix.py`. Les lèvres du plan `2b-soupir` suivent la voix : si cette réplique change, recalculer le plan.

## Choix faits

| Question du brief | Choix | Pourquoi |
|---|---|---|
| Le mot | كِتَاب, *kitâb*, « livre » | Mot courant, déjà enseigné dans l'app (niveau 4, « livre ou Écriture »), et ce n'est pas un verset. Ses quatre lettres se montrent bien, et la mascotte tient déjà un livre |
| La phrase de la mascotte | « Tu veux apprendre ? Viens, je te montre ! » | Celle du brief |
| Le bénéfice principal | Lire | C'est le problème posé au début. La voix et la série viennent en appui |
| L'appel à l'action | « Lien en bio » | Celui du brief |
| La durée | 43 s | La cinématique dure 20 s, comme demandé |

## Découpage

![Planche du découpage](images/planche.jpg)

| Temps | Plan | Cadre | Ce qu'on voit |
|---|---|---|---|
| 0 – 3 s | `1-accroche` | A | Affalé, il fait défiler. « POV : tu veux lire l'arabe, mais… » |
| 3 – 6 s | `2a-mot` | B | Il tombe sur le mot et bégaie : « Ki… ka… kit… euh… » |
| 6 – 9 s | `2b-soupir` | A serré | « Ah… j'aimerais trop apprendre à lire l'arabe. » |
| 9 – 12,6 s | `3-apparition` | A → C | La caméra file vers le PC, la mascotte sort de l'écran |
| 12,6 – 14,1 s | `4a-saut` | A serré | « Hop ! » Elle saute vers le téléphone, qui s'illumine |
| 14,1 – 16 s | `4b-plongeon` | B | Elle plonge dans l'écran, la caméra la suit |
| 16 – 36 s | `5-cinematique` | motion design | Lettres → mot → leçons → exercice → voix → série → logo |
| 36 – 38,8 s | `6a-relit` | B | Retour au même mot : « Kitâb… livre ! » |
| 38,8 – 43 s | `6b-appel` | A | Il sourit, « Nuraq, lien en bio », puis reprend la pose du début |

La cinématique est réglée sur 120 battements par minute, comme le chœur : chaque lettre, chaque leçon validée et chaque jour de série tombe sur un temps.

## Si tu veux tourner de vraies images un jour

La vidéo est finie telle quelle. Ce plan de tournage ne sert que pour remplacer la 3D par de vraies prises.

![Les quatre cadres](images/cadres.jpg)

Filme en vertical, en 4K si possible : les zooms pourront se faire au montage. Bloque l'exposition et la mise au point. Lumière du soir, avec une lampe violette ou l'écran du PC comme source visible.

**Cadre A, plan large fixe** (plans 1, 2b, 4a, 6b)
- Trépied à environ 2,90 m de toi, à 1,30 m du sol, téléphone en zoom ×1,5 à ×2.
- Toi dans la moitié droite, le PC dans la moitié gauche, un peu en retrait.
- Garde le tiers haut de l'image vide : c'est la place du texte.
- Garde vide l'espace entre le PC et ton téléphone : c'est la trajectoire de la mascotte.

**Cadre B, vue subjective du téléphone** (plans 2a, 4b, 6a)
- La caméra est à la place de tes yeux, le téléphone bien en face, tenu de la main droite.
- Le mot doit être affiché à l'écran, ou un écran vert si l'image doit être ajoutée après.

**Cadre C, gros plan du PC** (plan 3)
- Même axe que le cadre A, jusqu'à ce que l'écran occupe toute la largeur.
- Fond violet uni à l'écran : la mascotte sera ajoutée par-dessus.

Ce qu'il faut jouer :
1. Affalé, tu fais défiler quatre fois, puis tu t'arrêtes net.
2. Tu soupires en disant ta phrase, sans regarder le PC.
3. Tu tournes la tête vers le PC, puis tu suis des yeux la mascotte jusqu'à ton téléphone. Quelqu'un éclaire ton visage au moment où elle y entre.
4. Tu lèves les yeux, tu souris, puis tu reprends **exactement** la pose du début, pour la boucle.

Enregistre les répliques `moi-*` à part, dans le calme, en plus du son des prises.

## Remplacer un élément

**Une vraie prise à la place d'un plan.** Dépose-la dans `plans/reel/` sous le nom du plan, par exemple `plans/reel/1-accroche.mp4`, calée au début de l'action. Elle est recadrée en 9:16 et remplace la 3D au montage suivant. Dans les plans 3, 4a et 4b, la mascotte devra être incrustée dans la prise.

**Une vraie voix.** Remplace le fichier du même nom dans `voix/` (WAV mono, 48 kHz), puis mets-le au niveau des autres avec `python3 voix/voix.py --niveau moi-2-soupir`.

**Un autre modèle de la mascotte.** Le plus simple est un fichier `.blend`, `.glb` ou `.fbx` dont la tête, le corps, les bras et les yeux sont des objets séparés, ou animés par un squelette. Il s'accroche dans `blender/mascotte.py` (méthode `pose`), ou à la main dans `blender/fichiers/pov-chambre.blend`, sur les objets vides `Mascotte.racine`, `.corps`, `.tete`, `.yeux`, `.bras_d`, `.coude_d`…, qui portent déjà tous ses mouvements.

## Refaire la vidéo

```bash
python3 son/son.py && node montage/monte.mjs    # son, puis montage → nuraq-pov*.mp4 (environ 4 minutes)
python3 son/son.py && node montage/monte.mjs --son   # seulement le son, sans recalculer l'image
node montage/monte.mjs --stills 1.5,10.4,21.2   # images de contrôle
```

Il faut Python avec numpy et scipy, Node avec Playwright, et ffmpeg. Blender ne sert que si un plan 3D change :

```bash
pip install bpy scipy pillow uharfbuzz fonttools scikit-image shapely
cd blender
./rendre_tout.sh 3-apparition     # un plan (sans argument : tous, environ une heure sur 4 cœurs)
python pistes.py                  # positions suivies, si un cadre ou un mouvement a changé
python emballe.py 3-apparition    # le range dans plans/
python exporte_blend.py           # met à jour les fichiers .blend
```

`python son/son.py --pistes` exporte aussi la voix, les effets, le chœur et l'ambiance séparément, pour CapCut ou Premiere.

## Contenus affichés

Tous les textes des écrans de l'app existent dans `nuraq-app` :
- **Parcours** : « Arabe coranique », sa description et ses quatre premiers niveaux.
- **Exercice** : « Quel signe distingue بَ de بِ ? », ses trois réponses et son explication, raccourcie.
- **Voix** : « Parler », « Je t'écoute… », « Réponse prête à valider », « Transcription ».
- **Série** : « jours de série », « Tes 7 derniers jours », +45 XP et +5 gemmes, soit les gains d'une leçon.

Deux écarts avec l'app actuelle, à garder en tête avant de publier :
- L'exercice à voix haute n'existe aujourd'hui que pour la Shahada. La vidéo le montre avec le mot « livre ».
- Le parcours « Arabe coranique » s'ouvre seulement après avoir terminé « Les Piliers ».

Le fil d'actualité du téléphone est fictif : aucune marque, aucun contenu réel.

## Licences

| Élément | Source | Licence |
|---|---|---|
| Logo, île, icônes de ressources, dessin de la mascotte | `nuraq-app` | Propriété de Nuraq |
| Poppins, Amiri | Google Fonts | SIL OFL |
| Icônes Feather | `feather-icons` | MIT |
| Modèles 3D, mélodie du chœur, bruitages | Créés pour cette vidéo | Aucun élément tiers |
| Voix, et voyelles du chœur | Cartesia | Usage commercial réservé aux abonnements payants, à partir de Pro ([tarifs](https://www.cartesia.ai/pricing), vus le 1er janvier 2027) |
