"""Décor PROVISOIRE : le bureau, la chaise et le PC. Il sert de plan de tournage pour les vraies images.

Axes : x vers la droite de l'image, y vers le fond, z vers le haut (mètres). La caméra est devant, côté −y.
Le PC est une « fenêtre » : derrière la dalle se trouve une petite scène 3D où vit la mascotte,
ce qui permet de la faire sortir de l'écran pour de vrai.
"""

from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from commun import (boite, collection, cylindre, ellipsoide, lumiere, mat, mat_lumiere, objet, revolution, srgb, tore, tube, vide)

# PC : centre de la dalle, rotation autour de z, taille utile
PC_CENTRE = (-0.395, 0.60, 1.085)
PC_ROT = math.radians(16)
PC_L, PC_H, PC_PROF = 0.60, 0.345, 0.30
BUREAU_Z = 0.74
CHAISE = (0.30, 0.02, 0.0)
CHAISE_ROT = math.radians(-27)


def _vu_de_dedans(nom, couleur, force, rough=0.6):
    """Matière visible seulement de l'intérieur : de dehors, on voit à travers."""
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    g = nt.nodes.new("ShaderNodeNewGeometry")
    e = nt.nodes.new("ShaderNodeEmission")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "teinte"
    e.inputs["Strength"].default_value = force
    nt.links.new(at.outputs["Color"], e.inputs["Color"])
    d = nt.nodes.new("ShaderNodeBsdfDiffuse")
    d.inputs["Color"].default_value = (*srgb(couleur), 1)
    ad = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(e.outputs[0], ad.inputs[0])
    nt.links.new(d.outputs[0], ad.inputs[1])
    t = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(g.outputs["Backfacing"], mx.inputs[0])
    nt.links.new(ad.outputs[0], mx.inputs[1])
    nt.links.new(t.outputs[0], mx.inputs[2])
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(mx.outputs[0], o.inputs[0])
    return m


class Chambre:
    def __init__(self):
        self.col = c = collection("Chambre")
        mur = mat("c_mur", "#4B4566", rough=0.95)
        sol = mat("c_sol", "#5A4A4E", rough=0.6)
        bois = mat("c_bois", "#8A5F45", rough=0.5)
        noir = mat("c_noir", "#1B1922", rough=0.45)
        gris = mat("c_gris", "#34303F", rough=0.6)
        # murs, sol, plinthe, tapis
        boite("mur_fond", (5.0, 0.05, 3.4), mur, None, c, (0, 1.16, 1.6), biseau=0)
        boite("sol", (5.0, 5.0, 0.04), sol, None, c, (0, -0.9, -0.02), biseau=0)
        boite("plinthe", (5.0, 0.03, 0.09), mat("c_plinthe", "#6B6488", rough=0.8), None, c, (0, 1.125, 0.045), biseau=0.006)
        cylindre("tapis", 0.95, 0.02, mat("c_tapis", "#6E5FA8", rough=1.0), None, c, (0.15, -0.35, 0.01), biseau=0.008, seg=72)
        cylindre("tapis_bord", 0.80, 0.022, mat("c_tapis2", "#7F70BC", rough=1.0), None, c, (0.15, -0.35, 0.0112), biseau=0.006, seg=72)
        # fenêtre du soir, à droite
        f = vide("fenetre", None, (0.66, 1.13, 1.62), c)
        objet("ciel", [(-0.33, -0.01, -0.42), (0.33, -0.01, -0.42), (0.33, -0.01, 0.42), (-0.33, -0.01, 0.42)], [(0, 1, 2, 3)], self._ciel(), f, c, lisse=False)
        cad = mat("c_cadre", "#D8D2E8", rough=0.6)
        for n, t, l in (("h", (0.74, 0.05, 0.045), (0, -0.02, 0.44)), ("b", (0.78, 0.09, 0.045), (0, -0.035, -0.44)),
                        ("g", (0.045, 0.05, 0.9), (-0.35, -0.02, 0)), ("d", (0.045, 0.05, 0.9), (0.35, -0.02, 0)),
                        ("m", (0.026, 0.035, 0.88), (0, -0.02, 0)), ("t", (0.70, 0.035, 0.026), (0, -0.02, 0.06))):
            boite(f"cadre_{n}", t, cad, f, c, l, biseau=0.006)
        # bureau
        boite("plateau", (1.32, 0.62, 0.036), bois, None, c, (-0.55, 0.60, BUREAU_Z - 0.018), biseau=0.008)
        for x in (-1.14, 0.04):
            for y in (0.36, 0.84):
                boite(f"pied_{x}_{y}", (0.045, 0.045, BUREAU_Z - 0.036), noir, None, c, (x, y, (BUREAU_Z - 0.036) / 2), biseau=0.006)
        boite("tiroir", (0.36, 0.46, 0.13), mat("c_tiroir", "#74503B", rough=0.55), None, c, (-0.90, 0.61, BUREAU_Z - 0.105), biseau=0.008)
        self._pc(c, noir, gris)
        # clavier, souris, tasse, livres, plante, lampe
        k = vide("clavier", None, (-0.43, 0.375, BUREAU_Z), c)
        k.rotation_euler = (0, 0, math.radians(7))
        boite("clavier_base", (0.33, 0.115, 0.014), gris, k, c, (0, 0, 0.008), biseau=0.005)
        V, F = [], []
        for r in range(4):
            for i in range(13):
                x, y = -0.150 + i * 0.025, 0.039 - r * 0.026
                b = len(V)
                a = 0.0102
                V += [(x - a, y - a, 0.015), (x + a, y - a, 0.015), (x + a, y + a, 0.015), (x - a, y + a, 0.015),
                      (x - a * .8, y - a * .8, 0.0215), (x + a * .8, y - a * .8, 0.0215), (x + a * .8, y + a * .8, 0.0215), (x - a * .8, y + a * .8, 0.0215)]
                F += [tuple(b + q for q in f) for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))]
        objet("touches", V, F, mat("c_touches", "#565067", rough=0.7), k, c, lisse=False)
        ellipsoide("souris", (0.028, 0.047, 0.018), gris, None, c, seg=28, rings=16, loc=(-0.165, 0.395, BUREAU_Z + 0.012))
        ms = vide("tasse", None, (-0.80, 0.43, BUREAU_Z), c)
        cer = mat("c_ceramique", "#E8917C", rough=0.35, coat=0.4)
        revolution("tasse_corps", [(0.030, 0.0), (0.036, 0.004), (0.038, 0.05), (0.038, 0.088), (0.0345, 0.088), (0.0335, 0.02), (0.001, 0.018)], cer, ms, c, seg=36)
        tube("tasse_anse", [(0.037, 0, 0.07), (0.062, 0, 0.066), (0.066, 0, 0.045), (0.056, 0, 0.026), (0.037, 0, 0.022)], 0.0055, cer, ms, c, sub=10)
        li = vide("pile_livres", None, (-0.94, 0.72, BUREAU_Z), c)
        z = 0
        for n, (l, p, h, coul, r) in enumerate(((0.21, 0.15, 0.030, "#6157F8", 0.1), (0.19, 0.14, 0.024, "#F4C77E", -0.12), (0.20, 0.145, 0.034, "#3D3A5C", 0.05))):
            boite(f"livre_{n}", (l, p, h), mat(f"c_livre{n}", coul, rough=0.7), li, c, (0, 0, z + h / 2), (0, 0, r), biseau=0.004)
            z += h
        self._plante((-0.03, 0.78, BUREAU_Z), c)
        self._lampe((-0.99, 0.49, BUREAU_Z + 0.0), c)
        # étagère murale
        boite("etagere", (0.62, 0.17, 0.026), bois, None, c, (-0.62, 1.05, 1.62), biseau=0.006)
        x = -0.89
        for n, (l, h, coul) in enumerate(((0.034, 0.20, "#8179FB"), (0.028, 0.23, "#E8917C"), (0.040, 0.18, "#F4C77E"), (0.030, 0.215, "#3BAFAD"), (0.034, 0.195, "#D8D2E8"))):
            boite(f"et_livre{n}", (l, 0.13, h), mat(f"c_et{n}", coul, rough=0.75), None, c, (x + l / 2, 1.05, 1.633 + h / 2), (0, 0.16 if n == 4 else 0, 0), biseau=0.003)
            x += l + (0.018 if n == 3 else 0.003)
        cylindre("et_pot", 0.045, 0.075, mat("c_pot", "#D8D2E8", rough=0.6), None, c, (-0.40, 1.05, 1.67), biseau=0.01)
        self._feuilles((-0.40, 1.05, 1.70), 0.10, 9, c, "et")
        self._chaise(c)
        self._lumieres(c)

    # ------------------------------------------------------------------
    def _ciel(self):
        m = bpy.data.materials.new("c_ciel")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (*srgb("#E8917C"), 1)
        r.color_ramp.elements[0].position = 0.0
        r.color_ramp.elements[1].color = (*srgb("#2A2566"), 1)
        r.color_ramp.elements[1].position = 0.85
        el = r.color_ramp.elements.new(0.32)
        el.color = (*srgb("#8A5FB5"), 1)
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Strength"].default_value = 0.9
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tc.outputs["Generated"], sp.inputs[0])
        nt.links.new(sp.outputs["Z"], r.inputs[0])
        nt.links.new(r.outputs[0], e.inputs[0])
        nt.links.new(e.outputs[0], o.inputs[0])
        return m

    def _pc(self, c, noir, gris):
        self.pc = pc = vide("PC", None, PC_CENTRE, c)
        pc.rotation_euler = (0, 0, PC_ROT)
        L, H, P = PC_L, PC_H, PC_PROF
        b = 0.016
        for n, t, l in (("haut", (L + 2 * b, 0.030, b), (0, 0.012, H / 2 + b / 2)), ("bas", (L + 2 * b, 0.030, 0.028), (0, 0.012, -H / 2 - 0.014)),
                        ("gauche", (b, 0.030, H), (-L / 2 - b / 2, 0.012, 0)), ("droite", (b, 0.030, H), (L / 2 + b / 2, 0.012, 0))):
            boite(f"pc_{n}", t, noir, pc, c, l, biseau=0.004)
        zb = BUREAU_Z - PC_CENTRE[2]
        boite("pc_colonne", (0.05, 0.03, abs(zb) - H / 2), gris, pc, c, (0, 0.05, (zb - H / 2) / 2), biseau=0.008)
        boite("pc_socle", (0.24, 0.17, 0.012), gris, pc, c, (0, 0.035, zb + 0.006), biseau=0.005)
        # scène derrière la dalle : fond, côtés, sol, plafond (visibles seulement à travers l'écran)
        x, z = L / 2, H / 2
        V = [(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z), (-x, P, -z), (x, P, -z), (x, P, z), (-x, P, z)]
        F = [(4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)]
        m = _vu_de_dedans("c_scene_pc", "#2A2158", 1.0)
        # quadrillage fin pour un dégradé propre (teinte portée par les sommets)
        VV, FF, CC = [], [], []
        n = 14
        for f in F:
            a, b1, c1, d = (np.array(V[i], float) for i in f)
            base = len(VV)
            for i in range(n + 1):
                for j in range(n + 1):
                    u, v = i / n, j / n
                    p = (a * (1 - u) + b1 * u) * (1 - v) + (d * (1 - u) + c1 * u) * v
                    VV.append(p)
                    CC.append(self._teinte(p, x, z, P))
            for i in range(n):
                for j in range(n):
                    q = base + i * (n + 1) + j
                    FF.append((q, q + n + 1, q + n + 2, q + 1))
        o = objet("pc_scene", VV, FF, m, pc, c, lisse=False)
        # oriente les faces vers l'intérieur
        centre = Vector((0, P / 2, 0))
        o.data.update()
        inv = [p.index for p in o.data.polygons if p.normal.dot(centre - p.center) < 0]
        if inv:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bm.faces.ensure_lookup_table()
            bmesh.ops.reverse_faces(bm, faces=[bm.faces[i] for i in inv])
            bm.to_mesh(o.data)
            bm.free()
        at = o.data.attributes.new("teinte", "FLOAT_COLOR", "POINT")
        at.data.foreach_set("color", np.array([(*q, 1) for q in CC], np.float32).ravel())
        o.visible_shadow = False
        self.scene_pc = o
        # petites lumières flottantes dans la scène du PC
        rng = np.random.default_rng(4)
        lu = mat_lumiere("c_lucioles", "#CFC6FF", 5.0)
        for i in range(16):
            ellipsoide(f"luciole_{i}", (0.0026 + 0.002 * rng.random(),) * 3, lu, pc, c, seg=10, rings=6,
                       loc=(rng.uniform(-x * .9, x * .9), rng.uniform(P * .45, P * .92), rng.uniform(-z * .5, z * .9))).visible_shadow = False
        # estrade sur laquelle se tient la mascotte
        cylindre("pc_estrade", 0.115, 0.022, mat("c_estrade", "#5B49C9", rough=0.4, coat=0.3), pc, c, (0, 0.15, -z + 0.011), biseau=0.006, seg=56)
        tore("pc_estrade_bord", 0.113, 0.0028, mat_lumiere("c_estrade_l", "#B9A2FF", 3.5), pc, c, (0, 0.15, -z + 0.022))
        # onde quand la mascotte traverse la dalle
        self.ondes = []
        for i in range(3):
            m_ = bpy.data.materials.new(f"c_onde{i}")
            m_.use_nodes = True
            nt = m_.node_tree
            nt.nodes.clear()
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs[0].default_value = (*srgb("#C9B8FF"), 1)
            em.inputs[1].default_value = 4.0
            mx = nt.nodes.new("ShaderNodeMixShader")
            mx.inputs[0].default_value = 0.0
            ou = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(tr.outputs[0], mx.inputs[1])
            nt.links.new(em.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], ou.inputs[0])
            t = tore(f"onde_{i}", 0.1, 0.0016, m_, pc, c, (0, -0.004, -0.02), (math.pi / 2, 0, 0), seg=72, sub=8)
            t.visible_shadow = False
            self.ondes.append((t, mx))

    @staticmethod
    def _teinte(p, x, z, P):
        """Dégradé violet de la scène du PC : plus clair au fond et près du sol."""
        a, b, c = np.array(srgb("#1B1440")), np.array(srgb("#4A35B8")), np.array(srgb("#9A86FF"))
        prof = p[1] / P
        d = math.hypot(p[0] / x * 0.8, (p[2] + z * 0.35) / z)
        k = max(0.0, 1 - d * 0.75) * prof ** 1.5
        q = a * (1 - min(1, k * 1.6)) + b * min(1, k * 1.6)
        return q + (c - q) * max(0, k - 0.62) * 1.0

    def _plante(self, loc, c):
        o = vide("plante", None, loc, c)
        revolution("pot", [(0.038, 0), (0.044, 0.004), (0.055, 0.085), (0.058, 0.09), (0.052, 0.09), (0.049, 0.078), (0.001, 0.076)], mat("c_pot2", "#F3EEE6", rough=0.6), o, c)
        self._feuilles((loc[0], loc[1], loc[2] + 0.075), 0.17, 13, c, "pl")

    def _feuilles(self, loc, h, n, c, pre):
        rng = np.random.default_rng(len(pre) + n)
        ve = mat("c_feuille", "#4F8F72", rough=0.6)
        for i in range(n):
            a = i * 2.399 + rng.uniform(-.2, .2)
            inc = rng.uniform(0.25, 1.0)
            l = h * rng.uniform(0.7, 1.1)
            V, F = [], []
            m = 8
            for j in range(m + 1):
                u = j / m
                ang = inc * (0.35 + 0.9 * u)
                r, z = l * u * math.sin(ang), l * u * math.cos(ang * 0.8)
                w = 0.20 * l * math.sin(math.pi * min(1, u * 0.94 + 0.05)) ** 0.8
                for s in (-1, 0, 1):
                    V.append((r * math.cos(a) - s * w * math.sin(a), r * math.sin(a) + s * w * math.cos(a), z + 0.02 * l * abs(s)))
            for j in range(m):
                for k in (0, 1):
                    q = j * 3 + k
                    F.append((q, q + 1, q + 4, q + 3))
            f = objet(f"feuille_{pre}_{i}", V, F, ve, None, c)
            f.location = loc

    def _lampe(self, loc, c):
        o = vide("lampe", None, loc, c)
        me = mat("c_lampe", "#F4C77E", rough=0.4, coat=0.3)
        cylindre("lampe_pied", 0.062, 0.018, me, o, c, (0, 0, 0.009), biseau=0.006)
        tube("lampe_bras", [(0, 0, 0.015), (-0.015, 0.01, 0.15), (-0.005, 0.0, 0.27), (0.045, -0.01, 0.345)], 0.007, me, o, c)
        ab = vide("lampe_tete", o, (0.055, -0.012, 0.345), c)
        ab.rotation_euler = (0.12, 0.75, 0)
        revolution("lampe_abat", [(0.022, 0.05), (0.030, 0.045), (0.066, -0.035), (0.063, -0.035), (0.027, 0.04), (0.001, 0.042)], me, ab, c)
        ellipsoide("lampe_ampoule", (0.024, 0.024, 0.024), mat_lumiere("c_ampoule", "#FFE2A6", 14), ab, c, seg=20, rings=12, loc=(0, 0, -0.012))

    def _chaise(self, c):
        ch = self.chaise = vide("chaise", None, CHAISE, c)
        ch.rotation_euler = (0, 0, CHAISE_ROT)
        as_ = mat("c_assise", "#3A3466", rough=0.85)
        li = mat("c_lisere", "#8179FB", rough=0.6)
        no = mat("c_noir", "#1B1922")
        boite("assise", (0.50, 0.50, 0.09), as_, ch, c, (0, 0.0, 0.475), (0.05, 0, 0), biseau=0.035, seg=5)
        d = vide("dossier", ch, (0, 0.20, 0.50), c)
        d.rotation_euler = (-0.27, 0, 0)
        boite("dossier_coque", (0.46, 0.085, 0.74), as_, d, c, (0, 0.045, 0.40), biseau=0.04, seg=5)
        boite("appui_tete", (0.28, 0.08, 0.15), as_, d, c, (0, 0.040, 0.83), biseau=0.035, seg=5)
        for s in (-1, 1):
            tube(f"lisere_{s}", [(s * 0.165, 0.000, 0.09), (s * 0.172, -0.002, 0.40), (s * 0.155, 0.0, 0.70)], 0.006, li, d, c, sub=8)
            tube(f"accoudoir_pied_{s}", [(s * 0.255, 0.05, 0.45), (s * 0.30, 0.04, 0.50), (s * 0.305, 0.02, 0.655)], 0.014, no, ch, c)
            boite(f"accoudoir_{s}", (0.07, 0.25, 0.030), no, ch, c, (s * 0.305, -0.02, 0.668), biseau=0.013, seg=4)
        cylindre("verin", 0.028, 0.30, no, ch, c, (0, 0, 0.29), biseau=0.004)
        for i in range(5):
            a = i * 2 * math.pi / 5 + 0.3
            x, y = math.cos(a), math.sin(a)
            tube(f"etoile_{i}", [(x * 0.02, y * 0.02, 0.125), (x * 0.16, y * 0.16, 0.10), (x * 0.285, y * 0.285, 0.075)], 0.02, no, ch, c, rayons=[0.024, 0.02, 0.015])
            ellipsoide(f"roulette_{i}", (0.03, 0.03, 0.03), no, ch, c, seg=18, rings=12, loc=(x * 0.285, y * 0.285, 0.032))

    def _lumieres(self, c):
        s = bpy.context.scene
        w = bpy.data.worlds.new("Ambiance")
        s.world = w
        if w.node_tree is None:
            w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value = (*srgb("#6A5F9E"), 1)
        bg.inputs[1].default_value = 0.30
        self.l = {
            "cle": lumiere("cle_chaude", "AREA", (1.35, -2.0, 2.35), (0.15, 0.0, 0.85), 46, "#FFE0B8", 1.1, col=c),
            "douce": lumiere("douce_violette", "AREA", (-1.7, -1.5, 1.7), (0.1, 0.0, 0.9), 16, "#A99BFF", 1.4, col=c),
            "lampe": lumiere("lampe_bureau", "POINT", (-0.905, 0.455, 1.05), None, 3.2, "#FFCB8A", 0.03, col=c),
            "mur": lumiere("bandeau_mur", "AREA", (-0.45, 0.93, 0.95), (-0.45, 1.16, 1.25), 7, "#8F5BFF", 0.9, col=c),
        }
        # lumière de la dalle : éclaire le bureau et le personnage
        pc = lumiere("lueur_pc", "AREA", (0, -0.03, 0), None, 5.0, "#9A86FF", 0.5, parent=self.pc, col=c)
        pc.rotation_euler = (-math.pi / 2, 0, 0)
        pc.data.shape, pc.data.size, pc.data.size_y = "RECTANGLE", PC_L, PC_H
        pc.visible_camera = False
        self.l["pc"] = pc
        dedans = lumiere("scene_pc", "POINT", (0.06, 0.05, 0.13), None, 1.1, "#E6DCFF", 0.04, parent=self.pc, col=c)
        self.l["scene"] = dedans
        for k in ("cle", "douce", "mur"):
            self.l[k].visible_camera = False

    def vers_monde(self, p):
        """Point du repère du PC → monde (x droite, y vers le fond, z haut, origine au centre de la dalle)."""
        return Matrix.LocRotScale(Vector(PC_CENTRE), Matrix.Rotation(PC_ROT, 3, "Z"), None) @ Vector(p)

    def onde(self, k):
        """k = 0 … 1 : avancée de l'onde sur la dalle (0 = rien)."""
        for i, (t, mx) in enumerate(self.ondes):
            u = max(0.0, min(1.0, k * 1.35 - i * 0.16))
            t.scale = (0.25 + 1.45 * u,) * 2 + (1,)
            mx.inputs[0].default_value = 0.0 if u <= 0 or u >= 1 else (1 - u) ** 1.3 * 0.9
