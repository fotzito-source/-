"""Jeu d'acteurs et cadres des plans 3D.

`Tournage.regle(plan, t)` place tout (personnage, mascotte, lumières, caméra) pour l'instant t,
en secondes dans le montage. Aucune image clé : chaque image se calcule seule, dans n'importe quel ordre.
"""

from __future__ import annotations

import math
import wave

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

from chambre import CHAISE, CHAISE_ROT, PC_H, PC_ROT, Chambre
from commun import (FPS, PROJET, SCENARIO, camera, clamp, ease_in, ease_io, ease_out, keys, lerp, ramp, scene_vide, smooth, spring, srgb, vise)
from mascotte import Mascotte
from personnage import TEL_REPOS, Personnage, camera_subjective

DUREE = SCENARIO["duree"]
PLANS = {p["id"]: p for p in SCENARIO["plans"]}
VOIX = {v["id"]: v for v in SCENARIO["voix"]}
TAU = 2 * math.pi

# --- cadres (position, point visé, focale) ; capteur vertical de 36 mm
TREPIED = (-0.05, -2.90, 1.28)
CADRE_A = ((-0.04, 0.10, 1.00), 40.0)   # large fixe : personnage, bureau, téléphone, PC
CADRE_A2 = ((0.00, 0.10, 1.06), 53.0)   # même trépied, plus serré (soupir)
CADRE_SAUT = ((-0.075, 0.15, 1.07), 48.0)
CADRE_C = ((-0.365, 0.55, 1.00), 88.0)   # zoom sur l'écran du PC
# la mascotte une fois sortie de l'écran (repère du PC) et sa taille
DEHORS = (0.0, -0.235, -0.215)
TAILLE_DEHORS = 0.405
# le téléphone tenu un peu plus bas pour les plans subjectifs
TEL_SUBJ = (np.array((-0.045, -0.285, 0.965)), np.array((0.05, 0.80, 0.60)))


# ------------------------------------------------------------------ voix → mouvements
_env: dict = {}


def enveloppe(ident):
    """Volume de la réplique, image par image (0 … 1)."""
    if ident not in _env:
        with wave.open(str(PROJET / "voix" / f"{ident}.wav")) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
            sr = w.getframerate()
        pas = sr / FPS
        r = np.array([np.sqrt(np.mean(a[int(i * pas):int((i + 1) * pas)] ** 2)) for i in range(int(len(a) / pas))])
        r = np.convolve(r, [0.25, 0.5, 0.25], "same")
        _env[ident] = np.clip(r / (np.percentile(r, 92) + 1e-9), 0, 1)
    return _env[ident]


def parle(t, *ids):
    """Volume (0 … 1) de la première réplique active à l'instant t."""
    for i in ids:
        e, d = enveloppe(i), VOIX[i]["debut"]
        x = (t - d) * FPS
        if 0 <= x < len(e) - 1:
            k = int(x)
            return float(lerp(e[k], e[k + 1], x - k))
    return 0.0


def cligne(t, *instants, duree=0.16):
    """1 = œil normal, 0 = fermé ; clignements aux instants donnés."""
    k = 1.0
    for a in instants:
        x = (t - a) / duree
        if 0 < x < 1:
            k = min(k, abs(2 * x - 1) ** 1.5)
    return k


def boucle(t, tours, dephase=0.0):
    """Sinusoïde qui retombe juste à la fin de la vidéo (raccord de boucle)."""
    return math.sin(TAU * (tours * t / DUREE + dephase))


def bruit(t, graine=0, vitesse=1.0):
    """Petit flottement de caméra portée, doux et sans à-coups."""
    t = t * vitesse + graine * 17.3
    return 0.5 * math.sin(1.31 * t + graine) + 0.3 * math.sin(2.17 * t + 1.7 * graine) + 0.2 * math.sin(3.71 * t + 0.6 * graine)


def defile(t, coups, duree=0.24):
    """Coups de pouce : rend (position −1 … 1, appui 0 … 1, élan 0 … 1)."""
    u, ap, el = -0.45, 0.35, 0.0
    for a in coups:
        x = t - a
        if -0.16 <= x < 0:                      # le pouce descend se poser
            k = smooth((x + 0.16) / 0.16)
            u, ap = lerp(-0.45, -0.75, k), lerp(0.35, 1.0, k)
        elif 0 <= x < duree:                    # il pousse vers le haut
            k = ease_out(x / duree, 2)
            u, ap, el = lerp(-0.75, 0.95, k), lerp(1.0, 0.7, k), math.sin(math.pi * x / duree)
        elif duree <= x < duree + 0.34:         # il revient
            k = smooth((x - duree) / 0.34)
            u, ap = lerp(0.95, -0.45, k), lerp(0.7, 0.35, k) - 0.35 * math.sin(math.pi * k)
    return u, ap, el


def melange(a, b, k):
    """Passe d'une pose de mascotte à une autre (k de 0 à 1), sans à-coup."""
    if k <= 0:
        return a
    if k >= 1:
        return b
    defaut = dict(rot=0.0, x=0.0, y=0.15, rz=0.0, pitch=0.0, taille=0.265, etire=1.0, penche=0.0, ouverture=1.0, coude_d=0.0, coude_g=0.0,
                  livre_ouvert=0.42, livre_taille=1.0, tete=(0, 0, 0), regard=(0, 0), bras_d=(0, 0, 0), bras_g=(0, 0, 0), livre_rot=(0.2, 0, 0))
    r = {}
    for c in {**a, **b}:
        if c == "yeux":
            r[c] = a.get(c, "joie") if k < 0.5 else b.get(c, "joie")
        elif c == "livre":
            continue
        else:
            u, v = a.get(c, defaut.get(c)), b.get(c, defaut.get(c))
            r[c] = tuple(lerp(x, y, k) for x, y in zip(u, v)) if isinstance(u, tuple) else lerp(u, v, k)
    la, lb = a.get("livre"), b.get("livre")
    if la or lb:                                   # le livre grandit ou se range
        r["livre"] = la or lb
        r["livre_taille"] = max(0.02, lerp(a.get("livre_taille", 1.0) if la else 0.0, b.get("livre_taille", 1.0) if lb else 0.0, k))
    return r


COUPS = (0.34, 1.10, 1.86, 2.52)  # coups de pouce du plan 1 (repris par le son et par le fil affiché)


class Tournage:
    def __init__(self):
        scene_vide()
        self.ch = Chambre()
        self.p = Personnage()
        self.m = Mascotte()
        self.p.racine.location, self.p.racine.rotation_euler = CHAISE, (0, 0, CHAISE_ROT)
        self.cam = camera()
        bpy.context.scene.camera = self.cam
        bpy.context.view_layer.update()
        self.base = self.p.racine.matrix_world.copy()
        self.subjectif = None
        self.points = {}

    # ------------------------------------------------------------------ utilitaires
    def _cadre(self, cible, focale, loc=TREPIED, roulis=0.0):
        self.cam.data.lens = focale
        self.cam.location = loc
        vise(self.cam, cible, roulis)
        self.cam.data.dof.use_dof = False

    def _vue_subjective(self, oui):
        if self.subjectif == oui:
            return
        self.subjectif = oui
        self.p.sans_tete(oui)
        self.p.tel.trou(oui)

    def _anneaux(self, k):
        """Les anneaux des oreillettes s'illuminent quand la mascotte parle."""
        n = bpy.data.materials["masc_anneau"].node_tree.nodes
        next(x for x in n if x.type == "EMISSION").inputs["Strength"].default_value = 3.0 + 7.0 * k

    def _pc(self, x=0.0, y=0.15, z=-PC_H / 2 + 0.022, rz=0.0, taille=0.265, pitch=0.0, **k):
        """Mascotte dans le repère du PC."""
        self.m.pose(loc=self.ch.vers_monde((x, y, z)), rot=(pitch, 0, PC_ROT + rz), taille=taille, **k)

    def _pose_lit(self, t, leve=0.0, rz=0.0):
        """La mascotte lit dans le PC ; leve = 1 : elle relève la tête et écoute."""
        b = boucle(t, 15)
        base = dict(tete=(lerp(0.16 + 0.015 * b, -0.10, leve), 0.0, lerp(0.10, 0.34, leve)), yeux="joie" if leve < 0.5 else "ouvert",
                    ouverture=cligne(t, 8.1, 8.9), regard=(0.12 * leve, 0.0),
                    bras_d=(-0.42, 0.0, -0.16), bras_g=(-0.42, 0.0, 0.16), coude_d=0.95, coude_g=0.95,
                    livre=(0.0, -0.345, lerp(0.215, 0.16, leve)), livre_rot=(0.20, 0.0, 0.0), livre_ouvert=0.42)
        return dict(z=-PC_H / 2 + 0.022 + 0.0035 * boucle(t, 26), rz=rz, **base)

    def _lit(self, t, **k):
        self._pc(**self._pose_lit(t, **k))

    def _ennui(self, t, coups=()):
        """Affalé, il fait défiler. Sert au début et aux dernières images (raccord de boucle)."""
        u, ap, el = defile(t, coups)
        r = 0.35 + 0.35 * boucle(t, 12)
        c, n = TEL_REPOS
        return dict(tete=(0.035 + 0.02 * boucle(t, 9), 0.03 * boucle(t, 5), 0.05 + 0.02 * boucle(t, 7)), regard=(0.0, -0.05 + 0.05 * u),
                    yeux=0.50, sourcils=(-0.10, 0.12), sourire=-0.25, affaisse=0.75, respire=r,
                    tel=(c + np.array((0, 0, 0.0035 * el)), n + np.array((0, 0, 0.05 * el))), tel_roulis=0.02 * el, pouce=u, pouce_appui=clamp(ap))

    def _projette(self, nom, p):
        """Position à l'image (x, y depuis le haut, entre 0 et 1) et profondeur, pour le montage."""
        v = world_to_camera_view(bpy.context.scene, self.cam, Vector(p))
        self.points[nom] = [round(v.x, 5), round(1 - v.y, 5), round(v.z, 4)]

    # ------------------------------------------------------------------ plans
    def regle(self, plan, t):
        self.points = {}
        self._anneaux(0)
        self.ch.onde(0)
        lu = self.p.tel.lueur.data
        lu.energy, lu.color = 0.10, srgb("#DCD6FF")
        self.ch.l["pc"].data.energy = 5.0
        getattr(self, "plan_" + plan.split("-")[0])(t)
        bpy.context.view_layer.update()
        M = self.base @ self.p.M_tel
        for i, q in enumerate(self.p.tel.coins()):
            self._projette(f"c{i}", M @ q)
        self._projette("tel", M.translation)
        mw = self.m.racine.matrix_world
        self._projette("masc", mw @ Vector((0, 0, 0.5)))
        self._projette("masc_haut", mw @ Vector((0, 0, 0.97)))
        return self.points

    def plan_1(self, t):
        self._vue_subjective(False)
        k = self._ennui(t, COUPS)
        # à la fin du plan, quelque chose l'arrête
        s = smooth(ramp(t, 2.62, 2.95))
        k["yeux"] = lerp(0.50, 0.86, s) * cligne(t, 0.86, 2.30)
        k["sourcils"] = (lerp(-0.10, 0.55, s), lerp(0.12, 0.10, s))
        k["tete"] = tuple(a + b * s for a, b in zip(k["tete"], (0.07, 0, -0.04)))
        self.p.pose(**k)
        self._lit(t)
        self._cadre(CADRE_A[0], lerp(40.0, 41.6, smooth(ramp(t, 0, 3.0))))

    def _camera_tel(self, t, recul, roulis=0.0, vise_xy=(0.002, -0.004), decal=(0.004, -0.028), flotte=1.0):
        """Vue subjective du téléphone, avec un léger flottement de la tête."""
        bpy.context.view_layer.update()
        M = self.base @ self.p.M_tel
        f = 0.0016 * flotte
        camera_subjective(self.cam, M, recul=recul, focale=42, vise_xy=vise_xy,
                          decal=(decal[0] + f * bruit(t, 1, 1.3), decal[1] + f * bruit(t, 2, 1.1)))
        if roulis:
            self.cam.rotation_quaternion = self.cam.rotation_quaternion @ Matrix.Rotation(roulis, 4, "Z").to_quaternion()
        d = self.cam.data.dof
        d.use_dof, d.aperture_fstop, d.focus_distance = True, 7.0, recul

    def plan_2a(self, t):
        self._vue_subjective(True)
        u, ap, _ = defile(t, (3.02,))
        range_ = smooth(ramp(t, 3.34, 3.72))
        hes = math.sin((t - 3.9) * 5.2) * 0.25 * ramp(t, 3.9, 4.2)
        self.p.pose(tel=TEL_SUBJ, tel_roulis=0.010 * bruit(t, 3, 1.5), pouce=lerp(u, -0.55 + hes, range_), pouce_appui=lerp(ap, 0.0, range_),
                    pouce_ecart=0.80 * range_, respire=0.35 + 0.35 * boucle(t, 12), affaisse=0.75)
        self.m.pose(loc=(0, 0, -9))
        # il penche la tête pour déchiffrer, comme si cela pouvait aider
        r = keys(t, (3.9, 0.0), (4.5, 0.055), (4.9, 0.050), (5.45, -0.075), (6.0, -0.085))
        self._camera_tel(t, keys(t, (3.0, 0.292), (6.0, 0.262), ease=lambda x: x), roulis=r)

    def plan_2b(self, t):
        self._vue_subjective(False)
        v = parle(t, "moi-2-soupir")
        # « Aaah… » la tête part en arrière, puis il parle au plafond et retombe
        ar = keys(t, (6.0, 0.0), (6.42, 1.0), (7.9, 0.85), (8.75, 0.10))
        gonfle = keys(t, (6.0, 0.3), (6.30, 1.0), (6.95, -0.4), (7.5, 0.3), (8.6, 0.0))
        vers_pc = smooth(ramp(t, 8.55, 8.95))
        bas = keys(t, (6.0, 0.0), (6.55, 1.0), (9.0, 1.0))
        tel = (lerp(TEL_REPOS[0], np.array((-0.050, -0.270, 0.860)), bas), lerp(TEL_REPOS[1], np.array((0.05, 0.72, 0.70)), bas))
        self.p.pose(tete=(lerp(0.05, -0.37, ar) - 0.03 * v, -0.40 * vers_pc + 0.05 * bruit(t, 5), 0.11 * ar),
                    regard=(-0.20 * vers_pc, lerp(-0.05, 0.06, ar)), yeux=keys(t, (6.0, 0.8), (6.35, 0.24), (6.9, 0.34), (7.3, 0.62), (8.5, 0.55), (8.9, 0.95)) * cligne(t, 7.75),
                    sourcils=(lerp(0.3, 0.75, ar), 0.34), bouche=clamp(0.10 + 0.95 * v), rond=0.35 * v * (0.5 + 0.5 * math.sin(t * 17)), sourire=-0.55,
                    respire=gonfle, affaisse=lerp(0.6, 1.0, bas), tel=tel, pouce=-0.5, pouce_appui=0.2, pouce_ecart=0.3)
        self._lit(t, leve=smooth(ramp(t, 7.20, 7.55)), rz=0.55 * smooth(ramp(t, 7.25, 7.7)))
        self._cadre(CADRE_A2[0], lerp(52.0, 54.5, smooth(ramp(t, 6.0, 9.0))))

    def _sortie(self, t):
        """La mascotte range son livre, salue, traverse la dalle et reste en suspension devant l'écran."""
        v = parle(t, "masc-1-viens")
        self._anneaux(v)
        Z0 = -PC_H / 2 + 0.022
        ecoute = self._pose_lit(t, leve=1.0, rz=lerp(0.55, 0.05, smooth(ramp(t, 9.25, 9.6))))
        k = dict(yeux="joie", tete=(-0.04 - 0.07 * v, 0.0, 0.0), penche=0.0, etire=1.0, pitch=0.0, rz=0.05)
        # salut de la main
        onde = math.sin((t - 9.7) * TAU * 3.1)
        sal = smooth(ramp(t, 9.62, 9.82)) * (1 - smooth(ramp(t, 10.02, 10.16)))
        repos_d, repos_g = (-0.15, 0.16, 0.0), (-0.15, -0.16, 0.0)
        bd = tuple(lerp(a, b, sal) for a, b in zip(repos_d, (0.0, 2.45 + 0.28 * onde, 0.0)))
        bg = repos_g
        cd, cg = lerp(0.30, 0.35, sal), 0.30
        # élan, traversée, arrivée
        app = smooth(ramp(t, 10.02, 10.20)) * (1 - ramp(t, 10.20, 10.26))
        vol = ramp(t, 10.22, 10.56)
        x, z, y = 0.0, Z0, 0.15
        taille = 0.265
        if vol > 0:
            e = ease_out(vol, 2)
            y = lerp(0.15, DEHORS[1], e)
            z = lerp(Z0, DEHORS[2], smooth(vol)) + 0.060 * math.sin(math.pi * vol)
            taille = lerp(0.265, TAILLE_DEHORS, smooth(vol))
            k["etire"] = 1 + 0.20 * math.sin(math.pi * min(1, vol * 1.15)) if vol < 0.87 else 1.0
            leve = math.sin(math.pi * clamp(vol * 0.95))
            bd = tuple(lerp(a, b, leve) for a, b in zip(bd, (0, 1.9, 0)))
            bg = tuple(lerp(a, b, leve) for a, b in zip(bg, (0, -1.9, 0)))
        if app > 0:
            k["etire"] = 1 - 0.20 * app
            k["penche"] = 0.20 * app
            bd = tuple(lerp(a, b, app) for a, b in zip(bd, (0.7, 0.25, 0)))
            bg = tuple(lerp(a, b, app) for a, b in zip(bg, (0.7, -0.25, 0)))
        pose = t - 10.56
        if pose > 0:                                                       # petit rebond, puis elle flotte
            k["etire"] = 1 - 0.13 * math.exp(-7 * pose) * math.sin(TAU * 2.3 * pose)
            z += 0.006 * math.sin(TAU * 0.55 * pose) * smooth(ramp(pose, 0, 0.5))
        # elle se tourne vers lui (« Tu veux apprendre ? »), puis vers nous (« Viens, je te montre ! »)
        lui = smooth(ramp(t, 10.55, 10.80)) * (1 - smooth(ramp(t, 11.48, 11.72)))
        nous = smooth(ramp(t, 11.48, 11.72)) * (1 - smooth(ramp(t, 12.36, 12.58)))
        tel = smooth(ramp(t, 12.36, 12.58))
        k["rz"] = 0.05 + 0.50 * lui - 0.10 * nous + 0.62 * tel
        k["tete"] = (-0.10 * lui - 0.07 * v + 0.05 * tel, 0.0, 0.18 * lui + 0.10 * tel)
        k["penche"] = k["penche"] + 0.10 * lui
        if lui > 0:                                                        # bras ouverts : une question
            bd = tuple(lerp(a, b, lui) for a, b in zip(bd, (-0.75, 0.50 + 0.10 * v, 0)))
            bg = tuple(lerp(a, b, lui) for a, b in zip(bg, (-0.75, -0.50 - 0.10 * v, 0)))
            cd = cg = lerp(0.30, 0.65, lui)
        if nous > 0:                                                       # elle nous fait signe de venir
            g = 0.5 - 0.5 * math.cos(TAU * 2.1 * (t - 11.66))
            bd = tuple(lerp(a, b, nous) for a, b in zip(bd, (-1.35, 0.55, 0.25)))
            bg = tuple(lerp(a, b, nous) for a, b in zip(bg, (-0.30, -0.42, 0)))
            cd = lerp(cd, 0.55 + 1.25 * g, nous)
            cg = lerp(cg, 1.0, nous)
        k.update(bras_d=bd, bras_g=bg, coude_d=cd, coude_g=cg)
        k.update(x=x, y=y, z=z, taille=taille)
        self._pc(**melange(ecoute, k, smooth(ramp(t, 9.55, 9.80))))
        self.ch.onde(ramp(t, 10.30, 11.05))

    def plan_3(self, t):
        self._vue_subjective(False)
        surprise = smooth(ramp(t, 9.0, 9.3))
        self.p.pose(tete=(0.02, -0.40 - 0.08 * surprise, 0.0), regard=(-0.22, 0), yeux=1.0, sourcils=(0.9, 0.1), bouche=0.12, sourire=-0.1,
                    respire=0.4, affaisse=0.7, tel=(np.array((-0.050, -0.270, 0.860)), np.array((0.05, 0.72, 0.70))), pouce=-0.5, pouce_appui=0.2, pouce_ecart=0.3)
        self._sortie(t)
        # panoramique et zoom depuis le même trépied, puis très lente avancée
        u = ease_io(ramp(t, 9.0, 9.95))
        cible = tuple(lerp(a, b, u) for a, b in zip(CADRE_A2[0], CADRE_C[0]))
        f = math.exp(lerp(math.log(54.5), math.log(CADRE_C[1]), u)) * (1 + 0.035 * smooth(ramp(t, 10.0, 12.6)))
        self._cadre(cible, f)
        self._projette("dalle", self.ch.vers_monde((0, 0, -0.02)))

    def plan_4a(self, t):
        self._vue_subjective(False)
        # la mascotte prend son élan et bondit dans le téléphone
        dep = self.ch.vers_monde((0.0, DEHORS[1], DEHORS[2] + 0.006 * math.sin(TAU * 0.55 * (min(t, 13.0) - 10.56))))
        tel0 = (np.array((-0.050, -0.270, 0.905)), np.array((0.05, 0.76, 0.65)))
        flash = ramp(t, 13.86, 13.94) * (1 - 0.55 * smooth(ramp(t, 13.94, 14.1)))
        suit = smooth(ramp(t, 13.10, 13.75))
        v = parle(t, "masc-2-hop")
        recul = smooth(ramp(t, 13.84, 13.98))
        self.p.pose(tete=(lerp(0.02, 0.10, suit) - 0.16 * recul, lerp(-0.48, 0.0, suit), 0.03), regard=(lerp(-0.22, 0.0, suit), -0.03),
                    yeux=lerp(0.95, 1.12, recul), sourcils=(lerp(0.8, 1.15, recul), 0.12), bouche=lerp(0.18, 0.75, recul), rond=0.5 * recul, sourire=0.1,
                    respire=lerp(0.4, 0.9, recul), affaisse=lerp(0.7, 0.2, recul), tel=tel0, pouce=-0.5, pouce_appui=0.2, pouce_ecart=0.8)
        self._anneaux(v)
        but = self.base @ self.p.M_tel @ Vector((0, 0.006, 0.012))
        app = smooth(ramp(t, 12.72, 12.98)) * (1 - ramp(t, 13.00, 13.05))
        vol = ramp(t, 13.02, 13.88)
        rz = PC_ROT + 0.67
        k = dict(yeux="joie", bras_d=(0.2, 0.2, 0), bras_g=(0.2, -0.2, 0), coude_d=0.3, coude_g=0.3, tete=(0.05, 0, 0.10))
        if vol <= 0:
            k.update(bras_d=(0.2 + 0.7 * app, 0.25, 0), bras_g=(0.2 + 0.7 * app, -0.25, 0))
            self.m.pose(loc=dep + Vector((0, 0, -0.030 * app)), rot=(0, 0, rz), taille=TAILLE_DEHORS, etire=1 - 0.26 * app, penche=0.24 * app, **k)
        elif vol < 1:
            u = vol + 0.055 * math.sin(TAU * vol)                            # légère suspension au sommet
            p = dep.lerp(but, u)
            p.z += 4 * 0.255 * u * (1 - u)
            h = smooth(ramp(t, 13.0, 13.14))                                # les bras se lancent vers le haut
            k.update(bras_d=(lerp(0.9, 0, h), lerp(0.25, 2.75, h), 0), bras_g=(lerp(0.9, 0, h), lerp(-0.25, -2.75, h), 0),
                     coude_d=lerp(0.3, 0.1, h), coude_g=lerp(0.3, 0.1, h), tete=(lerp(0.05, 0, h), 0, lerp(0.10, 0, h)))
            taille = TAILLE_DEHORS * (1 - smooth(ramp(vol, 0.30, 1.0))) + 0.050 * smooth(ramp(vol, 0.30, 1.0))
            pitch = keys(vol, (0.0, 0.25), (0.35, 0.55), (0.62, 1.55), (0.85, 2.55), (1.0, 2.75))
            self.m.pose(loc=p - Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(pitch, 3, "X") @ Vector((0, 0, 0.5 * taille)) + Vector((0, 0, 0.5 * TAILLE_DEHORS * (1 - u))),
                        rot=(pitch, 0, rz), taille=taille, etire=1 + 0.22 * math.sin(math.pi * clamp(vol * 1.1)), **k)
        else:
            self.m.pose(loc=(0, 0, -9))
        lu = self.p.tel.lueur.data
        lu.energy = 0.10 + 1.9 * flash
        lu.color = tuple(lerp(a, b, flash) for a, b in zip(srgb("#DCD6FF"), srgb("#A583FF")))
        self._cadre(CADRE_SAUT[0], lerp(48.0, 50.0, smooth(ramp(t, 12.6, 14.1))))

    def plan_4b(self, t):
        self._vue_subjective(True)
        entre = ramp(t, 14.44, 14.52)
        self.p.pose(tel=TEL_SUBJ, tel_roulis=0.010 * bruit(t, 3, 1.5) + 0.05 * math.exp(-7 * max(0, t - 14.5)) * math.sin(30 * max(0, t - 14.5)) * (t > 14.5),
                    pouce=-0.5, pouce_appui=0.0, pouce_ecart=lerp(0.9, 1.25, smooth(ramp(t, 14.5, 15.3))), respire=0.5, affaisse=0.4)
        M = self.base @ self.p.M_tel
        # plongeon : elle arrive du haut à gauche, bascule et passe à travers l'écran
        u = ramp(t, 14.06, 14.60)
        if u < 1:
            pos = keys(u, (0.0, (-0.060, 0.098, 0.105)), (0.42, (-0.014, 0.060, 0.085)), (0.80, (0.0, 0.006, 0.012)), (1.0, (0.0, 0.002, -0.070)), ease=lambda x: x)
            inc = keys(u, (0.0, 0.1), (0.45, 0.75), (0.80, 1.45), (1.0, 1.52))
            R = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))                   # debout face à nous, dans le repère du téléphone
            R = M.to_3x3() @ (R @ Matrix.Rotation(inc, 3, "X"))
            taille = lerp(0.062, 0.050, u)
            self.m.pose(loc=M @ Vector(pos) - R @ Vector((0, 0, 0.55 * taille)), rot=R.to_euler("XYZ"), taille=taille, etire=1.12, yeux="joie",
                        bras_d=(0, 2.8, 0), bras_g=(0, -2.8, 0), coude_d=0.05, coude_g=0.05)
        else:
            self.m.pose(loc=(0, 0, -9))
        lu = self.p.tel.lueur.data
        lu.energy = lerp(0.14, 0.85, entre) * (1 - 0.35 * smooth(ramp(t, 14.7, 15.4)))
        lu.color = tuple(lerp(a, b, max(0.4, entre)) for a, b in zip(srgb("#DCD6FF"), srgb("#8F6BFF")))
        av = ease_in(ramp(t, 14.62, 16.0), 2.2)
        self._camera_tel(t, lerp(0.285, 0.118, av), vise_xy=(0.002 * (1 - av), -0.004 * (1 - av)), decal=(0.004 * (1 - av), -0.028 * (1 - av)), flotte=1 - av)

    def plan_6a(self, t):
        self._vue_subjective(True)
        av = 1 - ease_out(ramp(t, 36.0, 36.85), 3)
        v = parle(t, "moi-3-relit")
        self.p.pose(tel=TEL_SUBJ, tel_roulis=0.010 * bruit(t, 3, 1.5), pouce=-0.5, pouce_appui=0.0, pouce_ecart=lerp(0.80, 1.25, av), respire=0.5, affaisse=0.3)
        self.m.pose(loc=(0, 0, -9))
        rec = lerp(lerp(0.285, 0.268, smooth(ramp(t, 36.9, 38.8))), 0.118, av)
        self._camera_tel(t, rec - 0.003 * v, vise_xy=(0.002 * (1 - av), -0.004 * (1 - av)), decal=(0.004 * (1 - av), -0.028 * (1 - av)), flotte=1 - av)

    def plan_6b(self, t):
        self._vue_subjective(False)
        fin = smooth(ramp(t, 41.75, 42.75))                                 # retour exact à la première image
        e = self._ennui(t % DUREE)
        v = parle(t, "masc-9-lien")
        leve = keys(t, (38.8, 0.0), (39.05, 0.0), (39.45, 1.0))             # du téléphone vers la caméra
        k = dict(tete=(lerp(0.02, -0.20, leve) + 0.02 * boucle(t, 16), lerp(0.0, 0.34, leve), lerp(0.03, -0.07, leve)), regard=(0.10 * leve, 0.02 * leve),
                 yeux=0.92 * cligne(t, 40.3, 41.5), sourcils=(0.75, 0.17), sourire=lerp(0.75, 1.0, leve), bouche=lerp(0.18, 0.34, leve),
                 affaisse=0.15, respire=0.5 + 0.3 * boucle(t, 12), tel=TEL_REPOS, tel_roulis=0.0, pouce=-0.45, pouce_appui=0.35)
        for c in k:
            if c == "tel":
                continue
            a, b = k[c], e.get(c, 0.0)
            k[c] = tuple(lerp(x, y, fin) for x, y in zip(a, b)) if isinstance(a, tuple) else lerp(a, b, fin)
        self.p.pose(**k)
        # la mascotte, revenue dans le PC, salue puis reprend son livre
        self._anneaux(v)
        s = smooth(ramp(t, 38.8, 39.05))
        onde = math.sin((t - 39) * TAU * 2.2)
        salut = dict(z=-PC_H / 2 + 0.022 + 0.010 * abs(math.sin(TAU * 1.0 * (t - 38.8))) * (1 - ramp(t, 40.8, 41.3)), rz=0.10, yeux="joie",
                     tete=(-0.05 - 0.08 * v, 0.05 * onde, 0.0), bras_d=(0.0, lerp(0.2, 2.45 + 0.30 * onde, s), 0.0), coude_d=0.35,
                     bras_g=(-0.3, -0.45, 0.0), coude_g=0.9, etire=1 + 0.02 * onde)
        self._pc(**melange(salut, self._pose_lit(t % DUREE), smooth(ramp(t, 41.40, 41.85))))
        self._cadre(CADRE_A[0], lerp(42.0, 40.0, smooth(ramp(t, 38.8, 42.9))))
