#!/usr/bin/env python3
"""Écrit des fichiers .blend ouvrables dans Blender, avec toute l'animation en images clés.

    python exporte_blend.py            # → blender/fichiers/pov-chambre.blend et pov-lettres.blend

Dans ce projet, l'animation est calculée image par image par du code (scenes.py, cinematique.py). Ici on la fige
en images clés : on peut ouvrir la scène, tourner autour, retoucher, ou accrocher le vrai modèle de la mascotte
aux objets vides « Mascotte.… » (racine, corps, tete, yeux, bras_d, bras_g, coude_d, coude_g, livre), qui portent
tous ses mouvements.
L'image n correspond au temps n / 30 s du montage. Chaque plan est repéré par un marqueur.
"""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import FPS, SCENARIO, reglages_rendu  # noqa: E402

SORTIE = Path(__file__).resolve().parent / "fichiers"


def canaux():
    """Toutes les propriétés que l'animation peut modifier : (bloc de données, chemin, taille)."""
    r = []
    for o in bpy.data.objects:
        rot = {"QUATERNION": ("rotation_quaternion", 4), "AXIS_ANGLE": ("rotation_axis_angle", 4)}.get(o.rotation_mode, ("rotation_euler", 3))
        r += [(o, "location", 3), (o, *rot), (o, "scale", 3), (o, "hide_render", 1), (o, "hide_viewport", 1)]
        r += [(o, f'modifiers["{m.name}"].{p}', 1) for m in o.modifiers if m.type == "MASK" for p in ("show_render", "show_viewport")]
        for b in (o.pose.bones if o.type == "ARMATURE" else ()):
            q = ("rotation_quaternion", 4) if b.rotation_mode == "QUATERNION" else ("rotation_euler", 3)
            r += [(o, f'pose.bones["{b.name}"].{c}', n) for c, n in (("location", 3), q, ("scale", 3))]
    r += [(c, "lens", 1) for c in bpy.data.cameras]
    for l in bpy.data.lights:
        r += [(l, "energy", 1), (l, "color", 3)]
    for k in bpy.data.shape_keys:
        r += [(k, f'key_blocks["{b.name}"].value', 1) for b in k.key_blocks[1:]]
    for m in bpy.data.materials:
        for n in (m.node_tree.nodes if m.node_tree else []):
            for i, e in enumerate(n.inputs):
                if e.type == "VALUE" and not e.is_linked:
                    r.append((m.node_tree, f'nodes["{n.name}"].inputs[{i}].default_value', 1))
    return r


def fige(regle, images, fichier, marques):
    sc = bpy.context.scene
    regle(images[0])
    cs = canaux()
    lis = [c.path_resolve(p, False) if n > 1 else None for c, p, n in cs]
    taille = sum(n for *_, n in cs)
    v = np.empty((len(images), taille), np.float32)
    for k, f in enumerate(images):
        regle(f)
        j = 0
        for (c, p, n), q in zip(cs, lis):
            if n > 1:
                v[k, j:j + n] = q[:]
            else:
                v[k, j] = float(c.path_resolve(p))
            j += n
    x, j, poses = np.array(images, np.float32), 0, 0
    for c, p, n in cs:
        for i in range(n):
            y = v[:, j]
            j += 1
            if np.ptp(y) < 1e-6:
                continue
            if c.animation_data is None:
                c.animation_data_create()
            if c.animation_data.action is None:
                c.animation_data.action = bpy.data.actions.new(f"anim {c.name}")
            fc = c.animation_data.action.fcurve_ensure_for_datablock(c, p, index=i)
            garde = np.ones(len(y), bool)                 # inutile de garder les images où rien ne change
            garde[1:-1] = (np.abs(y[1:-1] - y[:-2]) > 1e-6) | (np.abs(y[1:-1] - y[2:]) > 1e-6)
            fc.keyframe_points.add(int(garde.sum()))
            fc.keyframe_points.foreach_set("co", np.stack([x[garde], y[garde]], 1).ravel())
            oui_non = p.startswith("hide_") or ".show_" in p
            fc.keyframe_points.foreach_set("interpolation", np.full(int(garde.sum()), 0 if oui_non else 1, np.int32))
            fc.update()
            poses += 1
    for nom, f in marques:
        sc.timeline_markers.new(nom, frame=f)
    sc.frame_start, sc.frame_end, sc.render.fps = images[0], images[-1], FPS
    sc.frame_set(images[0])
    SORTIE.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(SORTIE / fichier), compress=True)
    print(f"{fichier} : {poses} courbes, {len(images)} images, {(SORTIE / fichier).stat().st_size / 1e6:.1f} Mo")


quoi = sys.argv[1:] or ["chambre", "lettres"]
if "chambre" in quoi:
    from scenes import Tournage  # noqa: E402
    T = Tournage()
    T.p.tel.trou = lambda oui: None                       # l'écran reste noir ; au montage il est remplacé par l'interface
    reglages_rendu(1080, 1920)
    plans = [p for p in SCENARIO["plans"] if p["cadre"] != "motion"]
    a = {f: p["id"] for p in plans for f in range(round(p["de"] * FPS), round(p["a"] * FPS))}
    fige(lambda f: T.regle(a[f], f / FPS), sorted(a), "pov-chambre.blend", [(p["id"], round(p["de"] * FPS)) for p in SCENARIO["plans"]])
if "lettres" in quoi:
    from cinematique import Studio  # noqa: E402
    S = Studio()
    reglages_rendu(1080, 1920, alpha=True)
    fige(lambda f: S.regle("5-lettres", f / FPS), list(range(480, 675)), "pov-lettres.blend", [("5-lettres", 480)])
