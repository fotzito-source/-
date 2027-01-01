"""Outils partagés par les scènes Blender : matières, maillages, lettres arabes, rendu.

Blender est utilisé comme module Python (`pip install bpy==5.3.1`), sans interface.
Toutes les formes sont décrites en Python : aucune ressource 3D externe.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
PROJET = HERE.parent
SCENARIO = json.loads((PROJET / "scenario.json").read_text(encoding="utf-8"))
FPS = SCENARIO["fps"]
POLICES = PROJET / "polices"

# Palette Nuraq (DESIGN.md de l'app) + quelques tons chauds pour la chambre
VIOLET = "#6157F8"
VIOLET_CLAIR = "#8179FB"
LAVANDE = "#BBB7FD"
LILAS = "#DDD9FF"
IVOIRE = "#F7F5FA"
NUIT = "#1D1D1D"


# ------------------------------------------------------------------ petites maths

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, k):
    return a + (b - a) * k


def ramp(t, a, b):
    """0 avant a, 1 après b, linéaire entre les deux."""
    if b <= a:
        return 1.0 if t >= a else 0.0
    return clamp((t - a) / (b - a))


def smooth(x):
    return x * x * (3 - 2 * x)


def ease_out(x, p=3):
    return 1 - (1 - x) ** p


def ease_in(x, p=3):
    return x ** p


def ease_io(x):
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def spring(x, freq=1.9, damp=7.5):
    """Ressort amorti 0 → 1 avec un léger dépassement (x en secondes)."""
    return 0.0 if x <= 0 else 1 - math.exp(-damp * x) * math.cos(2 * math.pi * freq * x)


def keys(t, *pts, ease=smooth):
    """Interpolation entre des clés (temps, valeur) ; les valeurs peuvent être des tuples."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            k = ease(ramp(t, t0, t1))
            if isinstance(v0, (tuple, list)):
                return tuple(lerp(a, b, k) for a, b in zip(v0, v1))
            return lerp(v0, v1, k)
    return pts[-1][1]


# ------------------------------------------------------------------ scène et matières

def srgb(hexa):
    """Couleur #RRGGBB → RVB linéaire (ce qu'attend Blender)."""
    h = hexa.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def scene_vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = FPS
    s.unit_settings.system = "METRIC"
    return s


def collection(nom, parent=None):
    c = bpy.data.collections.new(nom)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


_cache: dict = {}


def mat(nom, couleur, rough=0.5, metal=0.0, emission=None, force=0.0, coat=0.0, bord=None, bord_force=0.55):
    """Matière Principled. `bord` teinte les contours (effet « rim » violet de la mascotte)."""
    if nom in _cache:
        try:
            _cache[nom].name
            return _cache[nom]
        except ReferenceError:
            pass
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    rgb = srgb(couleur)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if emission:
        b.inputs["Emission Color"].default_value = (*srgb(emission), 1)
        b.inputs["Emission Strength"].default_value = force
    if bord:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.35
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        pw = nt.nodes.new("ShaderNodeMath")
        pw.operation = "MULTIPLY"
        pw.inputs[1].default_value = bord_force
        nt.links.new(lw.outputs["Facing"], pw.inputs[0])
        nt.links.new(pw.outputs[0], mx.inputs["Factor"])
        ca = next(i for i in mx.inputs if i.name == "A" and i.type == "RGBA")
        cb = next(i for i in mx.inputs if i.name == "B" and i.type == "RGBA")
        ca.default_value = (*rgb, 1)
        cb.default_value = (*srgb(bord), 1)
        res = next(o for o in mx.outputs if o.type == "RGBA")
        nt.links.new(res, b.inputs["Base Color"])
    m.diffuse_color = (*rgb, 1)
    _cache[nom] = m
    return m


def mat_lumiere(nom, couleur, force):
    """Matière purement émissive."""
    if nom in _cache:
        try:
            _cache[nom].name
            return _cache[nom]
        except ReferenceError:
            pass
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*srgb(couleur), 1)
    e.inputs["Strength"].default_value = force
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    _cache[nom] = m
    return m


def vide(nom, parent=None, loc=(0, 0, 0), col=None):
    o = bpy.data.objects.new(nom, None)
    o.empty_display_size = 0.05
    (col or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def objet(nom, verts, faces, matiere, parent=None, col=None, lisse=True):
    me = bpy.data.meshes.new(nom)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    if lisse:
        me.shade_smooth()
    if matiere:
        me.materials.append(matiere)
    o = bpy.data.objects.new(nom, me)
    (col or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    return o


# ------------------------------------------------------------------ primitives

def ellipsoide(nom, rayons, matiere, parent=None, col=None, seg=48, rings=28, expo=2.0, loc=(0, 0, 0)):
    """Ellipsoïde ; expo > 2 donne une forme plus carrée (super-ellipsoïde)."""
    V, F = [], []
    q = 2 / expo

    def sp(x):
        return math.copysign(abs(x) ** q, x)

    for i in range(rings + 1):
        ph = -math.pi / 2 + math.pi * i / rings
        for j in range(seg):
            th = 2 * math.pi * j / seg
            V.append((rayons[0] * sp(math.cos(ph)) * sp(math.cos(th)),
                      rayons[1] * sp(math.cos(ph)) * sp(math.sin(th)),
                      rayons[2] * sp(math.sin(ph))))
    for i in range(rings):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            F.append((a, b, b + seg, a + seg))
    o = objet(nom, V, F, matiere, parent, col)
    o.location = loc
    return o


def boite(nom, taille, matiere, parent=None, col=None, loc=(0, 0, 0), rot=(0, 0, 0), biseau=0.01, seg=3):
    x, y, z = (s / 2 for s in taille)
    V = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = objet(nom, V, F, matiere, parent, col, lisse=biseau > 0)
    o.location, o.rotation_euler = loc, rot
    if biseau > 0:
        m = o.modifiers.new("biseau", "BEVEL")
        m.width, m.segments, m.limit_method = min(biseau, min(taille) * 0.49), seg, "NONE"
        m.harden_normals = False
    return o


def revolution(nom, profil, matiere, parent=None, col=None, seg=48, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Solide de révolution autour de Z ; profil = [(rayon, z), …] du bas vers le haut."""
    V, F = [], []
    for r, z in profil:
        for j in range(seg):
            a = 2 * math.pi * j / seg
            V.append((max(r, 1e-5) * math.cos(a), max(r, 1e-5) * math.sin(a), z))
    for i in range(len(profil) - 1):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            F.append((a, b, b + seg, a + seg))
    F.append(tuple(reversed(range(seg))))
    n = (len(profil) - 1) * seg
    F.append(tuple(range(n, n + seg)))
    o = objet(nom, V, F, matiere, parent, col)
    o.location, o.rotation_euler = loc, rot
    return o


def cylindre(nom, r, h, matiere, parent=None, col=None, loc=(0, 0, 0), rot=(0, 0, 0), biseau=0.0, seg=40):
    b = min(biseau, r * 0.9, h * 0.49)
    if b > 0:
        arc = [(r - b + b * math.sin(k * math.pi / 8), b - b * math.cos(k * math.pi / 8)) for k in range(5)]
        prof = [(rr, -h / 2 + z) for rr, z in arc] + [(rr, h / 2 - z) for rr, z in reversed(arc)]
    else:
        prof = [(r, -h / 2), (r, h / 2)]
    return revolution(nom, prof, matiere, parent, col, seg, loc, rot)


def tore(nom, R, r, matiere, parent=None, col=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=56, sub=14):
    V, F = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(sub):
            b = 2 * math.pi * j / sub
            V.append(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
    for i in range(seg):
        for j in range(sub):
            p, q = i * sub, ((i + 1) % seg) * sub
            k = (j + 1) % sub
            F.append((p + j, q + j, q + k, p + k))
    o = objet(nom, V, F, matiere, parent, col)
    o.location, o.rotation_euler = loc, rot
    return o


def tube(nom, pts, r, matiere, parent=None, col=None, ferme=False, sub=12, rayons=None):
    """Tube le long d'une ligne brisée (repère transporté, donc sans vrille)."""
    P = [Vector(p) for p in pts]
    n = len(P)
    V, F = [], []
    tang = []
    for i in range(n):
        a = P[(i - 1) % n] if (ferme or i > 0) else P[0]
        b = P[(i + 1) % n] if (ferme or i < n - 1) else P[-1]
        tang.append((b - a).normalized())
    up = Vector((0, 0, 1)) if abs(tang[0].z) < 0.9 else Vector((1, 0, 0))
    nor = (up - tang[0] * up.dot(tang[0])).normalized()
    for i in range(n):
        nor = (nor - tang[i] * nor.dot(tang[i])).normalized()
        bi = tang[i].cross(nor)
        ri = rayons[i] if rayons is not None else r
        for j in range(sub):
            a = 2 * math.pi * j / sub
            V.append(P[i] + nor * (ri * math.cos(a)) + bi * (ri * math.sin(a)))
    for i in range(n if ferme else n - 1):
        p, q = i * sub, ((i + 1) % n) * sub
        for j in range(sub):
            k = (j + 1) % sub
            F.append((p + j, p + k, q + k, q + j))
    if not ferme:
        # bouts arrondis
        for bout, sens in ((0, -1), (n - 1, 1)):
            base = bout * sub
            ri = rayons[bout] if rayons is not None else r
            prev = [base + j for j in range(sub)]
            for s in (1, 2, 3):
                ang = s * math.pi / 8
                ring = []
                for j in range(sub):
                    d = Vector(V[base + j]) - P[bout]
                    V.append(P[bout] + d * math.cos(ang) + tang[bout] * (sens * ri * math.sin(ang)))
                    ring.append(len(V) - 1)
                for j in range(sub):
                    k = (j + 1) % sub
                    f = (prev[j], prev[k], ring[k], ring[j])
                    F.append(f if sens > 0 else tuple(reversed(f)))
                prev = ring
            V.append(P[bout] + tang[bout] * (sens * ri))
            c = len(V) - 1
            for j in range(sub):
                k = (j + 1) % sub
                f = (prev[j], prev[k], c)
                F.append(f if sens > 0 else tuple(reversed(f)))
    return objet(nom, V, F, matiere, parent, col)


# ------------------------------------------------------------------ formes par distance (SDF)

def sdf_capsule(P, a, b, ra, rb=None):
    """Capsule (rayon ra en a, rb en b)."""
    rb = ra if rb is None else rb
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    h = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(P - a - h[..., None] * ab, axis=-1) - (ra + (rb - ra) * h)


def sdf_ellipsoide(P, c, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ np.asarray(R, float)  # R : matrice dont les colonnes sont les axes
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def sdf_boite(P, c, demi, arrondi=0.0, R=None):
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ np.asarray(R, float)
    d = np.abs(q) - (np.asarray(demi, float) - arrondi)
    return np.linalg.norm(np.maximum(d, 0), axis=-1) + np.minimum(d.max(axis=-1), 0) - arrondi


def union(a, b, k=0.0):
    """Union lissée (k = largeur du raccord)."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def soustrait(a, b, k=0.0):
    """a moins b, arête adoucie."""
    return -union(-a, b, k)


def maille_sdf(nom, f, bmin, bmax, pas, matiere, parent=None, col=None, lissage=3):
    """Transforme une fonction de distance en maillage lisse (marching cubes, puis lissage léger)."""
    from skimage.measure import marching_cubes

    bmin, bmax = np.asarray(bmin, float), np.asarray(bmax, float)
    n = np.ceil((bmax - bmin) / pas).astype(int) + 1
    ax = [bmin[i] + pas * np.arange(n[i]) for i in range(3)]
    X, Y = np.meshgrid(ax[0], ax[1], indexing="ij")
    vol = np.empty(tuple(n), dtype=np.float32)
    for k, z in enumerate(ax[2]):  # tranche par tranche : peu de mémoire
        vol[:, :, k] = f(np.stack([X, Y, np.full_like(X, z)], axis=-1))
    v, faces, _, _ = marching_cubes(vol, 0.0, spacing=(pas,) * 3)
    v += bmin
    v = _lisse(v, faces, lissage)
    me = bpy.data.meshes.new(nom)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(faces) * 3)
    me.loops.foreach_set("vertex_index", faces[:, ::-1].astype(np.int32).ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 3, 3, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    me.shade_smooth()
    if matiere:
        me.materials.append(matiere)
    o = bpy.data.objects.new(nom, me)
    (col or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    return o


def _lisse(v, faces, n):
    """Lissage de Taubin : efface l'escalier des voxels sans dégonfler la forme."""
    if n <= 0:
        return v
    a = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    nb = np.bincount(a[:, 0], minlength=len(v)).astype(float)
    for i in range(2 * n):
        m = np.stack([np.bincount(a[:, 0], weights=v[a[:, 1], k], minlength=len(v)) for k in range(3)], 1) / np.maximum(nb, 1)[:, None]
        v = v + (0.55 if i % 2 == 0 else -0.57) * (m - v)
    return v


# ------------------------------------------------------------------ lettres arabes (HarfBuzz + contours de la police)

def formes_arabes(texte, police="Amiri-Bold.ttf"):
    """Met en forme un texte arabe (liaisons, signes) et rend une forme par glyphe.

    Chaque élément : nom du glyphe, cluster (indice de la lettre d'origine), x, y, avance et contours
    (listes de points, courbes déjà aplaties), en unités « em » (1.0 = corps de la police).
    """
    import uharfbuzz as hb
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.ttLib import TTFont

    chemin = str(POLICES / police)
    tt = TTFont(chemin)
    gs = tt.getGlyphSet()
    upem = tt["head"].unitsPerEm
    blob = hb.Blob.from_file_path(chemin)
    font = hb.Font(hb.Face(blob))
    buf = hb.Buffer()
    buf.add_str(texte)
    buf.direction, buf.script, buf.language = "rtl", "Arab", "ar"
    hb.shape(font, buf, {})
    out, x = [], 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        nom = tt.getGlyphName(info.codepoint)
        pen = DecomposingRecordingPen(gs)
        gs[nom].draw(pen)
        out.append({"nom": nom, "cluster": info.cluster, "x": (x + pos.x_offset) / upem, "y": pos.y_offset / upem,
                    "avance": pos.x_advance / upem, "contours": _aplatit(pen.value, upem)})
        x += pos.x_advance
    return out, x / upem


def _aplatit(ops, upem, n=10):
    """Courbes quadratiques et cubiques → polylignes."""
    res, cur, p0 = [], [], None
    for op, args in ops:
        if op == "moveTo":
            cur, p0 = [args[0]], args[0]
        elif op == "lineTo":
            cur.append(args[0])
            p0 = args[0]
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:  # contour sans point sur la courbe
                pts = pts[:-1]
                p0 = tuple((a + b) / 2 for a, b in zip(pts[-1], pts[0]))
                cur = [p0]
                pts.append(p0)
            ctrl = pts[:-1]
            for i, c in enumerate(ctrl):
                e = pts[-1] if i == len(ctrl) - 1 else tuple((a + b) / 2 for a, b in zip(c, ctrl[i + 1]))
                for s in range(1, n + 1):
                    u = s / n
                    cur.append(tuple((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * d for a, b, d in zip(p0, c, e)))
                p0 = e
        elif op == "curveTo":
            a, b, d = args
            for s in range(1, n + 1):
                u = s / n
                cur.append(tuple((1 - u) ** 3 * w + 3 * u * (1 - u) ** 2 * p + 3 * u * u * (1 - u) * q + u ** 3 * r
                                 for w, p, q, r in zip(p0, a, b, d)))
            p0 = d
        elif op in ("closePath", "endPath"):
            if len(cur) > 2:
                if math.dist(cur[0], cur[-1]) < 1e-6:
                    cur.pop()
                # retire les doublons, qui cassent le biseau
                net = [cur[0]]
                for p in cur[1:]:
                    if math.dist(p, net[-1]) > 0.5:
                        net.append(p)
                res.append([(px / upem, py / upem) for px, py in net])
            cur = []
    return res


def lettre_3d(nom, contours, matiere, epaisseur=0.09, biseau=0.018, parent=None, col=None, taille=1.0):
    """Contours → texte extrudé et biseauté, debout face à −Y (x à droite, z vers le haut)."""
    cu = bpy.data.curves.new(nom, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = epaisseur * taille / 2
    cu.bevel_depth = biseau * taille
    cu.bevel_resolution = 3
    cu.offset = -biseau * taille * 0.55  # le biseau ne doit pas engraisser la lettre
    for c in contours:
        sp = cu.splines.new("POLY")
        sp.points.add(len(c) - 1)
        for p, (x, y) in zip(sp.points, c):
            p.co = (x * taille, y * taille, 0, 1)
        sp.use_cyclic_u = True
    if matiere:
        cu.materials.append(matiere)
    o = bpy.data.objects.new(nom, cu)
    (col or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    o.rotation_euler = (math.pi / 2, 0, 0)
    return o


# ------------------------------------------------------------------ lumières, caméra, rendu

def lumiere(nom, type_, loc, cible, energie, couleur="#FFFFFF", taille=1.0, parent=None, col=None):
    l = bpy.data.lights.new(nom, type_)
    l.energy = energie
    l.color = srgb(couleur)
    if type_ == "AREA":
        l.size = taille
    elif type_ in ("POINT", "SPOT"):
        l.shadow_soft_size = taille
    o = bpy.data.objects.new(nom, l)
    (col or bpy.context.scene.collection).objects.link(o)
    o.parent = parent
    o.location = loc
    if cible is not None:
        vise(o, cible)
    return o


def vise(o, cible, roulis=0.0):
    """Oriente un objet (caméra, lumière) vers un point."""
    d = Vector(cible) - Vector(o.location)
    q = d.to_track_quat("-Z", "Y")
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q @ Matrix.Rotation(roulis, 4, "Z").to_quaternion() if roulis else q


def camera(nom="Camera", focale=35.0):
    c = bpy.data.cameras.new(nom)
    c.sensor_fit = "VERTICAL"
    c.sensor_height = 36.0
    c.lens = focale
    c.clip_start = 0.01
    o = bpy.data.objects.new(nom, c)
    bpy.context.scene.collection.objects.link(o)
    return o


def reglages_rendu(largeur=720, hauteur=1280, spp=8, alpha=False, debruite=True):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    c.samples = spp
    c.use_adaptive_sampling = False
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 4, 2, 2
    c.transmission_bounces, c.transparent_max_bounces, c.volume_bounces = 0, 8, 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4.0
    c.sample_clamp_direct = 0.0
    c.use_denoising = debruite
    if debruite:
        c.denoiser = "OPENIMAGEDENOISE"
        c.denoising_quality = "FAST"
        c.denoising_prefilter = "FAST"
        c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.use_light_tree = False
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = largeur, hauteur, 100
    s.render.film_transparent = alpha
    s.render.threads_mode = "FIXED"
    s.render.threads = int(os.environ.get("THREADS", os.cpu_count() or 4))
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    im = s.render.image_settings
    if alpha:
        im.file_format, im.color_mode = "PNG", "RGBA"
        im.compression = 15
    else:
        im.file_format, im.color_mode, im.quality = "JPEG", "RGB", 95
    return s


def rend(chemin):
    s = bpy.context.scene
    s.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)


def soude(contours):
    """Réunit des contours qui se chevauchent (lettres liées) en un seul tracé propre."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    u = unary_union([Polygon(c).buffer(0) for c in contours])
    res = []
    for p in (u.geoms if hasattr(u, "geoms") else [u]):
        for anneau in [p.exterior, *p.interiors]:
            res.append([(x, y) for x, y in list(anneau.coords)[:-1]])
    return res


def boite_contours(contours):
    xs = [p[0] for c in contours for p in c]
    ys = [p[1] for c in contours for p in c]
    return min(xs), min(ys), max(xs), max(ys)
