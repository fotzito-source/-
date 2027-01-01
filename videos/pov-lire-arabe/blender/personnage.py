"""Personnage PROVISOIRE (il tient la place des vraies images) : sweat à capuche, assis, téléphone en main.

Repère du personnage : il regarde vers −Y, sa droite est du côté −X, l'origine est au sol sous l'assise.
Tout se règle avec `Personnage.pose(...)` : tête, regard, bouche, téléphone (le bras suit tout seul).
"""

from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from commun import (boite, collection, cylindre, ellipsoide, lerp, lumiere, maille_sdf, mat, mat_lumiere, objet, sdf_boite,
                    sdf_capsule, sdf_ellipsoide, soustrait, srgb, tube, union, vide)

# squelette de repos (mètres)
BASSIN = np.array((0, -0.05, 0.615))
POITRINE = np.array((0, 0.115, 0.875))
COU = np.array((0, 0.125, 1.015))
TETE = np.array((0, 0.045, 1.182))
EPAULE = {"d": np.array((-0.165, 0.125, 0.955)), "g": np.array((0.165, 0.125, 0.955))}
L1, L2 = 0.262, 0.285  # bras, avant-bras
PENTE_TETE = math.radians(20)  # tête penchée vers le téléphone au repos

# le téléphone dans le repère du personnage (centre, direction du regard)
TEL_REPOS = (np.array((-0.045, -0.275, 0.975)), np.array((0.05, 0.80, 0.60)))
POIGNET_TEL = np.array((0.034, -0.142, -0.046))  # poignet dans le repère du téléphone
MAIN_G = np.array((0.155, -0.235, 0.735))


def base_telephone(centre, normale, roulis=0.0):
    """Matrice du téléphone : X = droite de l'écran, Y = haut, Z = vers les yeux."""
    z = Vector(normale).normalized()
    x = Vector((-1, 0, 0))
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    if roulis:
        m = m @ Matrix.Rotation(roulis, 4, "Z")
    m.translation = Vector(centre)
    return m


def coude(epaule, main, pole):
    """Position du coude (cinématique inverse à deux segments)."""
    e, m, p = (Vector(v) for v in (epaule, main, pole))
    d = m - e
    dist = min(d.length, (L1 + L2) * 0.999)
    u = d.normalized()
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(L1 * L1 - a * a, 0))
    v = (p - u * p.dot(u)).normalized()
    return e + u * a + v * h


def _repere(a, b, pole):
    """Repère orthonormé aligné sur le segment a→b (sert à faire suivre les manches)."""
    y = (Vector(b) - Vector(a)).normalized()
    x = Vector(pole).cross(y).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(a)
    return m


class Personnage:
    def __init__(self, nom="Personnage"):
        self.nom = nom
        self.col = c = collection(nom)
        self.racine = vide(f"{nom}.racine", col=c)
        sweat = mat("p_sweat", "#E2A04A", rough=0.92)
        doubl = mat("p_cordon", "#F4E3C4", rough=0.9)
        jean = mat("p_jean", "#39405E", rough=0.9)
        peau = mat("p_peau", "#C98E6C", rough=0.62)
        self.peau = peau

        Rt = np.array(Matrix.Rotation(PENTE_TETE, 3, "X"))  # colonnes = axes de la tête
        av = Rt @ np.array((0, -1, 0))
        ht = Rt @ np.array((0, 0, 1))
        self.Rt = Rt
        bras = {}
        tel = base_telephone(*TEL_REPOS)
        self.poignet_repos = {"d": np.array(tel @ Vector(POIGNET_TEL)), "g": MAIN_G}
        self.pole = {"d": np.array((-1.0, 0.35, -0.9)), "g": np.array((1.0, 0.45, -0.9))}
        for s in "dg":
            bras[s] = (EPAULE[s], np.array(coude(EPAULE[s], self.poignet_repos[s], self.pole[s])), self.poignet_repos[s])
        self.repos = bras

        # ---------------------------------------------------------------- sweat (torse, manches, capuche)
        def torse(P):
            d = sdf_capsule(P, BASSIN + (0, 0.0, 0.0), POITRINE, 0.15, 0.148)
            d = union(d, sdf_capsule(P, EPAULE["d"], EPAULE["g"], 0.074), 0.07)
            d = union(d, sdf_ellipsoide(P, BASSIN + (0, 0.0, -0.012), (0.172, 0.16, 0.088)), 0.05)
            # bourrelet de tissu au bas du sweat et poche kangourou
            d = union(d, sdf_capsule(P, POITRINE + (0, -0.13, -0.15), POITRINE + (0, -0.09, -0.045), 0.055), 0.05)
            return d

        def manche(P, s):
            e, k, w = bras[s]
            dirw = (w - k) / np.linalg.norm(w - k)
            d = sdf_capsule(P, e, k, 0.07, 0.056)
            d = union(d, sdf_capsule(P, k, w - dirw * 0.015, 0.056, 0.044), 0.02)
            # poignet resserré
            d = union(d, sdf_capsule(P, w - dirw * 0.030, w - dirw * 0.006, 0.039), 0.008)
            return d

        def capuche(P):
            # enveloppe épaisse autour de la tête, ouverte devant
            o = TETE + ht * 0.014 - av * 0.012
            d = sdf_ellipsoide(P, o, (0.158, 0.168, 0.178), Rt)
            d = union(d, sdf_capsule(P, COU + (0, 0.0, -0.045), COU + (0, -0.01, 0.05), 0.128, 0.108), 0.07)
            creux = sdf_ellipsoide(P, TETE + av * 0.012, (0.128, 0.136, 0.145), Rt)
            bouche = sdf_ellipsoide(P, TETE + av * 0.155 - ht * 0.002, (0.113, 0.125, 0.131), Rt)
            return soustrait(soustrait(d, creux, 0.012), bouche, 0.03)

        def sweat_total(P):
            d = union(torse(P), union(manche(P, "d"), manche(P, "g"), 0.0), 0.035)
            return union(d, capuche(P), 0.03)

        o = maille_sdf(f"{nom}.sweat", sweat_total, (-0.42, -0.36, 0.48), (0.42, 0.33, 1.41), 0.0058, sweat, self.racine, c, lissage=6)
        self.sweat = o
        # cordons de la capuche, posés sur le tissu
        def devant(x, z):
            lo, hi = -0.34, 0.1
            for _ in range(30):
                m = (lo + hi) / 2
                if float(sweat_total(np.array([[x, m, z]]))[0]) > 0:
                    lo = m
                else:
                    hi = m
            return lo

        for s in (-1, 1):
            zs = np.linspace(TETE[2] - 0.165, TETE[2] - 0.165 - (0.125 if s < 0 else 0.105), 9)
            pts = [(s * (0.040 + 0.010 * i / 8), devant(s * (0.040 + 0.010 * i / 8), z) - 0.002, z) for i, z in enumerate(zs)]
            self._lie(tube(f"{nom}.cordon_{s}", pts, 0.0046, doubl, self.racine, c, sub=10, rayons=[0.0042] * 7 + [0.0062, 0.0056]), "poitrine")
        # ---------------------------------------------------------------- jean et chaussures
        HAN = {s: np.array((x * 0.092, -0.07, 0.592)) for s, x in (("d", -1), ("g", 1))}
        GEN = {"d": np.array((-0.155, -0.475, 0.625)), "g": np.array((0.135, -0.50, 0.60))}
        CHE = {"d": np.array((-0.175, -0.645, 0.185)), "g": np.array((0.165, -0.73, 0.175))}

        def pantalon(P):
            d = sdf_ellipsoide(P, BASSIN + (0, -0.005, -0.03), (0.165, 0.15, 0.092))
            for s in "dg":
                j = sdf_capsule(P, HAN[s], GEN[s], 0.088, 0.069)
                j = union(j, sdf_capsule(P, GEN[s], CHE[s], 0.067, 0.056), 0.03)
                bas = (CHE[s] - GEN[s]) / np.linalg.norm(CHE[s] - GEN[s])
                j = union(j, sdf_capsule(P, CHE[s] - bas * 0.03, CHE[s] + bas * 0.02, 0.059), 0.01)
                d = union(d, j, 0.045 if s == "d" else 0.02)
            return d

        maille_sdf(f"{nom}.jean", pantalon, (-0.30, -0.84, 0.07), (0.30, 0.15, 0.76), 0.0078, jean, self.racine, c)
        for s in "dg":
            self._chaussure(s, CHE[s])

        # ---------------------------------------------------------------- tête : un « vide » au cou, un au centre
        self.cou = vide(f"{nom}.cou", self.racine, tuple(COU), c)
        self.tete = vide(f"{nom}.tete", self.cou, tuple(TETE - COU), c)
        self.tete.rotation_euler = (PENTE_TETE, 0, 0)
        r = self.rayon = np.array((0.117, 0.122, 0.135))

        def visage(P):
            d = sdf_ellipsoide(P, (0, 0, 0.004), r)
            d = union(d, sdf_ellipsoide(P, (0, -0.022, -0.06), (0.082, 0.082, 0.072)), 0.04)  # mâchoire
            d = union(d, sdf_ellipsoide(P, (0, -0.121, -0.016), (0.0155, 0.016, 0.0145)), 0.014)  # nez
            d = union(d, sdf_capsule(P, (0, 0.02, -0.09), (0, 0.05, -0.17), 0.055), 0.03)  # cou
            return d

        self.f_visage = visage
        maille_sdf(f"{nom}.visage", visage, (-0.14, -0.16, -0.23), (0.14, 0.14, 0.155), 0.0055, peau, self.tete, c)
        # cheveux visibles sous la capuche (une simple frange)
        cheveux = mat("p_cheveux", "#2B2024", rough=0.8)

        def frange(P):
            d = sdf_ellipsoide(P, (0, 0.006, 0.014), r + 0.011)
            return soustrait(d, sdf_ellipsoide(P, (0.012, -0.115, -0.045), (0.135, 0.10, 0.118)), 0.012)

        maille_sdf(f"{nom}.cheveux", frange, (-0.14, -0.15, -0.14), (0.14, 0.15, 0.17), 0.006, cheveux, self.tete, c)
        # yeux, sourcils, bouche
        noir = mat("p_oeil", "#17131C", rough=0.08, coat=1.0)
        blanc = mat_lumiere("p_reflet", "#FFFFFF", 1.4)
        self.regard = vide(f"{nom}.regard", self.tete, col=c)
        self.yeux, self.sourcils = [], []
        for s in (-1, 1):
            p = self._sur_visage(s * 0.044, 0.010)
            oe = vide(f"{nom}.oeil_{s}", self.regard, tuple(p), c)
            oe.rotation_euler = (0, 0, s * 0.33)
            ellipsoide(f"{nom}.pupille_{s}", (0.0145, 0.0062, 0.0205), noir, oe, c, seg=28, rings=18)
            ellipsoide(f"{nom}.reflet_{s}", (0.0036, 0.002, 0.0046), blanc, oe, c, seg=12, rings=8, loc=(0.0045, -0.0062, 0.0078))
            self.yeux.append(oe)
            b = vide(f"{nom}.sourcil_{s}", self.tete, tuple(self._sur_visage(s * 0.047, 0.050, 0.001)), c)
            pts = []
            for u in np.linspace(-1, 1, 9):
                q = self._sur_visage(s * 0.047 + 0.0215 * u, 0.050 + 0.0045 * (1 - u * u), 0.001)
                pts.append(q - np.array(b.location))
            tube(f"{nom}.sourcil_trait_{s}", pts, 0.0046, cheveux, b, c, sub=10,
                 rayons=[0.0030 + 0.0020 * math.sin(math.pi * i / 8) for i in range(9)])
            self.sourcils.append((s, b, Vector(b.location)))
        self._bouche()

        # ---------------------------------------------------------------- téléphone + main droite, main gauche
        self.tel = Telephone(f"{nom}.telephone", c, peau)
        self.tel.racine.parent = self.racine
        self._main_gauche(peau)
        self._armature()
        self.sans_tete(False)
        self.pose()

    # ------------------------------------------------------------------ morceaux
    def _sur_visage(self, x, z, dehors=0.0):
        """Point du visage vu de face en (x, z), cherché par dichotomie dans la SDF."""
        lo, hi = -0.16, 0.0
        for _ in range(36):
            m = (lo + hi) / 2
            if float(self.f_visage(np.array([[x, m, z]]))[0]) > 0:
                lo = m
            else:
                hi = m
        return np.array((x, lo - dehors, z))

    def _chaussure(self, s, che):
        c = self.col
        haut = mat("p_basket", "#8179FB", rough=0.7)
        sem = mat("p_semelle", "#F3EEE6", rough=0.6)
        o = vide(f"{self.nom}.pied_{s}", self.racine, (che[0], che[1] - 0.035, 0.0), c)
        o.rotation_euler = (0, 0, -0.22 if s == "d" else 0.2)

        def dessus(P):
            d = sdf_ellipsoide(P, (0, -0.055, 0.062), (0.047, 0.098, 0.044))
            d = union(d, sdf_capsule(P, (0, 0.018, 0.07), (0, 0.035, 0.125), 0.046, 0.047), 0.03)
            return np.maximum(d, 0.030 - P[..., 2])

        def semelle(P):
            q = np.hypot(P[..., 0] / 0.054, (P[..., 1] + 0.045) / 0.118) - 1
            d = q * 0.05
            return np.maximum(d, np.abs(P[..., 2] - 0.018) - 0.018)

        maille_sdf(f"{self.nom}.basket_{s}", dessus, (-0.07, -0.18, 0.0), (0.07, 0.10, 0.19), 0.0062, haut, o, c)
        maille_sdf(f"{self.nom}.semelle_{s}", semelle, (-0.07, -0.18, -0.008), (0.07, 0.10, 0.05), 0.0055, sem, o, c)

    def _bouche(self):
        """Bouche = une lentille sombre collée au visage ; ouverture et sourire sont des clés de forme."""
        n = 24
        zc = -0.058

        def forme(ouvre, sourire, large):
            pts = []
            for cote in (1, -1):
                for i in range(n + 1):
                    u = -1 + 2 * i / n
                    b = math.sqrt(max(0.0, 1 - u * u))
                    z = zc + sourire * 0.0125 * (u * u - 0.45) + cote * 0.0026 * (1 - u ** 6)
                    z += ouvre * b * (0.0065 if cote > 0 else -0.0185)
                    pts.append(self._sur_visage(0.0245 * u * large, z, 0.0016))
            return pts

        V = forme(0, 0, 1)
        F = [(i, i + n + 1, i + n + 2, i + 1) for i in range(n)]
        o = objet(f"{self.nom}.bouche", V, F, mat("p_bouche", "#4A1B1E", rough=0.6), self.tete, self.col)
        o.shape_key_add(name="Repos", from_mix=False)
        self.cles = {}
        for nom, p in (("ouvre", (1, 0, 1)), ("sourire", (0, 1, 1)), ("triste", (0, -1, 1)), ("rond", (0.25, 0, 0.45))):
            k = o.shape_key_add(name=nom, from_mix=False)
            k.data.foreach_set("co", np.array(forme(*p), np.float32).ravel())
            k.slider_min, k.slider_max = -1.0, 1.6
            self.cles[nom] = k

    def _main_gauche(self, peau):
        """Main posée sur la cuisse (mitaine + pouce), suffisante en plan large."""
        w = MAIN_G
        e = self.repos["g"][1]
        u = (w - e) / np.linalg.norm(w - e)
        o = vide(f"{self.nom}.main_g", self.racine, tuple(w), self.col)
        cible = np.array((-0.25, -0.9, -0.42))
        cible /= np.linalg.norm(cible)

        def main(P):
            d = sdf_capsule(P, -u * 0.02, cible * 0.03, 0.028, 0.031)
            lat = np.cross(cible, (0, 0, 1))
            lat /= np.linalg.norm(lat)
            for i in range(4):
                b = cible * 0.045 + lat * (0.025 - i * 0.0165)
                d = union(d, sdf_capsule(P, b, b + cible * (0.052 - 0.006 * abs(i - 1.3)) + np.array((0, 0, -0.012)), 0.0102, 0.0088), 0.007)
            d = union(d, sdf_capsule(P, cible * 0.01 - lat * 0.024, cible * 0.055 - lat * 0.05 + np.array((0, 0, -0.004)), 0.0115, 0.0095), 0.01)
            return d

        maille_sdf(f"{self.nom}.main_g_maille", main, (-0.12, -0.15, -0.1), (0.12, 0.08, 0.08), 0.0042, peau, o, self.col)
        self.main_g = o

    # ------------------------------------------------------------------ armature (os indépendants, calculés ici)
    def _lie(self, o, os_):
        self._rigides = getattr(self, "_rigides", [])
        self._rigides.append((o, os_))
        return o

    def _armature(self):
        ar = bpy.data.armatures.new(f"{self.nom}.squelette")
        ob = bpy.data.objects.new(f"{self.nom}.squelette", ar)
        self.col.objects.link(ob)
        ob.parent = self.racine
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        seg = {"bassin": (BASSIN, BASSIN + (0, 0.02, 0.1)), "poitrine": (BASSIN, POITRINE), "tete": (COU, TETE)}
        for s in "dg":
            e, k, w = self.repos[s]
            seg[f"bras_{s}"], seg[f"avant_{s}"] = (e, k), (k, w)
        for n, (a, b) in seg.items():
            eb = ar.edit_bones.new(n)
            eb.head, eb.tail = tuple(a), tuple(b)
        bpy.ops.object.mode_set(mode="OBJECT")
        ob.hide_render = True
        self.squelette = ob
        for pb in ob.pose.bones:
            pb.rotation_mode = "QUATERNION"
        # poids : chaque sommet suit le membre dont il est le plus proche, avec un raccord doux
        me = self.sweat.data
        P = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", P)
        P = P.reshape(-1, 3).astype(float)
        d = {}
        for s in "dg":
            e, k, w = self.repos[s]
            d[f"bras_{s}"] = sdf_capsule(P, e + (k - e) * 0.22, k, 0.062, 0.056)
            d[f"avant_{s}"] = sdf_capsule(P, k, w, 0.056, 0.042)
        d["poitrine"] = np.minimum(sdf_capsule(P, BASSIN + (POITRINE - BASSIN) * 0.55, POITRINE, 0.16), sdf_capsule(P, EPAULE["d"] * (0.7, 1, 1), EPAULE["g"] * (0.7, 1, 1), 0.085))
        d["bassin"] = sdf_ellipsoide(P, BASSIN + (0, 0, -0.01), (0.19, 0.17, 0.1))
        d["tete"] = sdf_ellipsoide(P, TETE + (0, 0.02, 0.02), (0.165, 0.175, 0.17))
        noms = list(d)
        D = np.stack([d[n] for n in noms], 1)
        D -= D.min(1, keepdims=True)
        W = np.exp(-D / 0.016)
        W[W < 0.02] = 0
        W /= W.sum(1, keepdims=True)
        for j, n in enumerate(noms):
            vg = self.sweat.vertex_groups.new(name=n)
            idx = np.nonzero(W[:, j] > 0)[0]
            q = np.round(W[idx, j], 2)
            for v in np.unique(q):
                if v > 0:
                    vg.add([int(i) for i in idx[q == v]], float(v), "REPLACE")
        self.masque = self.sweat.modifiers.new("sans_capuche", "MASK")
        self.masque.vertex_group, self.masque.invert_vertex_group, self.masque.threshold = "tete", True, 0.08
        m = self.sweat.modifiers.new("squelette", "ARMATURE")
        m.object = ob
        for o, n in getattr(self, "_rigides", []):
            vg = o.vertex_groups.new(name=n)
            vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
            o.modifiers.new("squelette", "ARMATURE").object = ob

    def sans_tete(self, oui):
        """Plan subjectif : la caméra est à la place des yeux, on retire la tête et la capuche."""
        self.masque.show_render = self.masque.show_viewport = oui
        for o in [self.cou, *self.cou.children_recursive]:
            if o.type != "EMPTY":
                o.hide_render = o.hide_viewport = oui

    def _os(self, nom, T):
        """Applique à un os la transformation T (repère du personnage, depuis le repos)."""
        pb = self.squelette.pose.bones[nom]
        r = pb.bone.matrix_local
        m = r.inverted() @ T @ r
        pb.location, pb.rotation_quaternion, pb.scale = m.decompose()

    # ------------------------------------------------------------------ animation
    def pose(self, tete=(0, 0, 0), regard=(0, 0), yeux=0.55, sourcils=(0.0, 0.0), bouche=0.0, sourire=0.0, rond=0.0,
             tel=None, tel_roulis=0.0, pouce=0.0, pouce_appui=1.0, pouce_ecart=0.0, respire=0.0, affaisse=0.0, main_g=None):
        """Angles en radians.

        tete = (baisse +, tourne vers sa gauche +, penche) en plus de la pose de repos ;
        regard = (gauche/droite, haut/bas) ; yeux = ouverture (0 fermé, 1 grand ouvert) ;
        sourcils = (hauteur, inclinaison) ; tel = (centre, normale) ; pouce = −1 … 1 (glissement sur l'écran) ;
        respire = gonflement du torse ; affaisse = épaules qui tombent.
        """
        # torse : pivote autour du bassin et se gonfle légèrement
        pv = Vector(BASSIN)
        Tp = (Matrix.Translation(pv + Vector((0, 0.0, -0.016 * affaisse + 0.006 * respire))) @ Matrix.Rotation(-0.05 * respire + 0.05 * affaisse, 4, "X")
              @ Matrix.Diagonal((1 + 0.02 * respire, 1 + 0.045 * respire, 1 + 0.012 * respire, 1)) @ Matrix.Translation(-pv))
        self._os("bassin", Matrix.Identity(4))
        self._os("poitrine", Tp)
        # tête : suit le torse puis tourne autour du cou
        c = Tp @ Vector(COU)
        Rq = Matrix.Rotation(tete[1], 4, "Z") @ Matrix.Rotation(tete[0], 4, "X") @ Matrix.Rotation(tete[2], 4, "Y")
        Tt = Matrix.Translation(c) @ Rq @ Matrix.Translation(-Vector(COU))
        self._os("tete", Tt)
        self.cou.location = c
        self.cou.rotation_mode = "QUATERNION"
        self.cou.rotation_quaternion = Rq.to_quaternion()
        # visage
        self.regard.rotation_euler = (regard[1], 0, regard[0])
        for o in self.yeux:
            o.scale = (1 + 0.12 * max(0, yeux - 0.9), 1, max(0.07, yeux))
        for s, b, p0 in self.sourcils:
            b.location = p0 + Vector((0, 0, 0.014 * sourcils[0] - 0.007 * (1 - min(1, yeux))))
            b.rotation_euler = (0, s * sourcils[1], 0)
        self.cles["ouvre"].value = bouche
        self.cles["sourire"].value = max(0, sourire)
        self.cles["triste"].value = max(0, -sourire)
        self.cles["rond"].value = rond
        # téléphone, puis bras droit par cinématique inverse
        M = base_telephone(*(tel or TEL_REPOS), tel_roulis)
        self.tel.racine.rotation_mode = "QUATERNION"
        self.tel.racine.location, self.tel.racine.rotation_quaternion = M.translation, M.to_quaternion()
        self.tel.pouce(pouce, pouce_appui, pouce_ecart)
        cibles = {"d": M @ Vector(POIGNET_TEL), "g": Vector(MAIN_G if main_g is None else main_g)}
        for s in "dg":
            e0, k0, w0 = self.repos[s]
            e = Tp @ Vector(e0)
            w = cibles[s]
            k = coude(e, w, self.pole[s])
            self._os(f"bras_{s}", _repere(e, k, self.pole[s]) @ _repere(e0, k0, self.pole[s]).inverted())
            self._os(f"avant_{s}", _repere(k, w, self.pole[s]) @ _repere(k0, w0, self.pole[s]).inverted())
        self.main_g.location = cibles["g"]
        self.M_tel = M


def camera_subjective(cam, M, recul=0.285, focale=42.0, vise_xy=(0.002, -0.006), decal=(0.004, -0.030)):
    """Place la caméra entre les yeux et l'écran ; M = matrice monde du téléphone."""
    cible = M @ Vector((vise_xy[0], vise_xy[1], 0))
    cam.location = M @ Vector((decal[0], decal[1], recul))
    d = (cible - cam.location).normalized()
    x = d.cross(M.to_3x3() @ Vector((0, 1, 0))).normalized()
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = Matrix((x, x.cross(d), -d)).transposed().to_quaternion()
    cam.data.lens = focale


class Telephone:
    """Téléphone et main droite, dans le repère de l'écran (X droite, Y haut, Z vers les yeux)."""

    L, H, E = 0.0745, 0.1560, 0.0082

    def __init__(self, nom, col, peau):
        self.racine = r = vide(f"{nom}.racine", col=col)
        coque = mat("t_coque", "#26242E", rough=0.28, metal=0.6)
        vitre = mat("t_bord", "#050507", rough=0.12, coat=1.0)
        L, H, E = self.L, self.H, self.E

        def corps(P):
            q = np.abs(P[..., :2]) - (np.array((L / 2, H / 2)) - 0.0125)
            d2 = np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - 0.0125
            dz = np.abs(P[..., 2]) - E / 2
            return np.maximum(d2, dz) + 0.0  # tranche nette, le biseau vient du lissage

        # coque : contour arrondi extrudé avec un petit chanfrein
        self._plaque(f"{nom}.coque", L, H, 0.0125, E, coque, r, col, chanfrein=0.0016)
        self._plaque(f"{nom}.vitre", L - 0.0022, H - 0.0022, 0.0115, 0.0006, vitre, r, col, z=E / 2)
        # écran : surface émissive dont la texture est fournie image par image
        self.ecran = self._ecran(f"{nom}.ecran", L - 0.0052, H - 0.0052, 0.0100, r, col)
        boite(f"{nom}.camera", (0.030, 0.030, 0.0016), mat("t_camera", "#1A1822", rough=0.3, metal=0.5), r, col,
              loc=(-0.017, 0.056, -E / 2 - 0.0006), biseau=0.006)
        for dx, dy in ((-0.0065, 0.0065), (0.0065, 0.0065), (-0.0065, -0.0065)):
            cylindre(f"{nom}.objectif{dx}{dy}", 0.0047, 0.0016, vitre, r, col, loc=(-0.017 + dx, 0.056 + dy, -E / 2 - 0.0018), biseau=0.0005, seg=24)

        # lueur de l'écran sur les doigts et le visage
        self.lueur = lumiere(f"{nom}.lueur", "AREA", (0, 0, E / 2 + 0.0035), None, 0.10, "#DCD6FF", 0.07, parent=r, col=col)
        self.lueur.data.shape, self.lueur.data.size, self.lueur.data.size_y = "RECTANGLE", L * 0.9, H * 0.9
        self.lueur.rotation_euler = (math.pi, 0, 0)
        self.lueur.visible_camera = False

        # --- main droite : paume derrière, doigts qui reviennent sur le bord gauche
        def main(P):
            d = sdf_ellipsoide(P, (0.014, -0.046, -0.0255), (0.043, 0.048, 0.0185))
            d = union(d, sdf_capsule(P, (0.018, -0.075, -0.030), POIGNET_TEL + (0.002, -0.03, -0.004), 0.027, 0.0285), 0.022)
            d = union(d, sdf_capsule(P, (0.036, -0.078, -0.020), (0.0485, -0.040, -0.0035), 0.0195, 0.0145), 0.016)  # base du pouce
            for i, y in enumerate((0.030, 0.0095, -0.011, -0.0305)):
                k = 1 - 0.05 * i
                pts = [(0.016, y - 0.012, -0.027), (-0.026, y - 0.003, -0.0225), (-0.0452, y, -0.0085), (-0.0450, y + 0.0015, 0.0045), (-0.0345, y + 0.003, 0.0102)]
                for a, b, ra, rb in zip(pts, pts[1:], (0.0105, 0.0098, 0.0092, 0.0084), (0.0098, 0.0092, 0.0084, 0.0076)):
                    d = union(d, sdf_capsule(P, a, b, ra * k, rb * k), 0.0045)
            # la main ne traverse pas le téléphone
            ph = sdf_boite(P, (0, 0, 0), (L / 2, H / 2, E / 2), 0.003)
            return np.maximum(d, -ph)

        maille_sdf(f"{nom}.main", main, (-0.064, -0.215, -0.085), (0.078, 0.056, 0.024), 0.0023, peau, r, col)
        # ongles
        ongle = mat("p_ongle", "#E0AE92", rough=0.35)
        for i, y in enumerate((0.030, 0.0095, -0.011, -0.0305)):
            k = 1 - 0.05 * i
            e = ellipsoide(f"{nom}.ongle{i}", (0.0052 * k, 0.0048 * k, 0.0022), ongle, r, col, seg=18, rings=10,
                           loc=(-0.0355, y + 0.003, 0.0102 + 0.0068 * k))
            e.rotation_euler = (0, 0.35, 0)
        # --- pouce en deux segments, articulé
        self.p0 = vide(f"{nom}.pouce0", r, (0.0475, -0.038, 0.0005), col)
        self.p1 = vide(f"{nom}.pouce1", self.p0, (0, 0.036, 0), col)
        tube(f"{nom}.pouce_a", [(0, 0, 0), (0, 0.018, 0), (0, 0.036, 0)], 0.0125, peau, self.p0, col, sub=22, rayons=[0.0140, 0.0125, 0.0118])
        tube(f"{nom}.pouce_b", [(0, 0, 0), (0, 0.010, 0), (0, 0.020, 0), (0, 0.0275, 0)], 0.011, peau, self.p1, col, sub=22,
             rayons=[0.0118, 0.0118, 0.0108, 0.0088])
        e = ellipsoide(f"{nom}.ongle_pouce", (0.0074, 0.0098, 0.0028), ongle, self.p1, col, seg=22, rings=12, loc=(0, 0.0235, 0.0092))
        e.rotation_euler = (-0.14, 0, 0)
        self.pouce(0)

    def pouce(self, u, appui=1.0, ecart=0.0):
        """u = −1 (bas) … 1 (haut) ; appui = 1 posé sur l'écran, 0 levé ; ecart = 1 : pouce rangé sur le côté."""
        lever = (1 - appui) * 0.20
        self.p0.rotation_mode = self.p1.rotation_mode = "XYZ"
        self.p0.rotation_euler = (0.34 + lever, 0.0, 0.62 - 0.20 * u - 0.72 * ecart)
        self.p1.rotation_euler = (-0.30 + lever * 0.3, 0.0, (0.42 - 0.30 * u) * (1 - 0.9 * ecart))

    @staticmethod
    def _contour(L, H, r, n=10):
        pts = []
        for cx, cy, a0 in ((L / 2 - r, H / 2 - r, 0), (-L / 2 + r, H / 2 - r, 90), (-L / 2 + r, -H / 2 + r, 180), (L / 2 - r, -H / 2 + r, 270)):
            for i in range(n + 1):
                a = math.radians(a0 + 90 * i / n)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    def _plaque(self, nom, L, H, r, e, matiere, parent, col, z=0.0, chanfrein=0.0):
        C = self._contour(L, H, r)
        n = len(C)
        couches = [(-e / 2, chanfrein), (-e / 2 + chanfrein, 0), (e / 2 - chanfrein, 0), (e / 2, chanfrein)] if chanfrein else [(-e / 2, 0), (e / 2, 0)]
        V, F = [], []
        for zz, ch in couches:
            kx, ky = (L / 2 - ch) / (L / 2), (H / 2 - ch) / (H / 2)
            V += [(x * kx, y * ky, z + zz) for x, y in C]
        for i in range(len(couches) - 1):
            for j in range(n):
                k = (j + 1) % n
                F.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
        F.append(tuple(reversed(range(n))))
        F.append(tuple((len(couches) - 1) * n + j for j in range(n)))
        o = objet(nom, V, F, matiere, parent, col, lisse=False)
        return o

    def _ecran(self, nom, L, H, r, parent, col):
        C = self._contour(L, H, r)
        V = [(x, y, self.E / 2 + 0.00062) for x, y in C]
        m = bpy.data.materials.new("t_ecran")
        nt = m.node_tree if m.node_tree else None
        if nt is None:
            m.use_nodes = True
            nt = m.node_tree
        nt.nodes.clear()
        self.tex = tx = nt.nodes.new("ShaderNodeTexImage")
        tx.extension = "EXTEND"
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = 1.15
        ajout = nt.nodes.new("ShaderNodeMix")
        ajout.data_type = "RGBA"
        self.voile = ajout  # mélange vers une lumière violette quand la mascotte plonge
        a = next(i for i in ajout.inputs if i.name == "A" and i.type == "RGBA")
        b = next(i for i in ajout.inputs if i.name == "B" and i.type == "RGBA")
        ajout.inputs["Factor"].default_value = 0.0
        b.default_value = (*srgb("#B9A2FF"), 1)
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(uv.outputs[0], tx.inputs[0])
        nt.links.new(tx.outputs["Color"], a)
        nt.links.new(next(q for q in ajout.outputs if q.type == "RGBA"), em.inputs["Color"])
        nt.links.new(em.outputs[0], o.inputs[0])
        self.emission = em
        # « trou » : l'écran devient transparent dans l'image, le montage y glisse l'interface bien nette
        tr = bpy.data.materials.new("t_trou")
        tr.use_nodes = True
        tr.node_tree.nodes.clear()
        ho = tr.node_tree.nodes.new("ShaderNodeHoldout")
        so = tr.node_tree.nodes.new("ShaderNodeOutputMaterial")
        tr.node_tree.links.new(ho.outputs[0], so.inputs[0])
        self.m_ecran, self.m_trou = m, tr
        ob = objet(nom, V, [tuple(range(len(V)))], m, parent, col, lisse=False)
        uvl = ob.data.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.array([(x / L + 0.5, y / H + 0.5) for x, y in C], np.float32).ravel())
        self.taille_ecran = (L, H)
        return ob

    def trou(self, oui):
        self.ecran.data.materials[0] = self.m_trou if oui else self.m_ecran

    def coins(self):
        """Coins de l'écran (haut gauche, haut droite, bas droite, bas gauche) dans le repère du téléphone."""
        L, H = self.taille_ecran
        z = self.E / 2 + 0.00062
        return [Vector((x * L / 2, y * H / 2, z)) for x, y in ((-1, 1), (1, 1), (1, -1), (-1, -1))]

    def image(self, chemin):
        """Change l'image affichée à l'écran."""
        im = self.tex.image
        if im is None:
            im = bpy.data.images.load(str(chemin), check_existing=False)
            im.name = "ecran_telephone"
            self.tex.image = im
        elif im.filepath != str(chemin):
            im.filepath = str(chemin)
            im.reload()
