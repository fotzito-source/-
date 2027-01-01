#!/usr/bin/env python3
"""Calcule les positions suivies à l'image (coins de l'écran du téléphone, mascotte…) sans rien rendre.

    python pistes.py        # écrit plans/<plan>.json ; à relancer si l'animation ou les cadres changent
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import FPS, PROJET, SCENARIO, reglages_rendu  # noqa: E402

sortie = PROJET / "plans"
sortie.mkdir(exist_ok=True)


def ecrit(nom, lignes):
    lignes = [{k: v[:2] for k, v in q.items() if k != "masc_haut"} for q in lignes]
    (sortie / f"{nom}.json").write_text(json.dumps(lignes, separators=(",", ":")))
    print(nom, len(lignes), "images")


if len(sys.argv) < 2 or sys.argv[1] == "chambre":
    from scenes import Tournage  # noqa: E402
    T = Tournage()
    reglages_rendu()
    for p in SCENARIO["plans"]:
        if p["cadre"] != "motion":
            ecrit(p["id"], [T.regle(p["id"], p["de"] + i / FPS) for i in range(round((p["a"] - p["de"]) * FPS))])
if len(sys.argv) < 2 or sys.argv[1] == "lettres":
    from cinematique import Studio  # noqa: E402
    S = Studio()
    reglages_rendu()
    ecrit("5-lettres", [S.regle("5-lettres", 16.0 + i / FPS) for i in range(round(6.5 * FPS))])
