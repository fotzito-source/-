#!/usr/bin/env python3
"""L'anachid de la vidéo POV : un chœur d'hommes sans paroles et sans aucun instrument.

    python3 son/choeur.py         # → son/choeur.wav : le chœur seul (son.py l'appelle directement pour le mixage)

Chaque choriste est une voix. choristes/ contient des « aah », des « oh » et des « mmm » tenus, dits par des voix de
synthèse (origine.json). Une voyelle tenue est une suite de périodes, environ 130 par seconde : on les découpe, puis on
les repose à l'écartement qui donne la note voulue (méthode TD-PSOLA). Le timbre reste celui de la voix ; seules la
hauteur et la durée changent. Chacun a ensuite son léger retard, sa justesse, son vibrato et sa respiration.

La mélodie est originale. 120 à la noire (un temps = 0,5 s), la majeur : c'est le registre où ces voix sont les plus
naturelles. Pas de paroles, donc aucun texte religieux à vérifier. Les temps sont en secondes dans le montage.
"""
import json
import multiprocessing
import os
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import oaconvolve, resample

ICI = Path(__file__).resolve().parent
SR, CT = 48000, 1000                                    # son ; courbes de hauteur, de niveau et de voyelle (points par seconde)
DUREE = 47.0                                            # la vidéo et la queue des résonances
PI2 = 2 * np.pi
PRISES = json.loads((ICI / "choristes" / "origine.json").read_text())["prises"]

# ------------------------------------------------------------------ les choristes
# prises du « a », du « o » et du « m » ; taille du conduit vocal (plus de 1 : voix plus claire) ; place, de −1 à 1
PUPITRES = {
    "basses": [("khalid-a", "tariq-o", "khalid-m", 1.00, -0.20), ("tariq-aa", "tariq-o", "hassan-m", 0.97, 0.20),
               ("youssef-aa", "youssef-o", "zain-m", 0.96, 0.00), ("raed-a", "raed-o", "raed-m", 0.95, -0.05)],
    "barytons": [("raed-aa", "raed-o", "raed-m", 1.00, -0.18), ("majid-aa", "majid-o", "omar-m", 1.00, 0.38),
                 ("tariq-aa", "tariq-o", "khaled-m", 1.03, -0.45), ("youssef-aa", "youssef-o", "rashid-m", 1.03, 0.20),
                 ("walid-aa", "walid-o", "walid-m", 1.00, 0.62), ("majed-aa", "raed-o", "khalid-m", 1.02, -0.65)],
    "tenors": [("walid-aa", "walid-o", "walid-m", 1.05, 0.45), ("raed-a", "raed-o", "raed-m", 1.06, -0.45),
               ("rashid-aa", "omar-o", "rashid-m", 1.05, -0.20), ("khalid-a", "youssef-o", "khalid-m", 1.08, 0.20)],
}
BASSES, BARYTONS, TENORS = ([(p, i) for i in range(len(c))] for p, c in PUPITRES.items())
# façons de chanter. attaque, glisse, fin : secondes ; portee : demi-tons sous la note à l'attaque ; vibrato : centièmes de
# demi-ton ; souffle (dans le son) et h (« h » soufflé à l'attaque) : dB
MANIERES = {
    "tenu": dict(attaque=0.11, fin=0.16, glisse=0.090, vibrato=15, portee=0.5, souffle=-27, h=-22),
    "melodie": dict(attaque=0.05, fin=0.12, glisse=0.075, vibrato=26, portee=0.8, souffle=-27, h=-17),
    "court": dict(attaque=0.022, fin=0.07, glisse=0.050, vibrato=0, portee=1.2, souffle=-24, h=-12),
}
RESPIRATIONS = {"tenu": ((9.66, -16), (14.5, -18), (21.0, -15), (31.0, -17), (34.5, -20)),      # (début de phrase, dB)
                "melodie": ((22.0, -15), (25.0, -22), (33.5, -20), (37.03, -24))}


def lit(nom):
    with wave.open(str(ICI / "choristes" / f"{nom}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768


def hz(midi):
    return 440.0 * 2 ** ((np.asarray(midi) - 69) / 12)


def doux(x):
    """0 → 1 en pente douce."""
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(x, 0, 1))


# ------------------------------------------------------------------ d'une voyelle tenue à une banque de périodes
def suite(x, depart, periode):
    """Instants des périodes autour d'un départ : chacune est calée sur la précédente, par ressemblance."""
    cotes = []
    for sens in (1, -1):
        p, T, r = depart, periode, []
        while True:
            w, pres, loin = int(T * 0.8), int(T * 0.86), int(T * 1.15)
            i, j = (p + pres - w, p + loin + w) if sens > 0 else (p - loin - w, p - pres + w)
            if i < 0 or j > len(x) or p - w < 0 or p + w > len(x):
                break
            zone, modele = x[i:j], x[p - w:p + w]
            c = np.correlate(zone, modele, "valid") / (np.sqrt(np.convolve(zone ** 2, np.ones(2 * w), "valid") * (modele ** 2).sum()) + 1e-9)
            k = int(np.argmax(c))
            if c[k] < 0.6:
                break
            T, p = 0.75 * T + 0.25 * abs(i + k + w - p), i + k + w
            r.append(p)
        cotes.append(r)
    return np.array(cotes[1][::-1] + [depart] + cotes[0])


def periodes(x, f0):
    """La plus longue suite de périodes, en partant de plusieurs endroits. f0 : hauteur approximative de la prise."""
    fort, mieux = np.abs(np.convolve(x, np.hanning(25) / 12, "same")), np.zeros(1, int)
    for u in (0.5, 0.3, 0.7, 0.15, 0.85):
        m = int(len(x) * u)
        s = x[max(0, m - 1800):m + 1800]
        ac = np.fft.irfft(np.abs(np.fft.rfft(s * np.hanning(len(s)), 8192)) ** 2)
        court = int(SR / (f0 * 1.4))
        T = court + int(np.argmax(ac[court:int(SR / (f0 * 0.66))]))
        a = int(m - T / 2)
        r = suite(x, a + int(np.argmax(fort[a:a + T])), T)
        mieux = max(mieux, r, key=len)
        if mieux[-1] - mieux[0] > 0.8 * len(x):
            break
    return mieux


class Voyelle:
    """Périodes d'une voyelle, fenêtrées, de même force, avec deux fois plus de points pour un placement fin."""

    def __init__(self, nom, taille):
        x = lit(nom)
        k = periodes(x, PRISES[nom]["hauteur_hz"])
        assert len(k) > 20, f"{nom} : {len(k)} périodes seulement"
        self.T = float(np.median(np.diff(k)))
        H = int(self.T * 1.3)
        banque = np.zeros((len(k) - 2, 2 * H))
        for g, a, b, c in zip(banque, k[:-2], k[1:-1], k[2:]):
            l, r = min(b - a, H), min(c - b, H)
            g[H - l:H] = x[b - l:b] * doux(np.arange(l) / l)
            g[H:H + r] = x[b:b + r] * doux(1 - np.arange(r) / r)
        force = np.sqrt((banque ** 2).mean(axis=1))
        n = min(21, len(force) | 1)
        banque /= np.convolve(np.pad(force, n // 2, "edge"), np.ones(n) / n, "valid")[:, None]      # garde les petites inégalités
        banque = resample(banque, 4 * H, axis=1)
        u = np.arange(4 * H)
        banque = np.array([np.interp((u - 2 * H) * taille + 2 * H, u, g, 0, 0) for g in banque])
        self.g = (banque / np.sqrt((banque ** 2).mean(axis=1)).mean()).astype(np.float32)
        self.H, self.n = 2 * H, len(banque)
        m = self.g.mean(axis=0)[::2]
        self.couleur = m / np.sqrt((m ** 2).sum())      # le bruit filtré par elle donne la même voyelle, chuchotée


# ------------------------------------------------------------------ un choriste chante
class Choriste:
    def __init__(self, pupitre, rang, graine):
        a, o, m, taille, self.place = PUPITRES[pupitre][rang]
        self.v = {v: Voyelle(nom, taille) for v, nom in zip("aom", (a, o, m))}
        self.hasard = np.random.default_rng(graine)
        self.justesse, self.vitesse, self.retard = self.hasard.normal(0, 6), self.hasard.uniform(4.9, 6.0), self.hasard.normal(0, 0.014)

    def chante(self, notes, respirations, attaque, fin, glisse, vibrato, portee, souffle, h):
        """notes : (début, durée, hauteur MIDI, voyelle, niveau) ; le niveau, en dB, peut être une suite de valeurs
        réparties sur la note. Deux notes qui se touchent sont liées : la voix glisse de l'une à l'autre.
        Rend l'instant où commence le son, et le son."""
        g, notes = self.hasard, sorted(notes)
        zero = max(0.0, np.floor(notes[0][0] * 10 - 6) / 10)                      # on ne calcule que le moment chanté
        duree_ = notes[-1][0] + notes[-1][1] + 0.6 - zero
        notes, respirations = [(z[0] - zero, *z[1:]) for z in notes], [(q - zero, db) for q, db in respirations]
        n = int(duree_ * CT)
        t = np.arange(n) / CT
        haut, fort, tremble, air = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
        part = {v: np.zeros(n) for v in self.v}

        def nuance(u, debut, duree, db):
            return 10 ** (np.interp(u, np.linspace(debut, debut + duree, np.size(db)), np.atleast_1d(db)) / 20)

        i = 0
        while i < len(notes):                           # une phrase : toutes les notes liées
            j = i + 1
            while j < len(notes) and abs(notes[j][0] - notes[j - 1][0] - notes[j - 1][1]) < 0.011:
                j += 1
            phrase, i = notes[i:j], j
            d0, f0 = phrase[0][0] + self.retard + g.normal(0, 0.006), phrase[-1][0] + phrase[-1][1] + self.retard
            z = slice(max(0, int((d0 - 0.02) * CT)), min(n, int((f0 + fin + 0.03) * CT)))
            u = t[z]
            ph, pn = np.full(len(u), float(phrase[0][2])), nuance(u, phrase[0][0] + self.retard, phrase[0][1], phrase[0][4])
            pv, pt = {v: np.full(len(u), float(phrase[0][3] == v)) for v in self.v}, np.zeros(len(u))
            for k, (debut, duree, midi, voyelle, db) in enumerate(phrase):
                debut += self.retard
                if k:
                    d = glisse * g.uniform(0.8, 1.25)
                    ph += (midi - ph[-1]) * doux((u - debut) / d + 0.62)
                    q = np.clip((u - debut + 0.03) / 0.08, 0, 1)
                    pn = (pn * (1 - q) + nuance(u, debut, duree, db) * q) * (1 - 0.16 * np.exp(-((u - debut) / 0.035) ** 2))
                    q = np.clip((u - debut + 0.05) / 0.12, 0, 1)
                    pv = {v: pv[v] * (1 - q) + (voyelle == v) * q for v in pv}
                if duree > 0.38:                        # le vibrato ne vient que sur les notes longues, après un temps
                    pt += np.clip((u - debut - 0.22) / 0.35, 0, 1) * np.clip((debut + duree - u) / 0.08, 0, 1)
            pn *= np.sin(np.pi / 2 * np.clip((u - d0) / attaque, 0, 1)) ** 1.6 * np.sin(np.pi / 2 * np.clip((f0 + fin - u) / fin, 0, 1)) ** 1.3
            ph -= portee * np.exp(-np.clip(u - d0, 0, None) / 0.045) + 0.35 * np.clip((u - f0) / fin, 0, 1)
            la = pn > np.maximum(fort[z], 1e-9)         # une phrase peut commencer pendant que la précédente s'éteint
            haut[z] = np.where(la, ph, haut[z])
            for v in part:
                part[v][z] = np.where(la, pv[v], part[v][z])
            fort[z], tremble[z] = np.maximum(fort[z], pn), np.maximum(tremble[z], pt)
            air = np.maximum(air, np.clip((t - d0 + 0.075) / 0.05, 0, 1) * np.clip((d0 + 0.045 - t) / 0.06, 0, 1) * 10 ** ((np.max(phrase[0][4]) + h) / 20))
        for debut, db in respirations:                  # il inspire avant la phrase
            air = np.maximum(air, np.clip((t - debut + 0.42) / 0.30, 0, 1) ** 1.5 * np.clip((debut - 0.05 - t) / 0.07, 0, 1) * 10 ** (db / 20) * g.uniform(0.7, 1.2))

        # hauteur : dérive lente, vibrato et petites irrégularités
        fen = np.hanning(601)
        derive = np.convolve(g.standard_normal(n + 600), fen / np.sqrt((fen ** 2).sum()), "valid")[:n]
        onde = np.sin(PI2 * np.cumsum(self.vitesse * (1 + 0.04 * np.sin(PI2 * 0.37 * t + 6 * g.random()))) / CT + 6 * g.random())
        f = np.where(fort > 1e-4, hz(haut) * 2 ** ((self.justesse + 7 * derive + tremble * vibrato * (1 + 0.25 * derive) * onde) / 1200), 120.0)
        phase = np.cumsum(f) / CT
        quand = np.interp(np.arange(1, int(phase[-1])), phase, t)                 # un instant par période à poser
        quand += g.normal(0, 0.0022, len(quand)) / np.interp(quand, t, f)
        ecart, force = np.diff(quand, append=quand[-1] + 0.01) * SR, np.interp(quand, t, fort) * (1 + 0.035 * g.standard_normal(len(quand)))

        y = np.zeros(int(duree_ * SR) + 20000)
        ts = np.arange(len(y)) / SR
        for v, b in self.v.items():
            poids, pas, sens = np.interp(quand, t, part[v]) * force, g.uniform(0, b.n - 1), 1.0
            demi_tour = g.random(len(quand)) < 1 / 45
            for q in np.nonzero(poids > 1e-4)[0]:       # on avance dans la prise à sa vitesse naturelle, puis on revient
                pas += sens * ecart[q] / b.T
                if demi_tour[q]:
                    sens = -sens
                if not 0 <= pas <= b.n - 1:
                    pas, sens = float(np.clip(2 * (b.n - 1) - pas if pas > 0 else -pas, 0, b.n - 1)), -1.0 if pas > 0 else 1.0
                c = quand[q] * SR * 2 - b.H             # position voulue, en demi-échantillons
                d = int(np.ceil(c / 2))
                r = d * 2 - c
                e, r = int(r), r - int(r)
                p = b.g[min(b.n - 1, int(pas + 0.5))]
                p = p[e:-2:2] * (1 - r) + p[e + 1:-1:2] * r
                a = max(0, -d)
                p = p[a:min(len(p), len(y) - d)]
                y[d + a:d + a + len(p)] += poids[q] * p
            if poids.max(initial=0) > 1e-4:             # le souffle qui passe avec le son
                y += oaconvolve(g.standard_normal(len(y)), b.couleur)[:len(y)] * np.interp(ts, t, part[v] * fort) * 10 ** (souffle / 20)
        y += oaconvolve(g.standard_normal(len(y)), 6 * np.diff(self.v["o"].couleur, prepend=0))[:len(y)] * np.interp(ts, t, air)
        return zero, y[:int(duree_ * SR)]


# ------------------------------------------------------------------ la partition
D2, E2, FA2, SOL2, A2, B2, DO3, D3, E3, FA3, SOL3, A3, B3, DO4, D4 = 38, 40, 42, 44, 45, 47, 49, 50, 52, 54, 56, 57, 59, 61, 62     # fa, do et sol sont dièses
PARTIES: dict = {}


def note(qui, debut, duree, midi, voyelle, db=0.0, maniere="tenu", a_part=""):
    PARTIES.setdefault((*qui, maniere, a_part), []).append((debut, duree, midi, voyelle, db))


def accord(debut, duree, voyelle, db, basses=(), barytons=(), tenors=()):
    """Les notes d'un pupitre se répartissent entre ses chanteurs."""
    for groupe, notes in ((BASSES, basses), (BARYTONS, barytons), (TENORS, tenors)):
        for i, qui in enumerate(groupe):
            if notes:
                note(qui, debut, duree, notes[i % len(notes)], voyelle, db)


def melodie(ligne, groupe, db=0.0, octave=0):
    """ligne : (début, durée, hauteur, voyelle[, niveau])."""
    for debut, duree, midi, voyelle, *n in ligne:
        for qui in groupe:
            note(qui, debut, duree, midi + 12 * octave, voyelle, tuple(np.atleast_1d(n[0] if n else 0) + db), "melodie")


def grave(t, notes, db=0.0):
    """Pulsation des basses : « om », bref, bouche qui se ferme. C'est le seul rythme, et c'est une voix."""
    for i, qui in enumerate(BASSES):
        note(qui, t, 0.12, notes[i % len(notes)], "o", db, "court")
        note(qui, t + 0.12, 0.17, notes[i % len(notes)], "m", db - 2, "court")


grave_ = lambda m: m - 12 if m > A3 else m              # la même ligne, à l'octave des barytons
LETTRES = (E3, A3, B3, DO4)                             # une note par lettre du mot : mi, la, si, do dièse

# 9,7 → 12,7 s : la mascotte sort de l'écran. Bouche fermée, puis les voix s'ouvrent avec elle
accord(9.66, 0.67, "m", (-22, -5), (A2, E2), (A2, E3))
accord(10.33, 1.90, "a", (0, 1, -3, -12), (A2, E2), (E3, A3, DO3), (DO4, A3))
# 14,5 → 16 s : le plongeon. Les voix s'ajoutent une à une
for i, (t, m, qui) in enumerate(((14.5, A2, BASSES + BARYTONS[:1]), (14.8, E3, BARYTONS[1:4]), (15.1, A3, BARYTONS[4:] + TENORS[:1]), (15.4, DO4, TENORS[1:]))):
    for q in qui:
        note(q, t, 15.6 - t, m, "o", (-9 + i, -4))
        note(q, 15.6, 0.42, m, "a", (-5, 1))
# 16 → 20 s : les lettres
for t, d, b, y in ((16.05, 0.95, (A2, E2), (E3, A2, DO3)), (17.0, 1.0, (A2, E2), (FA3, A2, DO3)), (18.0, 1.0, (SOL2, E2), (E3, B2, SOL2)),
                   (19.0, 1.0, (SOL2, E2), (D3, B2, SOL2)), (20.0, 0.97, (FA2, D2), (D3, A2, FA3))):
    accord(t, d, "o", (-7, -4, -6), b, y)
for i, m in enumerate(LETTRES):
    fin = i == 3
    for q in TENORS:                                    # elles tombent
        note(q, 16.42 + 0.25 * i, 0.13, m, "o", -2, "court")
    melodie([(17.5 + 0.5 * i, 0.75 if fin else 0.5, m, "o", (-3, -2, -9) if fin else (-4, -2, -4))], TENORS[:3])                     # on les nomme
    melodie([(17.5 + 0.5 * i, 0.75 if fin else 0.5, grave_(m), "o", (-4, -3, -10) if fin else (-5, -3, -5))], BARYTONS[1:3])
    melodie([(20.14 + 0.17 * i, 0.35 if fin else 0.17, m, "a", -4 + i)], TENORS)                                                   # le fil les relie
    melodie([(20.14 + 0.17 * i, 0.35 if fin else 0.17, grave_(m), "a", -4 + i)], BARYTONS[:3])
# 21 → 28 s : le mot est lu dans le silence du chœur, les voix s'ouvrent juste après, puis le refrain
accord(21.62, 0.36, "a", (-6, 1), (A2, E2), (DO3, E3, A2), (A3, DO4))
REFRAIN = [(22.00, 0.375, FA3, "a", (-2, 0)), (22.375, 0.125, E3, "a"), (22.50, 0.44, DO3, "o", (0, -3)),
           (23.00, 0.50, A2, "o", (-3, -1)), (23.50, 0.50, B2, "o", (-3, 0)), (24.00, 0.50, DO3, "o", (-2, 0)), (24.50, 0.50, E3, "a", (-2, 1)),
           (25.00, 0.11, FA3, "a", 1), (25.11, 0.10, SOL3, "a", 1), (25.21, 0.54, FA3, "a", (1, 0)), (25.75, 0.25, E3, "a"),
           (26.00, 0.11, E3, "a"), (26.11, 0.10, FA3, "a"), (26.21, 0.29, E3, "a"), (26.50, 0.25, D3, "a"), (26.75, 0.25, DO3, "a"),
           (27.00, 0.50, B2, "o"), (27.50, 0.46, A2, "o", (0, -6))]
melodie(REFRAIN, BARYTONS)
melodie(REFRAIN, TENORS[:3], -8, 1)
for t, b, y in ((22, (FA2,), (A2, DO3)), (24, (D2, D3), (A2, D3)), (26, (A2,), (E3, DO3))):
    accord(t, 1.95, "o", (-12, -9, -12), (), y)
    for d, db in ((0, 0), (0.75, -3), (1.5, -3)):
        grave(t + d, b, db)
# 28 → 31 s : à voix haute. Le chœur s'adoucit
CALME = [(28.00, 0.75, E3, "o", (-4, 0)), (28.75, 0.25, FA3, "o"), (29.00, 0.50, E3, "o"), (29.50, 0.50, D3, "o"), (30.00, 0.60, DO3, "o", (0, -5))]
melodie(CALME, BARYTONS[:4], -3)
melodie(CALME, TENORS[:2], -11, 1)
for t, d, b, y in ((28.0, 1.0, (A2,), (B2, A2)), (29.0, 1.0, (E2, B2), (B2, A2)), (30.0, 0.62, (D2, A2), (A2, FA2))):
    accord(t, d, "o", (-9, -6, -8), b)
    for q, m in zip(BARYTONS[4:], y):
        note(q, t, d, m, "o", (-9, -6, -8))
for t, m in ((30.66, DO3), (30.74, E3), (30.82, A3)):   # bien prononcé
    melodie([(t, 0.5, m, "o", (-4, -10))], TENORS[:2] + BARYTONS[3:5])
accord(31.0, 0.50, "o", (-8, -3), (E2, B2), (SOL3, B2, E3), (B3, SOL3))
accord(31.5, 0.47, "a", (-3, 2), (E2, B2), (SOL3, B2, E3), (B3, SOL3))
# 32 → 36 s : la série. Un jour de plus, une voix de plus ; puis le logo
for i, m in enumerate((A2, B2, DO3, E3, FA3, A3, DO4)):
    for q in (BARYTONS + TENORS[:3])[i:i + 3]:
        note(q, 32.0 + 0.25 * i, 1.52 - 0.25 * i if i > 2 else 0.32, m, "a", -3 + 0.6 * i, "melodie", f"jour {i}")
for t, m in ((32, A2), (32.75, A2), (33, A2)):
    grave(t, (m,))
accord(33.5, 0.48, "a", (-6, -3), (FA2, DO3))
accord(34.0, 0.48, "a", (-4, -1), (D3, A2))
FLAMME = [(33.50, 0.25, DO3, "a", (-2, 0)), (33.75, 0.25, E3, "a"), (34.00, 0.11, FA3, "a", 1), (34.11, 0.10, SOL3, "a", 1), (34.21, 0.29, FA3, "a", (1, 0))]
melodie(FLAMME, BARYTONS)
melodie(FLAMME, TENORS[:3], -7, 1)
accord(34.5, 0.50, "a", 0, (D3, D2), (FA3, A2, D3), (A3, D4))
accord(35.0, 0.97, "a", (0, 2), (E2, B2), (SOL3, B2, E3), (B3, SOL3))
# 36 → 43 s : retour dans la chambre. Il lit le mot d'un trait, sur les quatre notes des lettres
accord(36.0, 0.95, "o", (-3, -5, -14), (A2, E2), (DO3, E3, A2), (A3,))
MOT = [(t, d, m, "o", db) for (t, d, db), m in zip(((37.03, 0.12, 0), (37.15, 0.09, 0), (37.24, 0.12, 0), (37.36, 0.38, (0, -7))), LETTRES)]
melodie(MOT, TENORS[:2], -5)
melodie([(t, d, grave_(m), v, db) for t, d, m, v, db in MOT], BARYTONS[:3], -2)
FIN = [(37.77, 0.50, DO3, "o", (-5, 0)), (38.27, 0.25, E3, "o"), (38.52, 0.11, FA3, "o"), (38.63, 0.10, SOL3, "o"), (38.73, 0.30, FA3, "o"), (39.03, 0.44, E3, "o", (0, -5)),
       (39.50, 0.50, FA3, "o", (-4, 0)), (40.00, 0.25, E3, "o"), (40.25, 0.25, D3, "o"), (40.50, 0.40, E3, "o"), (40.90, 0.50, E3, "o"),
       (41.40, 0.25, DO3, "o"), (41.65, 0.25, B2, "o"), (41.90, 0.75, A2, "o", (0, -4, -12))]
melodie(FIN, BARYTONS[:3], -4)
melodie([z for z in FIN if z[0] > 39.4], TENORS[:2], -12, 1)
for t, d, b, y, db in ((37.77, 1.70, (A2, E2), (A2, E3, DO3), (-12, -7, -9)), (39.5, 1.38, (D2, A2), (A2, D3, D3), (-12, -7, -9)), (40.9, 1.75, (A2, E2), (A2, DO3, E3), (-10, -8, -20))):
    accord(t, d, "o", db, b)
    for q, m in zip(BARYTONS[3:], y):
        note(q, t, d, m, "o", db)


# ------------------------------------------------------------------ tout le monde chante
def partie(k):
    (pupitre, rang, maniere, _), notes = k
    c = Choriste(pupitre, rang, [rang, *map(ord, pupitre + maniere)])
    souffles = [r for r in RESPIRATIONS.get(maniere, ()) if any(abs(z[0] - r[0]) < 0.02 for z in notes)]
    return c.place, *c.chante(notes, souffles, **MANIERES[maniere])


def choeur():
    """{(pupitre, façon de chanter): son stéréo}, sans résonance. « serie » : les voix qui s'ajoutent, un jour après l'autre."""
    if "fork" in multiprocessing.get_all_start_methods():
        with multiprocessing.get_context("fork").Pool(min(4, os.cpu_count() or 1)) as p:
            sons = p.map(partie, PARTIES.items(), 1)
    else:
        sons = map(partie, PARTIES.items())
    r = {}
    for (pupitre, _, maniere, a_part), (place, t, y) in zip(PARTIES, sons):
        x = r.setdefault((pupitre, "serie" if a_part else maniere), np.zeros((2, int(DUREE * SR))))
        i, a = round(t * SR), (place + 1) * np.pi / 4
        y = y[:x.shape[1] - i]
        x[:, i:i + len(y)] += np.stack([y * np.cos(a), y * np.sin(a)])
    return r


if __name__ == "__main__":
    x = sum(choeur().values())
    with wave.open(str(ICI / "choeur.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x.T / np.abs(x).max() * 0.8 * 32767).astype(np.int16).tobytes())
    print(f"{len(PARTIES)} parties chantées → {ICI / 'choeur.wav'}", file=sys.stderr)
