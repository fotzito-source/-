# Analyse de la vidéo de référence : « GT3 New York »

Les temps sont ceux de l'enregistrement d'écran fourni (24,96 s). La vidéo d'origine dure 27 s : l'enregistrement commence environ 3,5 s après son début, donc **l'introduction manque**.

Tout a été mesuré image par image, puis contre-vérifié par une deuxième passe chargée de chercher les erreurs. Le son a été mesuré, pas écouté.

## 1. L'essentiel

1. **Dans cette vidéo, rien n'est filmé.** Le bureau, le clavier, l'écran, la chambre et la ville sont un seul décor 3D.
2. **La vraie méthode « chambre filmée + 3D » est ailleurs** : dans l'autre fichier aperçu à la fin (24,64 s), dont le titre se termine par « Q3 devient GT2 RS - burn et nitro ». On y voit un vrai parking et une vraie main. C'est le modèle à demander si on peut l'obtenir.
3. Cette référence apprend donc très bien **le jeu de la mascotte, le rythme, la lumière et les ombres**. Elle n'apprend pas l'incrustation dans une vraie vidéo.
4. Pour un vrai plan filmé au téléphone, il faut ajouter quatre étapes qui n'existent pas ici : retrouver le trajet du téléphone, recopier les vraies lumières, refaire les vrais objets en volumes invisibles, imiter le flou et la mise au point.

### Pourquoi on peut l'affirmer

| Moment | Ce qu'on voit | Pourquoi c'est impossible en filmé |
|---|---|---|
| 1,2 à 3,4 s | La caméra passe à environ 1 cm des touches, tout reste net | Un téléphone ne tient pas là et ne ferait pas la mise au point |
| 11,35 à 11,95 s | La caméra se retourne sans coupe vers l'autre côté de la pièce | On ne voit ni personne, ni téléphone |
| 13,26 à 13,54 s | Bureau, bibliothèque et rue sont dans la même image, avec une seule perspective | La caméra sort réellement par le trou de l'écran |

## 2. Le déroulé

Un seul plan, 30 images par seconde, aucune coupe. Vingt temps forts, soit un toutes les 1,2 s, et trois pauses.

| Temps | Ce qui se passe | Ce qui le rend efficace |
|---|---|---|
| 0,00 – 0,35 | Un éclair sort de l'écran et frappe le clavier. Le personnage est coupé en deux | L'écran, déjà dans le décor, est la source de tout |
| 0,35 – 1,13 | Une touche flashe, devient jaune, puis se soulève. Le personnage sursaute | Il regarde la touche, donc nous aussi |
| **1,13 – 2,10** | **Pause** : la touche tremble, presque rien ne bouge | L'attente donne du poids à la suite |
| 2,10 – 4,80 | La touche devient une voiture, pièce par pièce, de l'avant vers l'arrière | Les pièces arrivent dans l'ordre où la caméra les regarde |
| 4,80 – 6,00 | La voiture est finie, le personnage saute de joie | Réaction 4 à 5 images après l'événement |
| 6,00 – 9,20 | Dérapage d'un tour et demi sur le clavier, traces de pneus | Les traces restent ensuite dans le décor |
| 8,12 – 9,70 | Une route se construit dalle par dalle vers l'écran | Sa naissance est cachée par la fumée |
| 9,12 – 10,17 | Le personnage court après la voiture et passe tout près de l'objectif | Le passage près de l'objectif prouve qu'il est dans l'espace |
| 10,08 – 10,88 | Flamme bleue : deux ratés, puis la poussée | Presque un silence juste avant (10,51 s) |
| 10,88 – 11,35 | L'écran casse | L'échange se fait en **une seule image**, sous des fissures blanches |
| 11,35 – 11,78 | La caméra se retourne d'un coup (130 à 170°) | Départ en 8 images, freinage deux fois plus long |
| **11,78 – 12,70** | **Pause comique** : le personnage seul, mains sur la tête | Presque une seconde sans action : c'est le gag |
| 12,70 – 14,34 | Recul très rapide à travers l'écran, la voiture vole au-dessus de New York | L'ombre au sol, détachée, raconte la hauteur |
| 14,34 – 19,32 | Atterrissage, flammes orange, tour complet autour de la voiture pendant que la ville se construit | La voiture reste fixe au centre, tout le reste bouge |
| 19,32 – 21,30 | Dernier dérapage, arrêt face caméra | — |
| **21,30 – 23,56** | **Pose finale** et trois appels de phares | Un dernier petit geste 0,3 s avant la fin |

## 3. La caméra

- **Objectif** : grand angle fixe, sans zoom. Environ 55 à 58° de large, soit 18 à 19,5 mm dans Blender.
- **Distance** : tout le trajet sur le bureau tient dans un volume d'environ 20 × 15 × 12 cm. L'impression de grandeur vient de la proximité, pas de la vitesse.
- **Mouvement** : chaque arrivée freine deux fois plus longtemps qu'elle n'accélère, avec un petit dépassement. Un roulis lent de 6° environ. **Aucun tremblement** ajouté.
- **Flou de mouvement** : environ 0,3 image. Le réglage par défaut de Blender (0,5) est trop fort.
- **Profondeur de champ** : aucune, tout est net. À ne pas copier sur un vrai plan de téléphone.

## 4. Ce qui donne l'impression que les objets sont vraiment là

Du plus important au moins important (ce classement est un jugement, le reste est mesuré) :

1. **L'ombre de contact.** Sous le personnage, le bois ne garde que 34 % de sa lumière, puis 42 %, puis 55 % en s'éloignant. L'ombre suit le relief des touches et garde la couleur du bois : elle n'est jamais grise.
2. **La même lumière pour tous.** Une grande source douce, en haut à gauche. Le côté éclairé est environ 3 fois plus clair que l'autre.
3. **Les échanges de couleur.** Le bois devient orangé sous le personnage, la barre d'espace se teinte sous la touche jaune.
4. **Les effets éclairent le décor.** La flamme bleue bleuit la route, les flammes orange rendent le bitume 4 fois plus clair autour d'elles.
5. **Les reflets.** Les vitres de la voiture reflètent l'écran, les yeux noirs brillants du personnage accrochent la pièce.
6. **Les passages devant et derrière.** Le personnage surgit derrière le capot, passe dans la fumée.

### Ses défauts, à ne pas reprendre
- L'animation de l'écran est une boucle de 4 dessins qui n'éclaire jamais la pièce.
- La lampe blanche n'a pas de halo, les surfaces sont trop propres.
- Il n'y a ni flou d'arrière-plan ni grain.

## 5. Le jeu de la mascotte

- Elle est le **témoin** : à l'image 31 % du temps. La voiture fait le spectacle, elle donne l'émotion.
- **Pas de bouche, visage fixe.** Tout passe par trois ou quatre poses très lisibles : bras en l'air, mains sur la tête, bond en arrière, bras tendu.
- **Rythme d'un geste** : 2 à 4 images pour changer de pose, 4 à 5 pour se poser, 10 à 20 images de tenue.
- **Réaction** : 2 à 6 images après l'événement.
- **Sauts** : 12 à 13 images, environ une demi-largeur de corps. C'est 4 à 5 fois plus lent que la vraie pesanteur à cette taille, et c'est ce qui les rend lisibles.
- **Taille à l'image** : 15 à 34 % de la largeur quand elle regarde, 43 à 49 % quand elle est le sujet.

## 6. Le son (mesuré)

- Musique électronique à 137 battements par minute. Les gros impacts tombent sur les temps, les petits événements non.
- Les graves sont retirés de 9,4 à 14,9 s, puis reviennent avec la ville.
- Une voix probable accompagne la pause comique.
- Le son a environ 0,1 s de retard sur l'image dans l'enregistrement.

## 7. Comment ce genre de vidéo se fabrique dans Blender

| Élément | Méthode |
|---|---|
| Plan unique | Une seule caméra animée, qui vise un repère invisible |
| Voiture qui s'assemble | Chaque pièce a deux positions (éclatée, en place), décalées de 2 à 4 images |
| Route et ville | Objets répartis le long d'un tracé, avec un retard selon leur distance |
| Écran cassé | Deux versions de l'écran, échangées en une image sous des fissures blanches |
| Traces de pneus | Image révélée petit à petit par un masque |
| Lumière des effets | Objets lumineux et lampes animées en même temps que l'effet |

## 8. Ce que ça change pour une vraie vidéo filmée

| Dans la référence | Sur un plan filmé au téléphone |
|---|---|
| La caméra est inventée et suit l'action | Le trajet est déjà fixé : c'est la mascotte qui doit donner l'impression de guider la caméra |
| Demi-tour, traversée de l'écran, tour complet | Impossible sans refaire toute la pièce en 3D |
| Le décor reçoit les ombres tout seul | Il faut refaire le bureau en volumes invisibles, qui servent à recevoir les ombres et à cacher la mascotte |
| Tout est net | La mise au point du téléphone bouge, il faut la suivre |
| Grand angle, au ras du bureau | Téléphone tenu plus haut : la mascotte doit lever la tête vers l'objectif |

**Repris pour notre plan** : une mascotte qui sort d'un objet du bureau, un seul événement à la fois, des poses franches et tenues, la tête qui part avant le corps, une réaction à ce qu'il y a sur le bureau, une pose finale tenue avec un dernier petit geste.

## 9. Limites de cette analyse

- Introduction non vue, sauf sa première image (23,96 s).
- Une seule image visible du second fichier : impossible de juger ses mouvements.
- Enregistrement d'écran en petite taille (364 × 632 pixels utiles) : les très fins détails sont perdus.
- Non tranché : la fumée est-elle un vrai volume ou des images plates ? Le décor copie-t-il une vraie chambre ?
