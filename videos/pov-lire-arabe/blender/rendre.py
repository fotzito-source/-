#!/usr/bin/env python3
"""Rendu d'un plan 3D, image par image (reprise automatique si le rendu est interrompu).

    python rendre.py 1-accroche                     # toutes les images du plan
    python rendre.py 3-apparition --part 0/4        # une image sur quatre (à lancer 4 fois en parallèle)
    python rendre.py 4a-saut --apercu --pas 3       # aperçu rapide, une image sur trois
    python rendre.py 5-lettres                      # lettres 3D de la cinématique (fond transparent)
    python rendre.py m-saute                        # boucle de la mascotte (fond transparent)

Sortie : rendu/<plan>/f00000.jpg (ou .png quand l'écran du téléphone est à incruster) et pistes.json.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ap = argparse.ArgumentParser()
ap.add_argument("plan")
ap.add_argument("--part", default="0/1")
ap.add_argument("--pas", type=int, default=1)
ap.add_argument("--de", type=int, default=0)
ap.add_argument("--a", type=int, default=10 ** 6)
ap.add_argument("--apercu", action="store_true")
ap.add_argument("--largeur", type=int, default=720)
ap.add_argument("--spp", type=int, default=8)
ap.add_argument("--sortie", default=None)
a = ap.parse_args()

from commun import FPS, PROJET, SCENARIO, reglages_rendu, rend  # noqa: E402

i, n = map(int, a.part.split("/"))
PLANS = {p["id"]: p for p in SCENARIO["plans"]}
hauteur = None
if a.plan in PLANS:                       # un plan « tourné » dans la chambre
    from scenes import Tournage as Plateau  # noqa: E402
    debut, total, alpha = PLANS[a.plan]["de"], round((PLANS[a.plan]["a"] - PLANS[a.plan]["de"]) * FPS), PLANS[a.plan]["cadre"] == "B"
elif a.plan == "5-lettres":               # lettres 3D de la cinématique
    from cinematique import Studio as Plateau  # noqa: E402
    debut, total, alpha = 16.0, round(6.5 * FPS), True
else:                                     # petite boucle de la mascotte
    from cinematique import BOUCLES, Studio  # noqa: E402
    Plateau = lambda: Studio(lettres=False)  # noqa: E731
    debut, total, alpha = None, BOUCLES[a.plan], True
    a.largeur = min(a.largeur, 480)
    hauteur = lambda l: round(l * 1.25)  # noqa: E731
if a.apercu:
    a.largeur, a.spp = 270, 2
hauteur = hauteur(a.largeur) if hauteur else round(a.largeur * 16 / 9)
sortie = Path(a.sortie) if a.sortie else PROJET / "rendu" / (a.plan + ("-apercu" if a.apercu else ""))
sortie.mkdir(parents=True, exist_ok=True)
t0 = time.time()
T = Plateau()
reglages_rendu(a.largeur, hauteur, a.spp, alpha=alpha)
print("scène prête", round(time.time() - t0, 1), "s", flush=True)
pistes, fait = {}, 0
images = range(a.de, min(total, a.a), a.pas)
for k, f in enumerate(images):
    if k % n != i:
        continue
    pistes[f] = T.regle(a.plan, f if debut is None else debut + f / FPS)
    img = sortie / f"f{f:05d}.{'png' if alpha else 'jpg'}"
    if not img.exists():
        tmp = sortie / f"tmp{i}-{f:05d}{img.suffix}"
        rend(tmp)
        os.replace(tmp, img)
        fait += 1
(sortie / f"pistes-{i}.json").write_text(json.dumps(pistes))
print(f"{a.plan} {a.part} : {fait} images en {time.time() - t0:.0f} s", flush=True)
