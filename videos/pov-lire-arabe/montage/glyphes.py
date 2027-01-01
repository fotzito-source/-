#!/usr/bin/env python3
"""Trace les mots arabes utilisés dans le montage (mise en forme HarfBuzz, police Amiri Bold) → glyphes.js.

Chaque lettre et chaque signe garde son propre tracé : le montage peut donc les allumer un par un,
sans jamais casser les liaisons. À relancer seulement si un mot change.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "blender"))
from commun import SCENARIO, boite_contours, formes_arabes  # noqa: E402

SIGNES = {"uni064E": "fatha", "uni0650": "kasra"}
mots = {"mot": SCENARIO["mot"]["arabe"], "mot_nu": SCENARIO["mot"]["sans_signes"], "ba_fatha": "بَ", "bi_kasra": "بِ"}
res = {}
for cle, texte in mots.items():
    g, larg = formes_arabes(texte)
    tous = [[(x + q["x"], -(y + q["y"])) for x, y in c] for q in g for c in q["contours"]]
    x0, y0, x1, y1 = boite_contours(tous)
    m = 0.03
    K = 1000
    parts = []
    for q in g:
        d = "".join("M" + "L".join(f"{(x + q['x']) * K:.1f} {-(y + q['y']) * K:.1f}" for x, y in c) + "Z" for c in q["contours"])
        parts.append({"lettre": texte[q["cluster"]], "rang": q["cluster"], "signe": SIGNES.get(q["nom"]), "d": d})
    parts.sort(key=lambda p: (p["rang"], p["signe"] is not None))
    res[cle] = {"texte": texte, "boite": [round(v * K, 1) for v in (x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m)], "parts": parts}
Path(__file__).with_name("glyphes.js").write_text("/* Produit par glyphes.py (Amiri Bold, licence OFL). */\nwindow.GLYPHES = " + json.dumps(res, ensure_ascii=False) + ";\n", encoding="utf-8")
for k, v in res.items():
    print(k, v["texte"], v["boite"], [(p["lettre"], p["signe"]) for p in v["parts"]])
