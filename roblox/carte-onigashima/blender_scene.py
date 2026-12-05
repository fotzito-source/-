"""Construit la scène Blender à partir de `parts.json`, rend les vues et exporte les fichiers.

S'exécute avec Blender (`blender -b -P blender_scene.py -- …`) ou avec le module Python `bpy`
(`pip install bpy`, Python 3.13 pour bpy 5.2). Le rendu imite l'éclairage « Future » de Roblox :
couleurs saturées, aucun biseau sur les arêtes (les Parts Roblox n'en ont pas).

Ambiances (`setup_ambiance`, réglages dans `AMBIANCES`) :
- « nuit » (par défaut pour cette carte) : ciel indigo-violet étoilé, clair de lune bleu lavande, lumière d'ambiance
  violette (les façades à l'ombre ne sont jamais noires), brume violette de distance plus épaisse au ras du sol,
  Neon très lumineux, halo des Neon (nœud Glare du compositeur, comme le BloomEffect de Roblox) et lumières
  ponctuelles (PointLight Roblox : champ "lumiere" des pièces) ;
- « jour » : plein soleil, ciel bleu ; « crepuscule » : soleil couchant (rendus bonus).

Formes : bloc, coin, cylindre, boule et ellipsoïde (SpecialMesh Sphere côté Roblox : sphère UV lisse étirée aux
dimensions de la pièce, pôles en éventail, segments selon la taille ; jamais de studs dessus).

Repères : Roblox (x, y, z) avec Y en haut → Blender (x, -z, y) avec Z en haut ; 1 stud = 1 unité.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from textures import TEX_DIR, label_image  # noqa: E402

# Roblox → Blender
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)

# Le Neon éclaire-t-il les surfaces voisines ? Non dans Roblox (il brille, avec le flou lumineux du Bloom, mais
# n'émet pas de lumière) : False pour des aperçus fidèles. True pour des rendus plus « ambiance ».
NEON_ECLAIRE = False

MAT_PROPS = {
    # matériau Roblox : (rugosité, métal, émission)
    "SmoothPlastic": (0.45, 0.0, 0.0),
    "Plastic": (0.6, 0.0, 0.0),
    "Wood": (0.75, 0.0, 0.0),
    "WoodPlanks": (0.75, 0.0, 0.0),
    "Slate": (0.85, 0.0, 0.0),
    "Concrete": (0.9, 0.0, 0.0),
    "Brick": (0.9, 0.0, 0.0),
    "Cobblestone": (0.9, 0.0, 0.0),
    "Rock": (0.9, 0.0, 0.0),
    "Sand": (0.95, 0.0, 0.0),
    "Grass": (0.95, 0.0, 0.0),
    "Fabric": (0.95, 0.0, 0.0),
    "Metal": (0.35, 0.7, 0.0),
    "Neon": (0.5, 0.0, 2.2),
    "Glass": (0.08, 0.0, 0.0),
}

# --------------------------------------------------------------------------
# Gabarits de géométrie (repère local de la pièce, cube unité [-0.5, 0.5])
# --------------------------------------------------------------------------

# Bloc : (nom de face Roblox, 4 coins, axes U et V pour les UV en studs)
BOX_FACES = [
    ("Top", [(-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)], (0, 2)),
    ("Bottom", [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)], (0, 2)),
    ("Front", [(-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)], (0, 1)),
    ("Back", [(1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, 1)], (0, 1)),
    ("Left", [(-1, -1, 1), (-1, 1, 1), (-1, 1, -1), (-1, -1, -1)], (2, 1)),
    ("Right", [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)], (2, 1)),
]

# Coin Roblox : arête haute au fond (+Z), pente vers l'avant (-Z)
WEDGE_FACES = [
    ("Bottom", [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)], (0, 2)),
    ("Back", [(1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, 1)], (0, 1)),
    ("Top", [(-1, -1, -1), (-1, 1, 1), (1, 1, 1), (1, -1, -1)], (0, 2)),  # la pente
    ("Left", [(-1, -1, 1), (-1, 1, 1), (-1, -1, -1)], (2, 1)),
    ("Right", [(1, -1, -1), (1, 1, 1), (1, -1, 1)], (2, 1)),
]


class MeshAccum:
    """Accumule les faces d'un objet Blender avec leurs attributs par face."""

    def __init__(self):
        self.verts: list = []
        self.faces: list = []
        self.uvs: list = []  # par coin de face, dans l'ordre des faces
        self.col: list = []
        self.studs: list = []
        self.rough: list = []
        self.metal: list = []
        self.emit: list = []
        self.alpha: list = []
        self.smooth: list = []

    def add_face(self, pts_world, uvs, color, studs, mp, alpha, smooth=False, idx=None):
        if idx is None:
            base = len(self.verts)
            self.verts.extend(pts_world)
            idx = list(range(base, base + len(pts_world)))
        self.faces.append(idx)
        self.uvs.extend(uvs)
        self.col.append(color)
        self.studs.append(studs)
        self.rough.append(mp[0])
        self.metal.append(mp[1])
        self.emit.append(mp[2])
        self.alpha.append(alpha)
        self.smooth.append(smooth)


def _lin(c):
    """sRGB 0-255 → linéaire (attribut couleur Blender)."""
    c = np.asarray(c, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def add_part(acc: MeshAccum, p: dict, stud_scale: float) -> None:
    size = np.asarray(p["size"], float)
    R = np.asarray(p["rot"], float).reshape(3, 3)
    t = np.asarray(p["pos"], float)
    M = C @ R
    tw = C @ t
    col = tuple(_lin(p["color"])) + (1.0,)
    studs = set(p.get("studs") or ())
    # Une pièce à studs est exportée en Plastic (seul matériau où Roblox affiche les studs intégrés) : même rendu ici.
    mp = MAT_PROPS["Plastic"] if studs else MAT_PROPS.get(p["material"], MAT_PROPS["SmoothPlastic"])
    alpha = 1.0 - float(p.get("transparency", 0.0))

    def world(local_unit):
        return (M @ (np.asarray(local_unit, float) * size / 2)) + tw

    shape = p["shape"]
    if shape in ("block", "wedge"):
        faces = BOX_FACES if shape == "block" else WEDGE_FACES
        for name, corners, (ua, va) in faces:
            pts = [world(c) for c in corners]
            loc = [np.asarray(c, float) * size / 2 for c in corners]
            if shape == "wedge" and name == "Top":
                # UV le long de la pente : V = distance réelle sur la pente
                slope = math.hypot(size[1], size[2])
                uvs = [((l[0] + size[0] / 2) / stud_scale, (l[2] + size[2] / 2) / size[2] * slope / stud_scale) for l in loc]
            else:
                uvs = [((l[ua] + size[ua] / 2) / stud_scale, (l[va] + size[va] / 2) / stud_scale) for l in loc]
            acc.add_face(pts, uvs, col, 1.0 if name in studs else 0.0, mp, alpha)
    elif shape == "cyl":
        n = max(12, min(48, int(math.pi * size[1] / 1.2)))
        h, r = size[0] / 2, min(size[1], size[2]) / 2
        ring = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)) for i in range(n)]
        base = len(acc.verts)
        for sx in (-1, 1):
            for cy, cz in ring:
                acc.verts.append((M @ np.array([sx * h, cy * r, cz * r])) + tw)
        circ = 2 * math.pi * r
        side_studs = 0.0  # Roblox : pas de texture stud fiable sur la surface courbe
        for i in range(n):
            j = (i + 1) % n
            idx = [base + i, base + j, base + n + j, base + n + i]
            u0, u1 = circ * i / n / stud_scale, circ * (i + 1) / n / stud_scale
            acc.add_face(None, [(u0, 0), (u1, 0), (u1, 2 * h / stud_scale), (u0, 2 * h / stud_scale)],
                         col, side_studs, mp, alpha, smooth=True, idx=idx)
        for sx, name in ((-1, "Left"), (1, "Right")):
            pts = [(M @ np.array([sx * h, cy * r, cz * r])) + tw for cy, cz in (ring if sx > 0 else ring[::-1])]
            uvs = [((cy + 1) * r / stud_scale, (cz + 1) * r / stud_scale) for cy, cz in (ring if sx > 0 else ring[::-1])]
            acc.add_face(pts, uvs, col, 1.0 if name in studs else 0.0, mp, alpha)
    elif shape == "ball":
        r = min(size) / 2  # Roblox impose un diamètre unique à une Part Ball
        add_sphere(acc, M, tw, (r, r, r), col, mp, alpha)
    elif shape == "ellipsoid":
        add_sphere(acc, M, tw, size / 2, col, mp, alpha)
    else:
        raise ValueError(f"forme inconnue : {shape}")


def add_sphere(acc: MeshAccum, M, tw, semi, col, mp, alpha) -> None:
    """Ellipsoïde de demi-axes `semi` (repère local de la pièce) : sphère UV lisse, un sommet par pôle
    (éventails de triangles : pas de faces dégénérées qui tachent l'ombrage), segments selon la taille."""
    sx, sy, sz = (float(v) for v in semi)
    # nu multiple de 4 et nv pair : il y a des sommets exactement sur l'équateur et aux quatre extrémités (±X, ±Z),
    # donc l'étendue est exactement Size (sans quoi un dôme serait un peu plus étroit que dans Roblox au ras du
    # tambour, là où il se pose).
    nu = int(np.clip(round(2 * math.pi * max(sx, sz) / 0.9), 24, 72))
    nu = 4 * math.ceil(nu / 4)
    nv = int(np.clip(round(math.pi * max(sx, sy, sz) / 0.9), 12, 40))
    nv += nv % 2
    base = len(acc.verts)
    acc.verts.append((M @ np.array([0.0, sy, 0.0])) + tw)          # pôle haut
    for j in range(1, nv):
        th = math.pi * j / nv
        st, ct = math.sin(th), math.cos(th)
        for i in range(nu):
            ph = 2 * math.pi * i / nu
            acc.verts.append((M @ np.array([sx * st * math.cos(ph), sy * ct, sz * st * math.sin(ph)])) + tw)
    acc.verts.append((M @ np.array([0.0, -sy, 0.0])) + tw)         # pôle bas
    top, bot = base, base + 1 + (nv - 1) * nu

    def ring(j, i):  # sommet i de l'anneau j (1 … nv-1)
        return base + 1 + (j - 1) * nu + (i % nu)

    # même sens de parcours que les autres faces (normales vers l'extérieur)
    for i in range(nu):
        acc.add_face(None, [(0, 0)] * 3, col, 0.0, mp, alpha, smooth=True, idx=[top, ring(1, i + 1), ring(1, i)])
    for j in range(1, nv - 1):
        for i in range(nu):
            acc.add_face(None, [(0, 0)] * 4, col, 0.0, mp, alpha, smooth=True,
                         idx=[ring(j, i), ring(j, i + 1), ring(j + 1, i + 1), ring(j + 1, i)])
    for i in range(nu):
        acc.add_face(None, [(0, 0)] * 3, col, 0.0, mp, alpha, smooth=True, idx=[ring(nv - 1, i), ring(nv - 1, i + 1), bot])


def build_object(name: str, acc: MeshAccum, material, collection) -> bpy.types.Object:
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in acc.verts], [], acc.faces)
    me.update()
    nf = len(acc.faces)
    assert len(me.polygons) == nf, (name, len(me.polygons), nf)

    def fattr(attr, kind, values, dom="FACE"):
        a = me.attributes.new(attr, kind, dom)
        flat = np.asarray(values, np.float32).reshape(-1) if kind != "BOOLEAN" else np.asarray(values, bool)
        a.data.foreach_set("color" if kind == "FLOAT_COLOR" else "value", flat)

    fattr("col", "FLOAT_COLOR", acc.col)
    fattr("studs", "FLOAT", acc.studs)
    fattr("rough", "FLOAT", acc.rough)
    fattr("metal", "FLOAT", acc.metal)
    fattr("emit", "FLOAT", acc.emit)
    fattr("alpha", "FLOAT", acc.alpha)
    # Ombrage lisse (cylindres, boules, ellipsoïdes) : from_pydata crée déjà l'attribut « sharp_face » (tout à plat) ;
    # en créer un second ne ferait qu'un « sharp_face.001 » ignoré : on règle donc use_smooth directement.
    me.polygons.foreach_set("use_smooth", np.asarray(acc.smooth, bool))
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.asarray(acc.uvs, np.float32).reshape(-1))
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    collection.objects.link(ob)
    return ob


# --------------------------------------------------------------------------
# Matériau unique : couleur par face + calque stud, comme Part.Color + Texture dans Roblox
# --------------------------------------------------------------------------

def make_material() -> bpy.types.Material:
    m = bpy.data.materials.new("StudPart")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.name = "Sortie"
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.name = "BSDF"
    bsdf.inputs["Specular IOR Level"].default_value = 0.35

    def attr(name, kind="Fac"):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_type = "GEOMETRY"
        a.attribute_name = name
        return a

    col, studs, rough, metal, emit_attr, alpha = (attr(n) for n in ("col", "studs", "rough", "metal", "emit", "alpha"))
    # Force du Neon réglée par l'ambiance (setup_ambiance) : émission = attribut « emit » × NeonForce
    neon_force = nt.nodes.new("ShaderNodeValue")
    neon_force.name = neon_force.label = "NeonForce"
    neon_force.outputs[0].default_value = 1.0
    emit = nt.nodes.new("ShaderNodeMath")
    emit.operation = "MULTIPLY"
    nt.links.new(emit_attr.outputs["Fac"], emit.inputs[0])
    nt.links.new(neon_force.outputs[0], emit.inputs[1])
    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(TEX_DIR / "stud.png"), check_existing=True)
    img.alpha_mode = "STRAIGHT"
    tex.image = img
    tex.interpolation = "Cubic"
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    nt.links.new(uvn.outputs["UV"], tex.inputs["Vector"])

    # facteur = alpha de la texture × drapeau stud de la face
    fac = nt.nodes.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Alpha"], fac.inputs[0])
    nt.links.new(studs.outputs["Fac"], fac.inputs[1])
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    nt.links.new(fac.outputs[0], mixc.inputs["Factor"])
    nt.links.new(col.outputs["Color"], mixc.inputs["A"])
    nt.links.new(tex.outputs["Color"], mixc.inputs["B"])

    nt.links.new(mixc.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(rough.outputs["Fac"], bsdf.inputs["Roughness"])
    nt.links.new(metal.outputs["Fac"], bsdf.inputs["Metallic"])
    nt.links.new(col.outputs["Color"], bsdf.inputs["Emission Color"])
    if NEON_ECLAIRE:
        nt.links.new(emit.outputs[0], bsdf.inputs["Emission Strength"])
    else:
        # Roblox : le Neon brille mais n'éclaire pas ses voisins. Émission visible pour la caméra (y compris à
        # travers le verre) et dans les reflets, pas pour les rebonds diffus.
        lp = nt.nodes.new("ShaderNodeLightPath")
        vis = nt.nodes.new("ShaderNodeMath")
        vis.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Camera Ray"], vis.inputs[0])
        nt.links.new(lp.outputs["Is Glossy Ray"], vis.inputs[1])
        em = nt.nodes.new("ShaderNodeMath")
        em.operation = "MULTIPLY"
        nt.links.new(emit.outputs[0], em.inputs[0])
        nt.links.new(vis.outputs[0], em.inputs[1])
        nt.links.new(em.outputs[0], bsdf.inputs["Emission Strength"])
    nt.links.new(alpha.outputs["Fac"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


def make_label_material(key: str, label: dict, w_px: int, h_px: int) -> bpy.types.Material:
    path = TEX_DIR / "panneaux" / f"{key}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        label_image(label["text"], label.get("color", (30, 20, 20)), label.get("bg"), w_px, h_px,
                    font=label.get("font", "rond"), vertical=label.get("vertical", False)).save(path)
    if f"Panneau_{key}" in bpy.data.materials:
        return bpy.data.materials[f"Panneau_{key}"]
    m = bpy.data.materials.new(f"Panneau_{key}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.6
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(path), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    if label.get("glow"):
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = float(label["glow"])
    return m


def add_label(p: dict, collection, idx: int) -> None:
    """Panneau texte (SurfaceGui côté Roblox) : un plan texturé collé contre la face."""
    lab = p["label"]
    size = np.asarray(p["size"], float)
    R = np.asarray(p["rot"], float).reshape(3, 3)
    t = np.asarray(p["pos"], float)
    face = lab.get("face", "Front")
    name, corners, (ua, va) = next(f for f in BOX_FACES if f[0] == face)
    nrm = {"Top": (0, 1, 0), "Bottom": (0, -1, 0), "Front": (0, 0, -1), "Back": (0, 0, 1), "Left": (-1, 0, 0), "Right": (1, 0, 0)}[face]
    off = np.asarray(nrm, float) * 0.03
    pts = [C @ (R @ (np.asarray(c, float) * size / 2 + off) + t) for c in corners]
    # orientation du texte : coins dans l'ordre bas-gauche, haut-gauche, haut-droite, bas-droite vus de face
    w_st, h_st = size[ua], size[va]
    w_px, h_px = max(32, int(w_st * 48)), max(32, int(h_st * 48))
    sig = json.dumps([lab.get("text"), lab.get("color"), lab.get("bg"), lab.get("font"), lab.get("vertical"), w_px, h_px], ensure_ascii=False)
    key = hashlib.sha1(sig.encode()).hexdigest()[:12]
    mat = make_label_material(key, lab, w_px, h_px)
    me = bpy.data.meshes.new(f"panneau_{key}")
    me.from_pydata([tuple(v) for v in pts], [], [[0, 1, 2, 3]])
    uv = me.uv_layers.new(name="UVMap")
    # Texte lu de face : « droite » du spectateur = haut × normale
    n = np.asarray(nrm, float)
    up = np.array([0, 0, -1.0]) if face in ("Top", "Bottom") else np.array([0, 1.0, 0])
    right = np.cross(up, n)
    uvs = []
    for c in corners:
        c = np.asarray(c, float)
        uvs += [(c @ right + 1) / 2, (c @ up + 1) / 2]
    uv.data.foreach_set("uv", uvs)
    me.materials.append(mat)
    ob = bpy.data.objects.new(f"panneau_{key}", me)
    collection.objects.link(ob)


# --------------------------------------------------------------------------
# Scène
# --------------------------------------------------------------------------

def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


SANS_OMBRE = "#sans_ombre"


META: dict = {}          # meta du dernier parts.json construit (ex. "lune_ciel": false = la carte a sa propre lune)


def build(parts_path: Path, stud_scale: float = 1.0, split_depth: int = 2) -> dict:
    data = json.loads(Path(parts_path).read_text(encoding="utf-8"))
    parts = data["parts"]
    META.clear()
    META.update(data.get("meta") or {})
    mat = make_material()
    root = bpy.data.collections.new((data.get("meta") or {}).get("nom") or "Carte")
    bpy.context.scene.collection.children.link(root)
    accs: dict[str, MeshAccum] = {}
    cols: dict[str, bpy.types.Collection] = {}
    labels = []
    # lumières ponctuelles (PointLight) : aussi celles des pièces invisibles (une lumière portée par un support
    # invisible éclaire quand même dans Roblox)
    n_lum = add_lumieres([p for p in parts if p.get("lumiere")], root)
    for p in parts:
        if float(p.get("transparency", 0)) >= 0.99:
            continue  # repères invisibles (Spawn…) et collisions invisibles : rien à rendre
        g = p["group"] or "Divers"
        key = "/".join(g.split("/")[:split_depth])
        if not p.get("shadow", True) or (p.get("lumiere") or {}).get("ombres"):
            # pièces sans ombre (Roblox CastShadow = false) : objet à part, sans ombre ; une pièce qui porte une
            # lumière à ombres n'arrête pas sa propre lumière (sinon la lampe, placée en son centre, resterait
            # enfermée : dans Roblox, mettre CastShadow = false à cette pièce)
            key += SANS_OMBRE
        accs.setdefault(key, MeshAccum())
        add_part(accs[key], p, stud_scale)
        if p.get("label"):
            labels.append(p)
    tris = {}
    for key, acc in accs.items():
        top = key.split("/")[0]
        if top not in cols:
            cols[top] = bpy.data.collections.new(top)
            root.children.link(cols[top])
        ob = build_object(key.replace("/", "_"), acc, mat, cols[top])
        if key.endswith(SANS_OMBRE):
            ob.visible_shadow = False
        tris[key] = sum(len(f) - 2 for f in acc.faces)
    lab_col = bpy.data.collections.new("Panneaux")
    root.children.link(lab_col)
    for i, p in enumerate(labels):
        add_label(p, lab_col, i)
    return {"objects": len(accs), "parts": len(parts), "labels": len(labels), "lumieres": n_lum,
            "tris": sum(tris.values()), "tris_by_object": tris}


# --------------------------------------------------------------------------
# Lumières ponctuelles (PointLight Roblox : champ "lumiere" d'une pièce)
# --------------------------------------------------------------------------

# Correspondance Roblox → Blender. Éclairement d'une surface tournée vers la lampe, à la distance d (studs) :
#     E(d) = K × Brightness × fenêtre(d / Range) × s / (s + d²),   s = (ADOUCI × Range)²,
#     fenêtre(x) = max(0, 1 − x⁴)²   (nulle au-delà de Range, comme dans Roblox)
# E est en W/m², l'unité de la force du soleil Blender (la lune de nuit : LUNE["energie"] = 1). Avec ADOUCI = 0,7 la
# courbe suit (1 − (d/Range)²)², une lueur qui s'éteint en douceur à Range : 1 au pied de la lampe, 0,88 à un quart
# de la portée, 0,58 à mi-portée, 0,22 aux trois quarts, 0 à Range. Exemple : Brightness 2, Range 20, lanterne à
# 9 studs du sol : 1,2 W/m² sous la lanterne, 0,35 à 10 studs de son pied (plus que la lumière d'ambiance), rien
# au-delà de 15 ; sur un mur à 5 studs, 1,8 W/m². Étalonnage mesuré (sol blanc, lampe à 1 stud) : écart ≤ 20 %.
# Puissance Blender (W, sphère normalisée) : P = 4π × s × K × Brightness ; fenêtre et adoucissement sont calculés
# par les nœuds de la lampe (Light Falloff) ; Cycles échantillonne la loi physique en 1/d², qui majore toujours
# l'éclairement réel : aucune lampe sous-échantillonnée, pas de « lucioles ». 160 lampes : rendu + 5 à 10 %.
LUMIERE = {
    "k": 1.0,           # éclairement au pied de la lampe par unité de Brightness (W/m²) ; Brightness 2 → 2
    "adouci": 0.7,      # rayon d'adoucissement, en fraction de Range
    "rayon": 0.3,       # rayon de la sphère lumineuse (studs) : ombres douces quand Shadows = true
}


def _couleur_lumiere(c) -> tuple:
    """Couleur d'une lumière : "#RRGGBB", (r, g, b) ou [r, g, b] 0-255 (Color3 Roblox) → RVB linéaire Blender."""
    if isinstance(c, str):
        h = c.lstrip("#")
        c = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(float(v) for v in _lin(c))


def _donnees_lumiere(couleur, portee: float, luminosite: float, ombres: bool) -> bpy.types.Light:
    """Lampe Blender d'une PointLight (partagée par toutes les lumières identiques)."""
    portee = float(np.clip(portee, 0.5, 60.0))           # Roblox : Range ≤ 60
    luminosite = max(0.0, float(luminosite))
    s = (LUMIERE["adouci"] * portee) ** 2
    nom = f"Lumiere_{'%02x%02x%02x' % tuple(int(round(v)) for v in couleur)}_{portee:g}_{luminosite:g}{'_ombres' if ombres else ''}"
    if nom in bpy.data.lights:
        return bpy.data.lights[nom]
    ld = bpy.data.lights.new(nom, "POINT")
    ld.color = _couleur_lumiere(couleur)
    ld.energy = 4 * math.pi * s * LUMIERE["k"] * luminosite
    ld.shadow_soft_size = LUMIERE["rayon"]
    ld.use_shadow = bool(ombres)                           # Roblox : Shadows (false par défaut) ; sans ombres, la
    ld.use_nodes = True                                    # lumière traverse les pièces, comme dans Roblox
    nt = ld.node_tree
    em = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeEmission")
    # adoucissement : Quadratic = d² / (s + d²) (la lampe applique ensuite son 1/d²)
    adou = nt.nodes.new("ShaderNodeLightFalloff")
    adou.inputs["Strength"].default_value = 1.0
    adou.inputs["Smooth"].default_value = s
    # fenêtre : x² = (d / Range)² ← Constant = Strength × d² avec Strength = 1 / Range²
    dist = nt.nodes.new("ShaderNodeLightFalloff")
    dist.inputs["Strength"].default_value = 1.0 / portee ** 2
    dist.inputs["Smooth"].default_value = 0.0
    x4 = nt.nodes.new("ShaderNodeMath")
    x4.operation = "POWER"
    x4.inputs[1].default_value = 2.0
    un_moins = nt.nodes.new("ShaderNodeMath")
    un_moins.operation = "SUBTRACT"
    un_moins.use_clamp = True
    un_moins.inputs[0].default_value = 1.0
    fen = nt.nodes.new("ShaderNodeMath")
    fen.operation = "POWER"
    fen.inputs[1].default_value = 2.0
    force = nt.nodes.new("ShaderNodeMath")
    force.operation = "MULTIPLY"
    L = nt.links
    L.new(dist.outputs["Constant"], x4.inputs[0])
    L.new(x4.outputs[0], un_moins.inputs[1])
    L.new(un_moins.outputs[0], fen.inputs[0])
    L.new(adou.outputs["Quadratic"], force.inputs[0])
    L.new(fen.outputs[0], force.inputs[1])
    L.new(force.outputs[0], em.inputs["Strength"])
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    return ld


def add_lumieres(parts: list, root) -> int:
    """Une lampe ponctuelle au centre de chaque pièce qui porte "lumiere" : {"couleur": [r, g, b] 0-255,
    "portee": Range (studs), "luminosite": Brightness, "ombres": Shadows}. Renvoie le nombre de lampes."""
    if not parts:
        return 0
    col = bpy.data.collections.new("Lumieres")
    root.children.link(col)
    for i, p in enumerate(parts):
        lu = p["lumiere"]
        c = lu.get("couleur", (255, 255, 255))
        ld = _donnees_lumiere(c if not isinstance(c, str) else tuple(int(c.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)),
                              float(lu.get("portee", 8.0)), float(lu.get("luminosite", 1.0)), bool(lu.get("ombres", False)))
        ob = bpy.data.objects.new(f"Lumiere_{i:04d}", ld)
        ob.location = tuple(C @ np.asarray(p["pos"], float))
        ob.visible_camera = False      # la lanterne visible, c'est la pièce (souvent du Neon), pas la sphère
        col.objects.link(ob)
    return len(parts)


# --------------------------------------------------------------------------
# Ambiances : ciel, soleil ou lune, brume, halo des pièces lumineuses
# --------------------------------------------------------------------------

# Plein soleil tropical : horizon clair presque blanc, ciel cyan, zénith bleu franc (couleurs linéaires)
CIEL_JOUR = ((0.78, 0.90, 1.00), (0.42, 0.72, 1.00), (0.10, 0.38, 0.92))
# Coucher de soleil tropical (rendus bonus) : horizon orangé, ciel rose, zénith bleu soir
CIEL_CREPUSCULE = ((0.95, 0.55, 0.32), (0.55, 0.36, 0.55), (0.06, 0.10, 0.30))

# ---- Nuit (ambiance par défaut de la carte : plan.AMBIANCE) ; couleurs linéaires, énergies en W/m² ----
# Ciel vu par la caméra : (hauteur, couleur) du bas vers le haut, hauteur = sinus de l'élévation (0 horizon,
# 1 zénith). Horizon mauve (la teinte de la brume : le lointain s'y fond), bas du ciel violet, indigo, zénith
# presque noir.
CIEL_NUIT = (
    (0.00, (0.100, 0.055, 0.250)),
    (0.10, (0.055, 0.032, 0.170)),
    (0.30, (0.018, 0.013, 0.085)),
    (0.75, (0.005, 0.004, 0.026)),
)
CIEL_NUIT_FORCE = 1.0
# Étoiles (caméra seulement, elles n'éclairent rien) : densite = cellules par radian, taille = rayon d'une étoile
# (fraction de cellule), proportion = part des cellules qui ont une étoile, eclat = luminance de la plus vive,
# fondu = (début, fin) de leur apparition au-dessus de l'horizon (sinus de l'élévation)
ETOILES_NUIT = {"densite": 70.0, "taille": 0.16, "proportion": 0.05, "eclat": 1.6, "fondu": (0.03, 0.30)}
# Lune : lampe « soleil » bleu lavande, basse, au nord-nord-ouest : là où la place de démo Roblox la met
# (roblox_export.luau : ClockTime 21,5, GeographicLatitude -36,5 → lune au nord, 25-30° au-dessus de l'horizon,
# du côté où regarde le joueur à l'apparition, derrière l'île volante). Contre-jour pour les vues qui regardent le
# nord : liseré froid sur les toits, l'île en silhouette, ombres longues vers le sud ; les façades vues restent
# lisibles grâce à AMBIANT_NUIT et aux lanternes. elevation et azimut en degrés (azimut 0 = nord, 90 = est) ;
# energie en W/m² (le soleil du jour : 4,4) ; angle = diamètre apparent de la source (°, flou des ombres) ;
# disque = diamètre du disque dessiné dans le ciel (°, = Sky.MoonAngularSize de la place de démo ; 0 : pas de
# disque ; jamais dessiné si la carte construit sa propre lune : meta "lune_ciel": false) ; eclat = luminance du
# disque (au-dessus du seuil de GLOW : il rayonne) ; teinte = sa couleur
LUNE = {"elevation": 28.0, "azimut": 350.0, "couleur": (0.62, 0.68, 1.0), "energie": 1.0, "angle": 1.5,
        "disque": 18.0, "eclat": 1.3, "teinte": (0.86, 0.88, 1.0)}
# Lumière d'ambiance (ce que le ciel donne aux faces à l'ombre, comme Lighting.OutdoorAmbient) : violette, plus
# claire venant du haut ; force = multiplicateur des deux couleurs : les façades en contre-jour (lune au nord)
# restent lisibles, jamais noires (0,24 : plus sombre et inquiétant ; 0,32 : plus lisible, retenu pour que le sol
# et les façades se lisent au pied du joueur)
AMBIANT_NUIT = {"haut": (0.26, 0.20, 0.62), "bas": (0.10, 0.07, 0.22), "force": 0.32}
# Brume violette de distance : brouillard exponentiel en hauteur, épais au ras du sol et presque nul vers 300 studs
# (l'île volante reste nette), calculé dans le matériau pour chaque rayon caméra (aucun liseré autour des
# silhouettes, pas de brume sur le ciel). distance = studs au ras du sol pour une épaisseur optique de 1 ;
# hauteur = épaisseur de la couche (studs) ; debut = studs sans brume devant la caméra ; maximum = plafond de la
# part de brume ; couleur linéaire (proche de l'horizon de CIEL_NUIT)
BRUME_NUIT = {"couleur": (0.085, 0.048, 0.200), "distance": 850.0, "hauteur": 70.0, "debut": 40.0, "maximum": 0.60}
# Neon de nuit : émission × NEON_NUIT (2,2 de jour, donc 3,3) : lanternes et yeux du crâne très lumineux, sans
# virer au blanc (voir COMPRESSION_NUIT)
NEON_NUIT = 1.5
# Halo des pièces lumineuses (nœud Glare du compositeur, l'équivalent du BloomEffect de Roblox). type : « Bloom »
# ou « Fog Glow » ; seuil = luminance linéaire à partir de laquelle un pixel rayonne (au-dessus des façades les
# plus claires, sous le Neon) ; douceur = transition autour du seuil ; force = intensité ; taille = étendue du halo
# (fraction de l'image) ; qualite : « Low », « Medium », « High »
GLOW = {"type": "Bloom", "seuil": 0.9, "douceur": 0.3, "force": 1.0, "taille": 0.35, "qualite": "Medium",
        "saturation": 1.0}
# Rendu des couleurs de la nuit : transformée, look et exposition (en diaphragmes)
VUE_NUIT = {"view": "Standard", "look": "None", "exposure": 0.0}
# Compression des hautes lumières qui garde la teinte (partie « hautes lumières » du tone mapping Khronos PBR
# Neutral, sans son pied qui assombrirait la nuit) : au-delà de `debut`, la composante la plus forte est ramenée
# sous 1 et la couleur blanchit un peu (`desaturation`). Sans elle, la transformée Standard écrête chaque
# composante : une lanterne orange vire au jaune, un Neon violet au rose. None : écrêtage simple.
COMPRESSION_NUIT = {"debut": 0.76, "desaturation": 0.12}


def reglages_ambiance(nom: str) -> dict:
    """Réglages d'une ambiance (lus au moment de l'appel : changer une constante avant setup_ambiance suffit).
    « monde » → setup_world ; « brume » → brume de distance du compositeur (début relatif au rayon de la scène) ;
    « brume_hauteur » → brume_materiau ; « glow » → halo ; « neon » → force du Neon."""
    if nom == "jour":
        # plein soleil tropical (le jeu de jour)
        return {"monde": {},
                "brume": {"debut_rayon": 1.1, "debut_min": 150.0, "profondeur": 1400.0, "maximum": 0.30,
                          "couleur": CIEL_JOUR[0]}}
    if nom == "crepuscule":
        # soleil bas à l'ouest (azimut 250), ciel orangé et rose : silhouettes, Neon qui ressortent
        return {"monde": {"sun_elev": 10, "sun_azim": 250, "exposure": 0.0, "ciel": CIEL_CREPUSCULE,
                          "soleil": (1.0, 0.62, 0.38), "soleil_energie": 3.6, "ciel_force": 1.4},
                "brume": {"debut_rayon": 0.6, "debut_min": 80.0, "profondeur": 1000.0, "maximum": 0.35,
                          "couleur": (0.78, 0.50, 0.42)}}
    if nom == "nuit":
        return {"monde": {"sun_elev": LUNE["elevation"], "sun_azim": LUNE["azimut"], "soleil": LUNE["couleur"],
                          "soleil_energie": LUNE["energie"], "soleil_angle": LUNE["angle"], "ciel": CIEL_NUIT,
                          "ciel_force": CIEL_NUIT_FORCE, "ambiant": AMBIANT_NUIT, "etoiles": ETOILES_NUIT,
                          "lune": LUNE if LUNE.get("disque") and META.get("lune_ciel", True) is not False else None,
                          **VUE_NUIT},
                "brume_hauteur": BRUME_NUIT, "glow": GLOW, "compression": COMPRESSION_NUIT, "neon": NEON_NUIT}
    raise ValueError(f"ambiance inconnue : {nom!r} (jour, crepuscule, nuit)")


AMBIANCES = ("jour", "crepuscule", "nuit")


def setup_ambiance(nom: str = "jour", rayon: float | None = None, brume: bool = True) -> dict:
    """Ciel, soleil ou lune, brume, halo et force du Neon de l'ambiance `nom` (« jour », « crepuscule », « nuit »).
    `rayon` (demi-diagonale de la scène, rendu.py) : la brume du jour et du crépuscule commence au-delà ; sans
    `rayon` (aperçus d'assets) elle est omise. `brume=False` : aucune brume (ni de distance, ni de hauteur)."""
    r = reglages_ambiance(nom)
    setup_world(**r["monde"])
    regler_neon(r.get("neon", 1.0))
    brume_materiau(r.get("brume_hauteur") if brume else None)
    bc = None
    if brume and rayon is not None and r.get("brume"):
        b = dict(r["brume"])
        bc = {"debut": max(b.pop("debut_min"), rayon * b.pop("debut_rayon")), **b}
    setup_compositeur(brume=bc, glow=r.get("glow"), compression=r.get("compression"))
    return r


def regler_neon(force: float = 1.0) -> None:
    """Multiplie l'émission du Neon (2,2 de base) dans le matériau des pièces."""
    m = bpy.data.materials.get("StudPart")
    if m is not None and "NeonForce" in m.node_tree.nodes:
        m.node_tree.nodes["NeonForce"].outputs[0].default_value = float(force)


def setup_world(sun_elev: float = 56, sun_azim: float = 215, strength: float = 1.0, view: str = "Standard", look: str = "None",
                exposure: float = -0.3, ciel=CIEL_JOUR, soleil=(1.0, 0.96, 0.88), soleil_energie: float = 4.4,
                ciel_force: float = 0.9, ambiance_neutre: float = 0.45, soleil_angle: float = 1.2,
                ambiant: dict | None = None, etoiles: dict | None = None, lune: dict | None = None) -> None:
    """Soleil (ou lune) + ciel en dégradé. Plein soleil tropical par défaut (soleil haut, à gauche derrière une caméra
    qui regarde vers -Z).
    - `ciel` : trois couleurs (horizon, ciel, zénith, aux hauteurs 0 ; 0,12 ; 0,55) ou liste de (hauteur, couleur),
      hauteur = sinus de l'élévation ;
    - `ambiant` : None → la lumière que le ciel donne aux faces à l'ombre est le dégradé en partie désaturé
      (`ambiance_neutre` : 0 = ombres franchement bleues, ≈ 0,45 = proche d'OutdoorAmbient) ; ou {"haut", "bas",
      "force"} : lumière d'ambiance propre, du bas (sous l'horizon) vers le haut (zénith), indépendante du ciel vu ;
    - `etoiles` : None ou réglages d'ETOILES_NUIT (vues par la caméra seulement) ;
    - `lune` : None ou réglages de LUNE : disque dessiné dans le ciel, dans la direction de la lumière."""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("Ciel")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    L = nt.links
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # Ciel « Roblox » : dégradé selon la hauteur de la direction, pas de sol sombre sous l'horizon
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "EASE"
    arrets = list(zip((0.0, 0.12, 0.55), ciel)) if len(ciel) == 3 and len(ciel[0]) == 3 else list(ciel)
    arrets.sort(key=lambda a: a[0])
    cr.elements[0].position, cr.elements[0].color = arrets[0][0], (*arrets[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = arrets[-1][0], (*arrets[-1][1], 1)
    for pos, coul in arrets[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*coul, 1)
    L.new(sep.outputs["Z"], ramp.inputs["Fac"])

    def echelle(sock, f):
        """couleur × f (nœud vectoriel)"""
        n = nt.nodes.new("ShaderNodeVectorMath")
        n.operation = "SCALE"
        L.new(sock, n.inputs[0])
        n.inputs["Scale"].default_value = f
        return n.outputs["Vector"]

    # ciel vu par la caméra (+ étoiles)
    vu = ramp.outputs["Color"]
    if etoiles:
        vu = _etoiles(nt, tc, sep, vu, **etoiles)
    vu = echelle(vu, ciel_force)
    if lune:
        vu = _disque_lune(nt, tc, vu, sun_elev, sun_azim, lune["disque"], lune.get("eclat", 1.3),
                          lune.get("teinte", (0.86, 0.88, 1.0)))
    # lumière du ciel sur la scène
    if ambiant:
        hauteur = nt.nodes.new("ShaderNodeMapRange")
        hauteur.inputs["From Min"].default_value = -0.3
        hauteur.inputs["From Max"].default_value = 0.7
        L.new(sep.outputs["Z"], hauteur.inputs["Value"])
        amb = nt.nodes.new("ShaderNodeMix")
        amb.data_type = "RGBA"
        amb.inputs["A"].default_value = (*ambiant["bas"], 1)
        amb.inputs["B"].default_value = (*ambiant["haut"], 1)
        L.new(hauteur.outputs["Result"], amb.inputs["Factor"])
        eclaire = echelle(amb.outputs["Result"], ambiant["force"])
    else:
        # même dégradé, en partie désaturé
        gris = nt.nodes.new("ShaderNodeRGBToBW")
        L.new(ramp.outputs["Color"], gris.inputs["Color"])
        mixg = nt.nodes.new("ShaderNodeMix")
        mixg.data_type = "RGBA"
        mixg.inputs["Factor"].default_value = ambiance_neutre
        L.new(ramp.outputs["Color"], mixg.inputs["A"])
        L.new(gris.outputs["Val"], mixg.inputs["B"])
        eclaire = echelle(mixg.outputs["Result"], ciel_force)
    # deux fonds mêlés par un Mix Shader selon « rayon caméra » : Cycles saute la branche de poids nul (les étoiles ne
    # sont calculées que pour la caméra, pas pour chaque rayon d'éclairage qui part vers le ciel)
    lp = nt.nodes.new("ShaderNodeLightPath")
    bg_vu = nt.nodes.new("ShaderNodeBackground")
    L.new(eclaire, bg.inputs["Color"])
    L.new(vu, bg_vu.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    bg_vu.inputs["Strength"].default_value = strength
    choix = nt.nodes.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], choix.inputs["Fac"])
    L.new(bg.outputs["Background"], choix.inputs[1])
    L.new(bg_vu.outputs["Background"], choix.inputs[2])
    L.new(choix.outputs["Shader"], out.inputs["Surface"])

    for ob in [o for o in sc.collection.objects if o.type == "LIGHT" and o.data.type == "SUN"]:
        bpy.data.objects.remove(ob, do_unlink=True)          # un seul soleil (setup_world rappelé)
    sun_data = bpy.data.lights.new("Soleil", "SUN")
    sun_data.energy = soleil_energie * strength
    sun_data.angle = math.radians(soleil_angle)
    sun_data.color = soleil
    sun = bpy.data.objects.new("Soleil", sun_data)
    sc.collection.objects.link(sun)
    # direction : élévation / azimut (azimut mesuré depuis +Y Blender = nord Roblox, sens horaire vu du dessus)
    d = np.array(_direction(sun_elev, sun_azim))                     # vers le soleil
    sun.rotation_mode = "QUATERNION"
    from mathutils import Vector
    sun.rotation_quaternion = Vector(tuple(-d)).to_track_quat("-Z", "Y")

    sc.view_settings.view_transform = view
    try:
        sc.view_settings.look = look
    except TypeError:
        pass
    sc.view_settings.exposure = exposure


def _etoiles(nt, tc, sep, ciel_sock, densite=140.0, taille=0.1, proportion=0.035, eclat=0.9, fondu=(0.03, 0.3),
             teinte=(0.85, 0.88, 1.0)):
    """Ajoute au ciel vu des étoiles fixes (Voronoi sur la direction) : une cellule sur 1/proportion a une étoile,
    d'éclat varié, qui s'efface vers l'horizon."""
    L = nt.links
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.voronoi_dimensions = "3D"
    vor.feature = "F1"
    vor.inputs["Scale"].default_value = densite
    L.new(tc.outputs["Generated"], vor.inputs["Vector"])
    coeur = nt.nodes.new("ShaderNodeMapRange")
    coeur.interpolation_type = "SMOOTHSTEP"
    coeur.inputs["From Min"].default_value = 0.0
    coeur.inputs["From Max"].default_value = taille
    coeur.inputs["To Min"].default_value = 1.0
    coeur.inputs["To Max"].default_value = 0.0
    L.new(vor.outputs["Distance"], coeur.inputs["Value"])
    hasard = nt.nodes.new("ShaderNodeSeparateColor")
    L.new(vor.outputs["Color"], hasard.inputs["Color"])
    garde = nt.nodes.new("ShaderNodeMath")
    garde.operation = "LESS_THAN"
    garde.inputs[1].default_value = proportion
    L.new(hasard.outputs["Red"], garde.inputs[0])
    vif = nt.nodes.new("ShaderNodeMapRange")          # éclat : 25 % à 100 % de `eclat`, surtout des étoiles pâles
    vif.inputs["To Min"].default_value = 0.25 * eclat
    vif.inputs["To Max"].default_value = eclat
    car = nt.nodes.new("ShaderNodeMath")
    car.operation = "POWER"
    car.inputs[1].default_value = 3.0
    L.new(hasard.outputs["Green"], car.inputs[0])
    L.new(car.outputs[0], vif.inputs["Value"])
    haut = nt.nodes.new("ShaderNodeMapRange")
    haut.inputs["From Min"].default_value = fondu[0]
    haut.inputs["From Max"].default_value = fondu[1]
    L.new(sep.outputs["Z"], haut.inputs["Value"])
    v = coeur.outputs["Result"]
    for autre in (garde.outputs[0], vif.outputs["Result"], haut.outputs["Result"]):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        L.new(v, m.inputs[0])
        L.new(autre, m.inputs[1])
        v = m.outputs[0]
    ajout = nt.nodes.new("ShaderNodeMix")
    ajout.data_type = "RGBA"
    ajout.blend_type = "ADD"
    ajout.clamp_result = False
    L.new(v, ajout.inputs["Factor"])
    L.new(ciel_sock, ajout.inputs["A"])
    ajout.inputs["B"].default_value = (*teinte, 1)
    return ajout.outputs["Result"]


def _direction(elev: float, azim: float) -> tuple:
    """Direction (Blender) d'un astre : élévation et azimut en degrés (0 = nord Roblox = +Y Blender, 90 = est)."""
    el, az = math.radians(elev), math.radians(azim)
    return (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))


def _disque_lune(nt, tc, ciel_sock, elev, azim, diametre, eclat, teinte):
    """Disque de la lune (rayons caméra) : bord adouci, centre un peu plus clair, quelques mers plus sombres."""
    L = nt.links
    r = math.radians(diametre / 2)
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(tc.outputs["Generated"], dot.inputs[0])
    dot.inputs[1].default_value = _direction(elev, azim)
    bord = nt.nodes.new("ShaderNodeMapRange")              # 0 hors du disque → 1 dedans (bord de ~0,3°)
    bord.interpolation_type = "SMOOTHSTEP"
    bord.inputs["From Min"].default_value = math.cos(r + math.radians(0.15))
    bord.inputs["From Max"].default_value = math.cos(r - math.radians(0.15))
    L.new(dot.outputs["Value"], bord.inputs["Value"])
    centre = nt.nodes.new("ShaderNodeMapRange")            # assombrissement du limbe : 0,8 au bord → 1 au centre
    centre.inputs["From Min"].default_value = math.cos(r)
    centre.inputs["From Max"].default_value = 1.0
    centre.inputs["To Min"].default_value = 0.8
    L.new(dot.outputs["Value"], centre.inputs["Value"])
    mers = nt.nodes.new("ShaderNodeTexNoise")              # taches grises (mers lunaires)
    mers.inputs["Scale"].default_value = 3.0 / max(r, 1e-3)
    mers.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Generated"], mers.inputs["Vector"])
    taches = nt.nodes.new("ShaderNodeMapRange")
    taches.inputs["From Min"].default_value = 0.45
    taches.inputs["From Max"].default_value = 0.65
    taches.inputs["To Min"].default_value = 1.0
    taches.inputs["To Max"].default_value = 0.82
    L.new(mers.outputs["Fac"], taches.inputs["Value"])
    lum = nt.nodes.new("ShaderNodeMath")
    lum.operation = "MULTIPLY"
    L.new(centre.outputs["Result"], lum.inputs[0])
    L.new(taches.outputs["Result"], lum.inputs[1])
    coul = nt.nodes.new("ShaderNodeVectorMath")
    coul.operation = "SCALE"
    coul.inputs[0].default_value = tuple(v * eclat for v in teinte)
    L.new(lum.outputs[0], coul.inputs["Scale"])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(bord.outputs["Result"], mix.inputs["Factor"])
    L.new(ciel_sock, mix.inputs["A"])
    L.new(coul.outputs["Vector"], mix.inputs["B"])
    return mix.outputs["Result"]


def brume_materiau(reglages: dict | None) -> None:
    """Brume de distance calculée dans le matériau des pièces, pour chaque rayon caméra : brouillard exponentiel en
    hauteur (densité 1/distance au sol, divisée par e tous les `hauteur` studs), intégré exactement le long du rayon :
        τ = max(0, d − debut) / distance × (A − B) / x,  A = exp(−h_cam / H), B = exp(−h_pièce / H),
        x = (h_pièce − h_cam) / H  (→ A quand x → 0) ;  part de brume = maximum × (1 − exp(−τ)).
    La couleur tend vers `couleur` ; le ciel n'est pas touché ; les rebonds de lumière non plus. None : retire."""
    m = bpy.data.materials.get("StudPart")
    if m is None:
        return
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.name.startswith("Brume")]:
        nt.nodes.remove(n)
    bsdf, out = nt.nodes["BSDF"], nt.nodes["Sortie"]
    if not reglages:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return
    L = nt.links
    H = float(reglages["hauteur"])
    k = 0

    def nd(kind, **props):
        nonlocal k
        n = nt.nodes.new(kind)
        n.name = f"Brume{k:02d}"
        k += 1
        for a, v in props.items():
            setattr(n, a, v)
        return n

    def op(operation, a, b=None, clamp=False):
        n = nd("ShaderNodeMath", operation=operation, use_clamp=clamp)
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                n.inputs[i].default_value = float(s)
            else:
                L.new(s, n.inputs[i])
        return n.outputs[0]

    geo = nd("ShaderNodeNewGeometry")
    lp = nd("ShaderNodeLightPath")
    pos = nd("ShaderNodeSeparateXYZ")
    vers = nd("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], pos.inputs[0])
    L.new(geo.outputs["Incoming"], vers.inputs[0])
    d = lp.outputs["Ray Length"]
    h_p = pos.outputs["Z"]
    dz = op("MULTIPLY", vers.outputs["Z"], d)                    # h_cam − h_pièce
    h_c = op("ADD", h_p, dz)
    A = op("EXPONENT", op("MULTIPLY", h_c, -1.0 / H))
    B = op("EXPONENT", op("MULTIPLY", h_p, -1.0 / H))
    x = op("MULTIPLY", dz, -1.0 / H)
    petit = op("LESS_THAN", op("ABSOLUTE", x), 1e-3)
    x_sur = op("ADD", x, op("MULTIPLY", petit, 1e-3))             # jamais de division par 0
    r1 = op("DIVIDE", op("SUBTRACT", A, B), x_sur)
    r = op("ADD", r1, op("MULTIPLY", petit, op("SUBTRACT", A, r1)))     # A si x ≈ 0
    d_eff = op("MAXIMUM", op("SUBTRACT", d, float(reglages.get("debut", 0.0))), 0.0)
    tau = op("MULTIPLY", op("MULTIPLY", d_eff, r), 1.0 / float(reglages["distance"]))
    part = op("MULTIPLY", op("SUBTRACT", 1.0, op("EXPONENT", op("MULTIPLY", tau, -1.0))),
              float(reglages.get("maximum", 1.0)), clamp=True)
    em = nd("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*reglages["couleur"], 1)
    em.inputs["Strength"].default_value = 1.0
    mix = nd("ShaderNodeMixShader")
    L.new(part, mix.inputs["Fac"])
    L.new(bsdf.outputs["BSDF"], mix.inputs[1])
    L.new(em.outputs["Emission"], mix.inputs[2])
    # rayons caméra seulement : Cycles saute la branche brumeuse (et ses calculs) pour les rayons d'éclairage
    cam = nd("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], cam.inputs["Fac"])
    L.new(bsdf.outputs["BSDF"], cam.inputs[1])
    L.new(mix.outputs["Shader"], cam.inputs[2])
    L.new(cam.outputs["Shader"], out.inputs["Surface"])


def setup_compositeur(brume: dict | None = None, glow: dict | None = None, compression: dict | None = None) -> None:
    """Compositeur (CPU, pas de GPU dans le conteneur) : brume de distance par la passe « mist » (jour, crépuscule),
    halo des pièces lumineuses (nœud Glare), puis compression des hautes lumières. Rien de tout cela : pas de
    compositeur. (Blender 5 : le compositeur est un groupe de nœuds, scene.compositing_node_group, dont la sortie est
    l'image rendue ; il s'applique aussi aux images écrites par render(write_still=True).)"""
    sc = bpy.context.scene
    sc.render.compositor_device = "CPU"
    sc.view_layers[0].use_pass_mist = bool(brume)
    if not brume and not glow and not compression:
        sc.compositing_node_group = None
        return
    tree = bpy.data.node_groups.new("Compositeur", "CompositorNodeTree")
    sc.compositing_node_group = tree
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = tree.nodes.new("CompositorNodeRLayers")
    img = rl.outputs["Image"]
    if brume:
        img = _brume_compositeur(tree, rl, img, **brume)
    if glow:
        img = _glow(tree, img, **glow)
    if compression:
        img = _compression(tree, img, **compression)
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(img, out.inputs[0])


def setup_brume(debut: float = 120.0, profondeur: float = 1300.0, maximum: float = 0.42, couleur=(0.74, 0.86, 0.98)) -> None:
    """Brume de distance seule (équivalent de Lighting.Atmosphere) : passe « mist » mélangée vers la couleur de
    l'horizon, sauf sur le ciel (voir setup_compositeur)."""
    setup_compositeur(brume={"debut": debut, "profondeur": profondeur, "maximum": maximum, "couleur": couleur})


def _brume_compositeur(tree, rl, img, debut, profondeur, maximum, couleur):
    ms = bpy.context.scene.world.mist_settings
    ms.start, ms.depth, ms.falloff = debut, profondeur, "LINEAR"
    pas_ciel = tree.nodes.new("ShaderNodeMath")
    pas_ciel.operation = "LESS_THAN"
    pas_ciel.inputs[1].default_value = 0.999
    fac = tree.nodes.new("ShaderNodeMath")
    fac.operation = "MULTIPLY"
    fac2 = tree.nodes.new("ShaderNodeMath")
    fac2.operation = "MULTIPLY"
    fac2.inputs[1].default_value = maximum
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (*couleur, 1)
    L = tree.links
    L.new(rl.outputs["Mist"], pas_ciel.inputs[0])
    L.new(rl.outputs["Mist"], fac.inputs[0])
    L.new(pas_ciel.outputs[0], fac.inputs[1])
    L.new(fac.outputs[0], fac2.inputs[0])
    L.new(fac2.outputs[0], mix.inputs["Factor"])
    L.new(img, mix.inputs["A"])
    return mix.outputs["Result"]


def _glow(tree, img, type="Bloom", seuil=1.0, douceur=0.3, force=1.0, taille=0.5, qualite="Medium", saturation=1.0):
    """Halo des pixels plus lumineux que `seuil` (nœud Glare de Blender 5 : réglages en entrées du nœud)."""
    g = tree.nodes.new("CompositorNodeGlare")
    g.inputs["Type"].default_value = type
    g.inputs["Quality"].default_value = qualite
    g.inputs["Threshold"].default_value = seuil
    g.inputs["Smoothness"].default_value = douceur
    g.inputs["Strength"].default_value = force
    g.inputs["Size"].default_value = taille
    g.inputs["Saturation"].default_value = saturation
    tree.links.new(img, g.inputs["Image"])
    return g.outputs["Image"]


def _compression(tree, img, debut=0.76, desaturation=0.15):
    """Hautes lumières de Khronos PBR Neutral (sans le pied) : pic = max(r, v, b) ; au-delà de `debut`,
    nouveau pic = 1 − d² / (pic + d − debut) avec d = 1 − debut, couleur × nouveau pic / pic, puis mélange vers le
    blanc de g = 1 − 1 / (desaturation × (pic − nouveau pic) + 1). Sous `debut` : inchangé."""
    L = tree.links

    def op(operation, a, b=None):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = operation
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                n.inputs[i].default_value = float(s)
            else:
                L.new(s, n.inputs[i])
        return n.outputs[0]

    sep = tree.nodes.new("CompositorNodeSeparateColor")
    L.new(img, sep.inputs["Image"])
    pic = op("MAXIMUM", op("MAXIMUM", sep.outputs["Red"], sep.outputs["Green"]), sep.outputs["Blue"])
    d = 1.0 - debut
    comprime = op("SUBTRACT", 1.0, op("DIVIDE", d * d, op("ADD", pic, d - debut)))
    haut = op("GREATER_THAN", pic, debut)
    nouveau = op("ADD", pic, op("MULTIPLY", haut, op("SUBTRACT", comprime, pic)))       # pic sous `debut`
    echelle = op("DIVIDE", nouveau, op("MAXIMUM", pic, 1e-6))
    g = op("SUBTRACT", 1.0, op("DIVIDE", 1.0, op("ADD", op("MULTIPLY", op("SUBTRACT", pic, nouveau), desaturation), 1.0)))
    comb = tree.nodes.new("CompositorNodeCombineColor")
    for canal in ("Red", "Green", "Blue"):
        L.new(op("MULTIPLY", sep.outputs[canal], echelle), comb.inputs[canal])
    L.new(sep.outputs["Alpha"], comb.inputs["Alpha"])
    blanc = tree.nodes.new("CompositorNodeCombineColor")
    for canal in ("Red", "Green", "Blue"):
        L.new(nouveau, blanc.inputs[canal])
    L.new(sep.outputs["Alpha"], blanc.inputs["Alpha"])
    mix = tree.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    L.new(g, mix.inputs["Factor"])
    L.new(comb.outputs["Image"], mix.inputs["A"])
    L.new(blanc.outputs["Image"], mix.inputs["B"])
    return mix.outputs["Result"]


def add_camera(name: str, loc_rbx, target_rbx, fov: float = 70.0, lens_shift=(0, 0)) -> bpy.types.Object:
    """Caméra placée en coordonnées Roblox ; `fov` vertical en degrés comme Camera.FieldOfView."""
    from mathutils import Vector
    cam = bpy.data.cameras.new(name)
    cam.sensor_fit = "VERTICAL"
    cam.angle_y = math.radians(fov)
    cam.clip_start = 0.5
    cam.clip_end = 6000
    cam.shift_x, cam.shift_y = lens_shift
    ob = bpy.data.objects.new(name, cam)
    bpy.context.scene.collection.objects.link(ob)
    loc = Vector(tuple(C @ np.asarray(loc_rbx, float)))
    tgt = Vector(tuple(C @ np.asarray(target_rbx, float)))
    ob.location = loc
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (tgt - loc).to_track_quat("-Z", "Y")
    return ob


def render(cam: bpy.types.Object, path: Path, res=(1600, 900), samples: int = 48) -> None:
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 1
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def export(blend: Path | None = None, glb: Path | None = None, fbx: Path | None = None) -> None:
    if blend:
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    if glb:
        bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_yup=True, export_apply=True,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=True)
    if fbx:
        bpy.ops.export_scene.fbx(filepath=str(fbx), apply_unit_scale=True, global_scale=1.0, axis_forward="-Z", axis_up="Y",
                                 mesh_smooth_type="FACE", path_mode="COPY", embed_textures=True)
