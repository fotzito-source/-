"""Parties 3D de la cinématique, rendues sur fond transparent :

- plan « 5-lettres » (16 → 22,5 s) : les quatre lettres, la mascotte qui saute de l'une à l'autre, puis le mot ;
- petites boucles de la mascotte (`BOUCLES`), posées ensuite sur les écrans de l'app par le montage.
"""

from __future__ import annotations

import math

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from commun import (FPS, SCENARIO, boite_contours, camera, clamp, collection, cylindre, ease_in, ease_io, ease_out, formes_arabes, keys,
                    lerp, lettre_3d, lumiere, mat, mat_lumiere, ramp, scene_vide, smooth, soude, spring, srgb, tore, vide, vise)
from mascotte import Mascotte

TAU = 2 * math.pi
S = 1.25                                   # taille d'une lettre (1 em = 1,25 unité)
NOMS = ("kaf", "ta", "alif", "ba")
TEMPS = (17.5, 18.0, 18.5, 19.0)           # la mascotte se pose sur chaque lettre (un temps à 120 BPM)
CHUTES = (16.42, 16.67, 16.92, 17.17)      # arrivée de chaque lettre sur son socle
ESCALIER = [(1.62, 1.50), (0.54, 0.50), (-0.54, -0.50), (-1.62, -1.50)]   # (x, z) des socles, de droite à gauche
RANGEE = [(1.66, 0.0), (0.58, 0.0), (-0.36, 0.0), (-1.32, 0.0)]
# hauteur à laquelle la mascotte se pose sur chaque lettre (au-dessus du socle, en unités)
DESSUS = (1.02, 0.80, 0.98, 0.50)
LARGEUR_CAM = 20.25 / 60                   # largeur vue par unité de distance, focale 60

# boucles de la mascotte : nombre d'images
BOUCLES = {"m-saute": 15, "m-explique": 30, "m-ecoute": 30, "m-joie": 15, "m-salut": 30}


def _matiere_lettre(nom):
    """Ivoire brillant, liseré violet ; l'émission permet d'illuminer la lettre active."""
    m = mat(nom, "#F4F0FB", rough=0.22, coat=0.6, bord="#7A45F0", bord_force=0.95, emission="#A98BFF", force=0.0)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    return m, b.inputs["Emission Strength"]


class Studio:
    def __init__(self, lettres=True):
        self.sc = scene_vide()
        self.cam = camera(focale=60)
        self.sc.camera = self.cam
        w = bpy.data.worlds.new("Studio")
        self.sc.world = w
        if w.node_tree is None:
            w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value, bg.inputs[1].default_value = (*srgb("#8C78E8"), 1), 0.42
        self.lum = vide("lumieres")
        lumiere("cle", "AREA", (2.2, -4.5, 3.4), (0, 0, 0.3), 330, "#FFF3E6", 2.0, parent=self.lum)
        lumiere("bouche", "AREA", (-3.6, -3.2, 0.6), (0, 0, 0.2), 120, "#B9A2FF", 2.6, parent=self.lum)
        lumiere("contre", "AREA", (-1.0, 3.4, 3.2), (0, 0, 0.4), 330, "#7A4DFF", 2.6, parent=self.lum)
        for o in self.lum.children:
            o.visible_camera = False
            o.visible_glossy = o.name.startswith("contre")    # sinon la clé fait des carrés blancs dans la visière
        self.m = Mascotte()
        self.points = {}
        if lettres:
            self._lettres()

    # ------------------------------------------------------------------ construction
    def _lettres(self):
        c = collection("Lettres")
        socle = mat("s_socle", "#5B3FD6", rough=0.35, coat=0.4, bord="#B9A2FF", bord_force=0.5)
        self.lettres, self.socles = [], []
        for i, (ch, nom) in enumerate(zip(SCENARIO["mot"]["lettres"], NOMS)):
            g, _ = formes_arabes(ch)
            cont = [[(x + q["x"], y + q["y"]) for x, y in k] for q in g for k in q["contours"]]
            x0, y0, x1, y1 = boite_contours(cont)
            cont = [[(x - (x0 + x1) / 2, y - y0) for x, y in k] for k in cont]
            m, em = _matiere_lettre(f"s_lettre_{nom}")
            o = vide(f"lettre.{nom}", None, (0, 0, 0), c)
            lettre_3d(f"lettre.{nom}.forme", cont, m, 0.20, 0.022, o, c, S)
            self.lettres.append((o, em, (y1 - y0) * S))
            p = vide(f"socle.{nom}", None, (0, 0, 0), c)
            cylindre(f"socle.{nom}.disque", 0.47, 0.11, socle, p, c, (0, 0, -0.055), biseau=0.035, seg=72)
            a = mat_lumiere(f"s_anneau_{nom}", "#C9B8FF", 2.5)
            tore(f"socle.{nom}.anneau", 0.455, 0.014, a, p, c, (0, 0, -0.004), seg=72)
            self.socles.append((p, next(n for n in a.node_tree.nodes if n.type == "EMISSION").inputs["Strength"]))
        # le mot : lettres liées, soudées en une seule forme, et ses deux voyelles brèves
        g, larg = formes_arabes(SCENARIO["mot"]["arabe"])
        corps, signes = [], []
        for q in g:
            k = [[(x + q["x"] - larg / 2, y + q["y"]) for x, y in c_] for c_ in q["contours"]]
            (signes if q["nom"] in ("uni064E", "uni0650") else corps).append((q["nom"], k))
        m, self.em_mot = _matiere_lettre("s_mot")
        self.mot = vide("mot", None, (0, 0, 0), c)
        lettre_3d("mot.forme", soude([k for _, ks in corps for k in ks]), m, 0.20, 0.022, self.mot, c, S)
        self.signes = {}
        for nom, k in signes:
            m2, e2 = _matiere_lettre(f"s_signe_{nom}")
            o = vide(f"signe.{nom}", self.mot, (0, 0, 0), c)
            x0, y0, x1, y1 = boite_contours(k)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            lettre_3d(f"signe.{nom}.forme", [[(x - cx, y - cy) for x, y in q] for q in k], m2, 0.20, 0.022, o, c, S)
            self.signes[nom] = (o, Vector((cx * S, 0, cy * S)), e2)
        ba = next(q for q in g if q["cluster"] == 5)
        self.x_ba = (ba["x"] + 0.46 - larg / 2) * S  # centre du bâ’ dans le mot : la mascotte s'y tient
        self.demi_mot = larg * S / 2

    def _montre(self, o, oui):
        for q in [o, *o.children_recursive]:
            if q.type != "EMPTY":
                q.hide_render = q.hide_viewport = not oui

    def _cadre(self, cx, cz, largeur, tangage=0.06):
        d = largeur / LARGEUR_CAM
        self.cam.data.lens = 60
        self.cam.location = (cx, -d * math.cos(tangage), cz + d * math.sin(tangage))
        vise(self.cam, (cx, 0, cz))

    def _projette(self, nom, p):
        v = world_to_camera_view(self.sc, self.cam, Vector(p))
        self.points[nom] = [round(v.x, 5), round(1 - v.y, 5), round(v.z, 3)]

    # ------------------------------------------------------------------ plan des lettres
    def regle(self, plan, t):
        self.points = {}
        if plan == "5-lettres":
            self._plan_lettres(t)
        else:
            self._boucle(plan, t)
        bpy.context.view_layer.update()
        if plan == "5-lettres":
            for i, n in enumerate(NOMS):
                self._projette(n, self.lettres[i][0].matrix_world.translation + Vector((0, 0, self.lettres[i][2] * 0.45)))
                self._projette("socle_" + n, self.socles[i][0].matrix_world.translation)
            self._projette("mot", (0, 0, self.mot.location.z + 0.30 * S))
        self._projette("masc", self.m.racine.matrix_world @ Vector((0, 0, 0.5)))
        return self.points

    def _plan_lettres(self, t):
        plat = ease_io(ramp(t, 19.42, 20.15))                                # l'escalier devient une rangée
        P = [(lerp(a[0], b[0], plat), lerp(a[1], b[1], plat)) for a, b in zip(ESCALIER, RANGEE)]
        joint = ease_in(ramp(t, 20.58, 21.0), 2.4)                            # les lettres se rejoignent
        leve = smooth(ramp(t, 20.18, 20.55))
        fini = t >= 21.0
        cible = [0.64, 0.50, 0.26, -0.50]                                     # où chaque lettre se trouve dans le mot
        for i, (o, em, haut) in enumerate(self.lettres):
            x, z = P[i]
            chute = CHUTES[i]
            d = t - chute
            vis = d > -0.42 and not fini
            self._montre(o, vis)
            if vis:
                zc = z + 0.10
                sq = 1.0
                if d < 0:
                    zc += 7.5 * (d / 0.42) ** 2
                else:
                    zc += 0.30 * abs(math.sin(math.pi * min(d, 0.40) / 0.40)) * (d < 0.40) * 0.55
                    sq = 1 - 0.20 * math.exp(-9 * d) * math.cos(TAU * 2.6 * d)
                # appui de la mascotte
                a = t - TEMPS[i]
                act = 0.0
                if a > 0:
                    sq *= 1 - 0.17 * math.exp(-8 * a) * math.cos(TAU * 2.8 * a)
                    act = math.exp(-2.6 * max(0, a - 0.38)) * smooth(ramp(a, 0, 0.06))
                zc += 0.16 * leve + 0.02 * math.sin(TAU * 0.5 * t + i)
                q = 1 / math.sqrt(sq)
                k = 1 - 0.35 * joint
                o.location = (lerp(x, cible[i] * S, joint), 0, lerp(zc, 0.42, joint))
                o.scale = (q * k, q * k, sq * k)
                o.rotation_euler = (0, 0, (0.10 if d >= 0 else 0.10 - 2.2 * d) * (1 - joint))
                em.default_value = 1.1 * act + 1.5 * joint ** 3 + 0.30 * leve
            p, an = self.socles[i]
            ps = spring(t - (chute - 0.42), 1.6, 8) * (1 - ease_in(ramp(t, 20.15 + 0.04 * i, 20.42 + 0.04 * i)))
            self._montre(p, ps > 0.01)
            a = t - TEMPS[i]
            tasse = 0.05 * math.exp(-10 * max(0, d)) * (d > 0) + (0.07 * math.exp(-9 * a) if a > 0 else 0)
            p.location, p.scale = (x, 0, z - tasse), (max(ps, 0.01),) * 3
            an.default_value = 2.0 + (9.0 * math.exp(-3.2 * a) if a > 0 else 0) + 3.0 * math.exp(-6 * max(0, d)) * (d > 0)
        # le mot
        self._montre(self.mot, fini)
        b = t - 21.0
        if fini:
            e = 1 + 0.16 * math.exp(-6.5 * b) * math.cos(TAU * 2.0 * b)
            self.mot.scale = (e, e, e)
            self.mot.location = (0, 0, 0.26 + 0.025 * math.sin(TAU * 0.4 * b))
            self.mot.rotation_euler = (0, 0, 0.13 * math.sin(TAU * 0.28 * b))
            self.em_mot.default_value = 1.6 * math.exp(-4.5 * b)
            for nom, depart, t0 in (("uni064E", 2.2, 0.07), ("uni0650", -2.0, 0.17)):
                o, loc, e2 = self.signes[nom]
                k = ease_out(ramp(b, t0, t0 + 0.20), 3)
                self._montre(o, b > t0)
                r = b - t0 - 0.20
                o.location = loc + Vector((0, 0, depart * (1 - k) + (0.05 * math.exp(-8 * r) * math.sin(TAU * 3 * r) if r > 0 else 0)))
                e2.default_value = 2.2 * math.exp(-2.2 * max(0, b - t0))
        self._mascotte_lettres(t, P, joint, leve)
        # caméra
        suivi = [(P[i][0], P[i][1] + 0.92) for i in range(4)]
        large0 = (0.0, 0.62, 5.0)
        if t < 17.5:
            k = ease_io(ramp(t, 17.16, 17.52))
            cx, cz, la = (lerp(a, b_, k) for a, b_ in zip(large0, (*suivi[0], 2.55)))
        elif t < 19.45:
            i = min(3, int((t - 17.5) / 0.5))
            k = ease_io(ramp(t, 17.5 + 0.5 * i + 0.22, 17.5 + 0.5 * (i + 1)))
            j = min(3, i + 1)
            cx, cz, la = lerp(suivi[i][0], suivi[j][0], k), lerp(suivi[i][1], suivi[j][1], k), 2.55 + 0.16 * math.sin(math.pi * k)
        else:
            k = ease_io(ramp(t, 19.45, 20.2))
            a0 = (ESCALIER[3][0], ESCALIER[3][1] + 0.92, 2.55)
            cx, cz, la = (lerp(a, b_, k) for a, b_ in zip(a0, (0.12, 0.62, 4.75)))
            k = ease_io(ramp(t, 20.5, 21.02))
            cx, cz, la = lerp(cx, 0.05, k), lerp(cz, 0.44, k), lerp(la, 3.15, k)
            la *= 1 - 0.05 * smooth(ramp(t, 21.0, 22.6)) + 0.05 * math.exp(-9 * max(0, b)) * (b > 0)
        self._cadre(cx, cz, la)
        self.lum.location = (cx, 0, cz - 0.3)

    def _mascotte_lettres(self, t, P, joint, leve):
        """Elle arrive en vol, puis saute de lettre en lettre et finit installée sur le bâ’."""
        T = 0.92                                                             # taille
        base = dict(yeux="joie", bras_d=(-0.15, 0.35, 0), bras_g=(-0.15, -0.35, 0), coude_d=0.35, coude_g=0.35)
        pts = [(P[i][0], P[i][1] + DESSUS[i] + 0.10) for i in range(4)]
        if t < TEMPS[0]:                                                     # entrée en arc, depuis la gauche
            u = ramp(t, 16.55, TEMPS[0])
            if u <= 0:
                self.m.pose(loc=(0, 0, -99))
                return
            e = lerp(u, smooth(u), 0.5)
            x = lerp(-3.3, pts[0][0], e)
            z = lerp(0.4, pts[0][1], e) + 1.15 * math.sin(math.pi * e)
            v = math.sin(math.pi * u)
            self.m.pose(loc=(x, 0, z), rot=(0, 0.35 * (1 - u) * 1.2, 0.5 * (1 - u)), taille=T, etire=1 + 0.10 * v,
                        **{**base, "bras_d": (0, lerp(0.35, 2.3, v), 0), "bras_g": (0, -lerp(0.35, 2.3, v), 0)})
            return
        i = min(3, int((t - TEMPS[0]) / 0.5))
        a = t - TEMPS[i]
        x, z = pts[i]
        ec = 1 - 0.24 * math.exp(-10 * a) * math.cos(TAU * 2.4 * a)
        rot = (0, 0, 0.12)
        k = dict(base)
        k["tete"] = (0.10 * math.exp(-6 * a), 0, 0)
        if i < 3:
            s = ramp(a, 0.17, 0.5)
            pre = smooth(ramp(a, 0.08, 0.17)) * (1 - ramp(a, 0.17, 0.21))
            ec *= 1 - 0.16 * pre
            if s > 0:
                xn, zn = pts[i + 1]
                x, z = lerp(x, xn, s), lerp(z, zn, s) + 4 * 0.62 * s * (1 - s)
                v = math.sin(math.pi * s)
                ec = 1 + 0.16 * v
                rot = (0, -0.26 * math.sin(TAU * s) - 0.10 * v, 0.12 + TAU * smooth(s) * (1 if i == 1 else 0))  # une vrille au milieu
                k["bras_d"], k["bras_g"] = (0, lerp(0.35, 2.4, v), 0), (0, -lerp(0.35, 2.4, v), 0)
            self.m.pose(loc=(x, 0, z), rot=rot, taille=T, etire=ec, **k)
            return
        # installée sur le bâ’
        b = t - 21.0
        vx, vz = x, z + 0.16 * leve + 0.02 * math.sin(TAU * 0.5 * t + 3)
        fx, fz = self.x_ba, 0.26 + 0.17 * S
        x, z = lerp(vx, fx, joint), lerp(vz, fz, joint) + 0.30 * math.sin(math.pi * joint)
        joie = smooth(ramp(t, 19.5, 19.75)) * (1 - smooth(ramp(t, 20.3, 20.5)))
        g = math.sin(TAU * 2.0 * (t - 19.5))
        k["bras_d"] = (-0.3 * joie, 0.35 + joie * (1.5 + 0.35 * g), 0)
        k["bras_g"] = (-0.3 * joie, -0.35 - joie * (1.5 - 0.35 * g), 0)
        k["tete"] = (0.10 * math.exp(-6 * a), 0.10 * g * joie, 0)
        if b > 0:
            z += 0.025 * math.sin(TAU * 0.4 * b) + 0.22 * math.exp(-5 * b) * abs(math.sin(TAU * 1.3 * b))
            ec = 1 - 0.14 * math.exp(-7 * b) * math.cos(TAU * 2.2 * b)
            o = smooth(ramp(b, 0.42, 0.62))                                   # elle ouvre son livre (« livre »)
            if o > 0:
                k.update(livre=(0, -0.37, 0.235), livre_rot=(0.10, 0, 0), livre_ouvert=lerp(1.35, 0.36, smooth(ramp(b, 0.48, 0.80))),
                         livre_taille=max(0.02, spring(b - 0.42, 1.8, 8)))
                k["bras_d"] = tuple(lerp(p, q, o) for p, q in zip(k["bras_d"], (-0.55, 0.0, -0.20)))
                k["bras_g"] = tuple(lerp(p, q, o) for p, q in zip(k["bras_g"], (-0.55, 0.0, 0.20)))
                k["coude_d"] = k["coude_g"] = lerp(0.35, 0.95, o)
            k["tete"] = (0.03 * math.sin(TAU * 0.8 * b), 0.07 * math.sin(TAU * 0.4 * b), 0)
        self.m.pose(loc=(x, -0.02, z), rot=(0, 0, 0.12), taille=T * lerp(1, 0.90, joint), etire=ec, **k)

    # ------------------------------------------------------------------ boucles de la mascotte
    def _boucle(self, nom, i):
        """i = numéro d'image dans la boucle (la dernière rejoint la première)."""
        n = BOUCLES[nom]
        u = (i % n) / n
        s, c = math.sin(TAU * u), math.cos(TAU * u)
        self._cadre(0.0, 0.60, 1.55 * 9 / 16 * 1.25, 0.03)
        if nom == "m-saute":                                                  # un saut par temps
            h = 4 * u * (1 - u)
            ec = 1 + 0.12 * math.sin(math.pi * u) - 0.22 * max(math.exp(-16 * u), math.exp(-16 * (1 - u)))
            self.m.pose(loc=(0, 0, 0.30 * h), rot=(0, 0, -0.28), etire=ec, yeux="joie", tete=(-0.05 * h, 0, 0),
                        bras_d=(0, 0.35 + 1.9 * h, 0), bras_g=(0, -0.35 - 1.9 * h, 0), coude_d=0.35, coude_g=0.35)
        elif nom == "m-explique":                                             # elle montre ce qui se passe au-dessus d'elle
            self.m.pose(loc=(0, 0, 0.02 * s), rot=(0, 0, -0.22), yeux="joie", tete=(-0.16 + 0.05 * math.sin(2 * TAU * u), 0.08 * s, 0.05),
                        bras_d=(0, 2.35 + 0.14 * math.sin(2 * TAU * u), 0), coude_d=0.30, bras_g=(-0.55, -0.45 + 0.05 * s, 0), coude_g=0.9)
        elif nom == "m-ecoute":                                               # main à l'oreille
            cl = 1.0 if not 0.70 < u < 0.82 else abs(2 * (u - 0.70) / 0.12 - 1) ** 1.5
            self.m.pose(loc=(0, 0, 0.012 * s), rot=(0, 0, -0.06), yeux="ouvert", ouverture=cl, regard=(0.05, 0.02), tete=(0.02, -0.13 + 0.03 * s, 0.02),
                        bras_d=(-0.62, 2.72 + 0.03 * s, -0.20), coude_d=0.34, bras_g=(-0.25, -0.30, 0), coude_g=0.55)
        elif nom == "m-joie":                                                 # les bras en l'air
            h = 4 * u * (1 - u)
            ec = 1 + 0.12 * math.sin(math.pi * u) - 0.20 * max(math.exp(-16 * u), math.exp(-16 * (1 - u)))
            self.m.pose(loc=(0, 0, 0.30 * h), rot=(0, 0, 0.10), etire=ec, yeux="joie", tete=(-0.10, 0, 0),
                        bras_d=(0, 2.45 + 0.25 * c, 0), bras_g=(0, -2.45 - 0.25 * c, 0), coude_d=0.20, coude_g=0.20)
        elif nom == "m-salut":
            o = math.sin(2 * TAU * u)
            self.m.pose(loc=(0, 0, 0.02 * s), rot=(0, 0, 0.05), yeux="joie", tete=(-0.05, 0.06 * s, 0), bras_d=(0, 2.50 + 0.28 * o, 0), coude_d=0.35,
                        bras_g=(-0.25, -0.40, 0), coude_g=0.7)
