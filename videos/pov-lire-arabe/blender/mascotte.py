"""Mascotte Nuraq en 3D : modèle PROVISOIRE, construit d'après l'illustration officielle (coach.webp).

Le modèle fait environ 1 unité de haut, regarde vers −Y et se pose avec `Mascotte.pose(...)`.
Pour le remplacer par le vrai modèle 3D : garder les mêmes « vides » (racine, corps, tete, yeux,
bras_g, bras_d, coude_g, coude_d, livre) et y accrocher les nouvelles pièces.
"""

from __future__ import annotations

import math

import bpy
import numpy as np

from commun import (boite, collection, cylindre, ellipsoide, mat, mat_lumiere, objet, revolution, srgb, tore, tube, vide)

TETE = (0.335, 0.30, 0.285)  # rayons du casque
EXPO = 2.25                  # > 2 : casque un peu carré, comme sur l'illustration
OUVERTURE = (0.262, 0.198, 3.1, -0.012)  # demi-largeur, demi-hauteur, puissance, décalage vertical


def _surface(phi, alpha, k=1.0):
    """Point du casque dans la direction (phi = angle depuis l'avant, alpha = tour)."""
    d = np.array([math.sin(phi) * math.cos(alpha), -math.cos(phi), math.sin(phi) * math.sin(alpha)])
    n = (abs(d[0] / TETE[0]) ** EXPO + abs(d[1] / TETE[1]) ** EXPO + abs(d[2] / TETE[2]) ** EXPO) ** (1 / EXPO)
    return d / n * k


def _bord(alpha):
    """Angle phi auquel le bord de la visière coupe le casque."""
    lo, hi = 0.05, 1.5
    a, b, p, dz = OUVERTURE
    for _ in range(40):
        mid = (lo + hi) / 2
        q = _surface(mid, alpha)
        if abs(q[0] / a) ** p + abs((q[2] - dz) / b) ** p < 1:
            lo = mid
        else:
            hi = mid
    return lo


def _sur_visiere(x, z, k=0.975):
    """Projette un point (x, z) vu de face sur la visière."""
    y = -(max(0.0, 1 - abs(x / TETE[0] / k) ** EXPO - abs(z / TETE[2] / k) ** EXPO)) ** (1 / EXPO) * TETE[1] * k
    return (x, y, z)


def _mat_halo():
    nom = "masc_halo"
    if nom in bpy.data.materials:
        return bpy.data.materials[nom]
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "halo"
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*srgb("#9A48FF"), 1)
    em.inputs["Strength"].default_value = 2.2
    mx = nt.nodes.new("ShaderNodeMixShader")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(at.outputs["Fac"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(em.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])
    return m


class Mascotte:
    def __init__(self, nom="Mascotte", livre=True):
        self.col = c = collection(nom)
        blanc = mat("masc_blanc", "#EEE8F8", rough=0.26, coat=0.4, bord="#8B4FF5", bord_force=0.95)
        sombre = mat("masc_sombre", "#2A1B57", rough=0.35, coat=0.3)
        visiere = mat("masc_visiere", "#140830", rough=0.08, coat=1.0)
        lueur = mat_lumiere("masc_lueur", "#EBDCFF", 5.0)
        anneau = mat_lumiere("masc_anneau", "#D8B4FF", 3.0)
        halo = _mat_halo()

        self.racine = vide(f"{nom}.racine", col=c)
        self.corps = vide(f"{nom}.corps", self.racine, col=c)
        self.tete = vide(f"{nom}.tete", self.corps, (0, 0, 0.44), col=c)
        centre = vide(f"{nom}.centre_tete", self.tete, (0, -0.005, 0.245), col=c)

        # --- casque : anneaux partant exactement du bord de la visière
        seg, rings = 96, 30
        al = [2 * math.pi * j / seg for j in range(seg)]
        ph0 = [_bord(a) for a in al]
        V, F = [], []
        for i in range(rings + 1):
            k = (i / rings) ** 1.1
            for a, p0 in zip(al, ph0):
                V.append(_surface(p0 + (math.pi - 1e-3 - p0) * k, a))
        for i in range(rings):
            for j in range(seg):
                a, b = i * seg + j, i * seg + (j + 1) % seg
                F.append((a, a + seg, b + seg, b))
        objet(f"{nom}.casque", V, F, blanc, centre, c)
        bord = [_surface(p, a, 0.995) for p, a in zip(ph0, al)]
        tube(f"{nom}.levre", bord, 0.017, blanc, centre, c, ferme=True)
        tube(f"{nom}.joint", [_surface(p - 0.045, a, 0.985) for p, a in zip(ph0, al)], 0.011, sombre, centre, c, ferme=True)
        # --- visière
        V, F = [], []
        rv = 22
        for i in range(rv + 1):
            for a, p0 in zip(al, ph0):
                V.append(_surface((p0 + 0.06) * max(i / rv, 1e-3), a, 0.965))
        for i in range(rv):
            for j in range(seg):
                a, b = i * seg + j, i * seg + (j + 1) % seg
                F.append((a, a + seg, b + seg, b))
        objet(f"{nom}.visiere", V, F, visiere, centre, c)
        # rainure sur le côté du casque
        rain = []
        for j in range(72):
            a = 2 * math.pi * j / 72
            rain.append(_surface(math.radians(99), a, 1.0))
        tube(f"{nom}.rainure", rain, 0.0065, sombre, centre, c, ferme=True, sub=8)
        # --- oreillettes
        for s, cote in ((-1, "d"), (1, "g")):
            o = vide(f"{nom}.oreille_{cote}", centre, (s * 0.322, 0.035, -0.01), col=c)
            o.rotation_euler = (0, s * math.pi / 2, 0)
            cylindre(f"{nom}.oreille_base_{cote}", 0.118, 0.07, sombre, o, c, biseau=0.02)
            cylindre(f"{nom}.oreille_disque_{cote}", 0.096, 0.03, mat("masc_violet", "#5B3FD6", rough=0.3, coat=0.4), o, c,
                     loc=(0, 0, 0.032), biseau=0.01)
            tore(f"{nom}.oreille_anneau_{cote}", 0.076, 0.0095, anneau, o, c, loc=(0, 0, 0.049))
            cylindre(f"{nom}.oreille_creux_{cote}", 0.066, 0.01, sombre, o, c, loc=(0, 0, 0.045), biseau=0.004)

        # --- yeux : trois jeux (joie, ouverts, fermés) ; le « vide » yeux tourne pour orienter le regard
        self.yeux = vide(f"{nom}.yeux", centre, col=c)
        self.jeux = {"joie": [], "ouvert": [], "ferme": []}
        self.halos = []
        for s in (-1, 1):
            cx, cz = s * 0.116, -0.006
            arc = [_sur_visiere(cx + 0.062 * math.cos(u), cz - 0.024 + 0.06 * math.sin(u), 0.985)
                   for u in np.linspace(math.radians(8), math.radians(172), 17)]
            ray = [0.0095 + 0.0115 * math.sin(math.pi * i / 16) for i in range(17)]
            self.jeux["joie"].append(tube(f"{nom}.oeil_joie_{s}", arc, 0.015, lueur, self.yeux, c, rayons=ray))
            p = _sur_visiere(cx, cz, 0.975)
            e = ellipsoide(f"{nom}.oeil_ouvert_{s}", (0.037, 0.012, 0.055), lueur, self.yeux, c, seg=28, rings=16, loc=p)
            e.rotation_euler = (0, 0, s * 0.33)
            self.jeux["ouvert"].append(e)
            lig = [_sur_visiere(cx + 0.055 * u, cz - 0.004, 0.985) for u in np.linspace(-1, 1, 9)]
            self.jeux["ferme"].append(tube(f"{nom}.oeil_ferme_{s}", lig, 0.0085, lueur, self.yeux, c))
            # halo violet sur la visière
            V, F, H = [], [], []
            n, m = 32, 7
            for i in range(m + 1):
                r = i / m
                for j in range(n):
                    a = 2 * math.pi * j / n
                    V.append(_sur_visiere(cx + 0.115 * r * math.cos(a), cz + 0.1 * r * math.sin(a), 0.972))
                    H.append(0.62 * (1 - r) ** 2)
            for i in range(m):
                for j in range(n):
                    a, b = i * n + j, i * n + (j + 1) % n
                    F.append((a, a + n, b + n, b))
            h = objet(f"{nom}.halo_{s}", V, F, halo, self.yeux, c)
            att = h.data.attributes.new("halo", "FLOAT", "POINT")
            att.data.foreach_set("value", np.array(H, np.float32))
            h.visible_shadow = False
            self.halos.append(h)

        # --- cou et corps en goutte
        ellipsoide(f"{nom}.cou", (0.15, 0.135, 0.062), sombre, self.corps, c, loc=(0, 0, 0.432))
        profil = [(0.001, 0.0), (0.03, 0.006), (0.062, 0.03), (0.098, 0.075), (0.132, 0.13), (0.158, 0.19), (0.174, 0.25),
                  (0.178, 0.30), (0.17, 0.345), (0.15, 0.385), (0.118, 0.415), (0.07, 0.43), (0.001, 0.432)]
        z = np.linspace(0, 1, len(profil))
        zz = np.linspace(0, 1, 40)
        pr = [(float(np.interp(u, z, [q[0] for q in profil])), float(np.interp(u, z, [q[1] for q in profil]))) for u in zz]
        corps = revolution(f"{nom}.torse", pr, blanc, self.corps, c, seg=56)
        corps.scale = (1.0, 0.9, 1.0)
        # ceinture sombre sous le cou
        ell = [(0.163 * math.cos(a), 0.147 * math.sin(a), 0.372 - 0.028 * max(0, -math.sin(a))) for a in np.linspace(0, 2 * math.pi, 48, False)]
        tube(f"{nom}.col", ell, 0.014, sombre, self.corps, c, ferme=True)

        # --- bras : épaule → coude → main
        self.bras, self.coude = {}, {}
        for s, cote in ((-1, "d"), (1, "g")):
            ep = vide(f"{nom}.bras_{cote}", self.corps, (s * 0.196, -0.005, 0.345), col=c)
            ellipsoide(f"{nom}.epaule_{cote}", (0.068, 0.066, 0.068), blanc, ep, c, seg=32, rings=18)
            tube(f"{nom}.haut_bras_{cote}", [(0, 0, 0), (0, 0, -0.05), (0, 0, -0.1)], 0.047, blanc, ep, c, sub=24)
            co = vide(f"{nom}.coude_{cote}", ep, (0, 0, -0.118), col=c)
            ellipsoide(f"{nom}.rotule_{cote}", (0.045, 0.045, 0.045), sombre, co, c, seg=24, rings=14)
            av = [(0, 0, -0.02 - 0.115 * u) for u in np.linspace(0, 1, 9)]
            tube(f"{nom}.avant_bras_{cote}", av, 0.05, blanc, co, c, sub=28,
                 rayons=[0.046 + 0.018 * math.sin(math.pi * u * 0.85) for u in np.linspace(0, 1, 9)])
            ellipsoide(f"{nom}.poignet_{cote}", (0.044, 0.044, 0.03), sombre, co, c, seg=24, rings=12, loc=(0, 0, -0.165))
            ellipsoide(f"{nom}.main_{cote}", (0.05, 0.038, 0.055), blanc, co, c, seg=28, rings=18, loc=(0, 0, -0.208))
            ellipsoide(f"{nom}.pouce_{cote}", (0.019, 0.019, 0.034), blanc, co, c, seg=18, rings=12, loc=(-s * 0.042, -0.018, -0.196)).rotation_euler = (0, s * 0.6, 0)
            self.bras[cote], self.coude[cote] = ep, co

        # --- livre : ouvert, couverture vers l'extérieur, emblème en arches
        self.livre = vide(f"{nom}.livre", self.corps, (0, -0.30, 0.26), col=c)
        self.plats = {}
        if livre:
            couv = mat("masc_couverture", "#24124F", rough=0.38, coat=0.25)
            pages = mat("masc_pages", "#F1E3F4", rough=0.7)
            L, H = 0.215, 0.27
            for s, cote in ((-1, "d"), (1, "g")):
                pl = vide(f"{nom}.plat_{cote}", self.livre, col=c)
                boite(f"{nom}.couv_{cote}", (L, 0.014, H), couv, pl, c, loc=(s * (L / 2 + 0.008), 0, 0), biseau=0.006)
                # pages légèrement bombées, côté lecteur (+Y)
                V, F = [], []
                nx = 10
                for i in range(nx + 1):
                    u = i / nx
                    ep = 0.012 + 0.022 * math.sin(math.pi * min(1, u * 1.15 + 0.12)) * (1 - 0.35 * u)
                    for y, zq in ((0.006, -H / 2 + 0.012), (0.006 + ep, -H / 2 + 0.012), (0.006 + ep, H / 2 - 0.012), (0.006, H / 2 - 0.012)):
                        V.append((s * (0.004 + u * (L - 0.012)), y, zq))
                for i in range(nx):
                    for j in range(4):
                        a, b = i * 4 + j, i * 4 + (j + 1) % 4
                        f = (a, b, b + 4, a + 4)
                        F.append(f if s > 0 else tuple(reversed(f)))
                F += [(3, 2, 1, 0), tuple(nx * 4 + j for j in range(4))]
                objet(f"{nom}.pages_{cote}", V, F, pages, pl, c, lisse=False)
                self.plats[cote] = pl
            tube(f"{nom}.dos", [(0, -0.004, -H / 2), (0, -0.004, H / 2)], 0.014, couv, self.livre, c)
            # emblème : deux arches, sur le plat vu à gauche par la caméra
            emb = mat_lumiere("masc_embleme", "#D9C6FF", 1.6)
            for r, larg, haut in ((0.0068, 0.056, 0.082), (0.0062, 0.028, 0.044)):
                pts = [(-larg, -0.045), (-larg, 0.012 + (haut - 0.05) * 0.2), (-larg * 0.62, haut * 0.62), (0, haut)]
                pts += [(-x, z) for x, z in reversed(pts[:-1])]
                tube(f"{nom}.arche_{haut}", [(-L / 2 - 0.008 + x, -0.008, z * 0.95 - 0.012) for x, z in pts], r, emb, self.plats["d"], c, sub=8)
        self.pose()

    # ------------------------------------------------------------------ animation
    def pose(self, loc=(0, 0, 0), rot=(0, 0, 0), taille=1.0, etire=1.0, tete=(0, 0, 0), yeux="joie", regard=(0, 0),
             ouverture=1.0, bras_d=(0, 0, 0), bras_g=(0, 0, 0), coude_d=0.0, coude_g=0.0, livre=None, livre_rot=(0, 0, 0),
             livre_ouvert=0.75, livre_taille=1.0, penche=0.0):
        """Tout est en radians. bras_* = rotation de l'épaule ; coude_* = flexion vers l'avant.

        etire > 1 allonge la mascotte (saut), < 1 l'écrase (appui), à volume constant.
        livre = position du livre, ou None pour le ranger.
        """
        r = self.racine
        r.location, r.rotation_euler, r.scale = loc, rot, (taille,) * 3
        q = 1 / math.sqrt(max(etire, 0.05))
        self.corps.scale = (q, q, etire)
        self.corps.rotation_euler = (penche, 0, 0)
        self.tete.rotation_euler = tete
        self.yeux.rotation_euler = (regard[1], 0, regard[0])
        for nom, objs in self.jeux.items():
            for o in objs:
                o.hide_render = o.hide_viewport = nom != yeux
                if nom == "ouvert":
                    o.scale = (1, 1, max(0.06, ouverture))
        for cote, rb, fl in (("d", bras_d, coude_d), ("g", bras_g, coude_g)):
            self.bras[cote].rotation_euler = rb
            self.coude[cote].rotation_euler = (-fl, 0, 0)
        visible = livre is not None
        for o in self.livre.children_recursive:
            o.hide_render = o.hide_viewport = not visible
        if visible:
            self.livre.location, self.livre.rotation_euler, self.livre.scale = livre, livre_rot, (livre_taille,) * 3
            for s, cote in ((-1, "d"), (1, "g")):
                if cote in self.plats:
                    self.plats[cote].rotation_euler = (0, 0, s * livre_ouvert)

    def lecture(self, t=0.0, **k):
        """Pose « lit son livre », proche de l'illustration officielle."""
        b = 0.015 * math.sin(t * 2.2)
        base = dict(tete=(0.16 + b, 0.0, 0.10), yeux="joie", bras_d=(-0.42, 0.0, -0.16), bras_g=(-0.42, 0.0, 0.16),
                    coude_d=0.95, coude_g=0.95, livre=(0.0, -0.345, 0.215), livre_rot=(0.20, 0.0, 0.0), livre_ouvert=0.42)
        base.update(k)
        self.pose(**base)
