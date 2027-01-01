#!/usr/bin/env python3
"""Bande-son de la vidéo POV : ambiance, bruitages, voix et chœur. Aucun instrument, aucun son tiers.

    python3 son/son.py            # → son/mixage.wav et son/mixage-sans-choeur.wav (48 kHz, stéréo)
    python3 son/son.py --pistes   # + son/pistes/{voix,effets,choeur,ambiance}.flac pour un logiciel de montage

Il n'y a pas de musique : ce qui porte la vidéo est un anachid original, chanté par un chœur d'hommes sans paroles
(partition et voix dans choeur.py). Il arrive avec la mascotte, monte pendant la cinématique et s'adoucit au retour
dans la chambre. Les bruitages n'ont pas de note non plus : pas de clochette, pas de carillon, pas de percussion.

Les temps sont en secondes dans le montage (voir scenario.json et montage/montage.js).
Dépendances : numpy, scipy, ffmpeg.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

from choeur import choeur

ICI = Path(__file__).resolve().parent
PROJET = ICI.parent
SC = json.loads((PROJET / "scenario.json").read_text())
SR, DUREE = 48000, SC["duree"]
N = round(DUREE * SR)
CIBLE_LUFS, PLAFOND = -15.5, 10 ** (-1.2 / 20)
hasard = np.random.default_rng(7)
PI2 = 2 * np.pi


# ------------------------------------------------------------------ outils
def temps(d):
    return np.arange(int(d * SR)) / SR


def bruit(n):
    return hasard.standard_normal(n)


def bande(x, bas, haut):
    """Passe-bande doux, par transformée de Fourier (le début et la fin du signal se raccordent)."""
    f = np.fft.rfftfreq(x.shape[-1], 1 / SR)
    g = 1 / np.sqrt(1 + (f / haut) ** 4)
    if bas > 0:
        g = g * (1 - 1 / np.sqrt(1 + (f / bas) ** 4))
    return np.fft.irfft(np.fft.rfft(x) * g, x.shape[-1])


def norme(x):
    m = np.abs(x).max()
    return x / m if m > 0 else x


class Piste:
    """Une piste stéréo, avec une queue pour les résonances."""

    def __init__(self):
        self.x = np.zeros((2, N + 4 * SR))

    def pose(self, t, s, db=0.0, pan=0.0):
        s = np.asarray(s) * 10 ** (db / 20)
        if s.ndim == 1:
            a = (pan + 1) * np.pi / 4
            s = np.stack([s * np.cos(a), s * np.sin(a)]) * 1.414
        i = int(round(t * SR))
        if i < 0:
            s, i = s[:, -i:], 0
        j = min(self.x.shape[1], i + s.shape[1])
        if j > i:
            self.x[:, i:j] += s[:, : j - i]


def salle(t60, bas=180, haut=6500, pre=0.010, graine=3):
    """Réponse d'une pièce : bruit stéréo qui s'éteint, plus sombre en vieillissant."""
    g = np.random.default_rng(graine)
    t = temps(t60 * 1.15)
    r = []
    for _ in range(2):
        clair, sombre = bande(g.standard_normal(len(t)), bas, haut), bande(g.standard_normal(len(t)), bas, haut * 0.35)
        k = np.exp(-t / (0.22 * t60))
        r.append((clair * k + sombre * (1 - k)) * np.exp(-6.9 * t / t60))
    r = np.array(r)
    r /= np.sqrt((r ** 2).sum(axis=1, keepdims=True))
    return np.concatenate([np.zeros((2, int(pre * SR))), r], axis=1)


def resonne(x, rep, db):
    m = x.mean(axis=0) * 0.6
    w = np.stack([fftconvolve(0.7 * x[c] + m, rep[c])[: x.shape[1]] for c in range(2)])
    return x + w * 10 ** (db / 20)


# ------------------------------------------------------------------ effets
def souffle(d, f0, f1, sommet=0.6, q=0.7):
    """Déplacement d'air : bruit dont la couleur glisse de f0 à f1."""
    n, bl = int(d * SR), 1024
    saut, fen, out = bl // 2, np.hanning(bl), np.zeros(n + 2 * bl)
    x, fr = np.concatenate([bruit(n), np.zeros(2 * bl)]), np.fft.rfftfreq(bl, 1 / SR)
    pas = n // saut + 1
    for i in range(pas):
        fc = f0 * (f1 / f0) ** (i / max(1, pas - 1))
        out[i * saut:i * saut + bl] += np.fft.irfft(np.fft.rfft(x[i * saut:i * saut + bl] * fen) * np.exp(-0.5 * ((fr - fc) / (fc * q)) ** 2), bl)
    u = np.arange(n) / n
    return norme(out[:n] * np.where(u < sommet, (u / sommet) ** 1.7, ((1 - u) / (1 - sommet)) ** 1.4))


# Règle pour tous ces sons : pas de note tenue (ni cloche, ni carillon), et jamais de bruit bref avec une longue résonance,
# qui ressemble à une détonation. Les ouvertures sont des souffles lents ; les petits accents, des bulles et des gouttes.
def pop(f0=390, f1=700, d=0.11):
    """Bulle qui éclate."""
    t = temps(d)
    return norme(np.sin(PI2 * np.cumsum(f0 + (f1 - f0) * (t / d) ** 0.8) / SR) * np.exp(-t * 30) * np.minimum(1, t / 0.004))


def clic():
    """Le doigt qui touche l'écran."""
    return pop(340, 560, 0.07)


def tic():
    """Une bulle minuscule."""
    t = temps(0.045)
    return norme(np.sin(PI2 * np.cumsum(900 + 700 * t / t[-1]) / SR) * np.sin(np.pi * t / t[-1]) ** 0.8 * np.exp(-t * 30))


def goutte(f0=520, f1=1500, d=0.16):
    """Goutte d'eau : la réponse de l'interface. Elle glisse trop vite pour donner une note."""
    t = temps(d)
    f = f0 + (f1 - f0) * np.minimum(1, t / 0.06) ** 1.7
    return norme(np.sin(PI2 * np.cumsum(f) / SR) * np.exp(-t * 36) * np.minimum(1, t / 0.003))


def choc(d=0.16):
    """Atterrissage tout doux : des pas de peluche."""
    t = temps(d)
    return norme(bande(bruit(len(t)), 90, 520) * np.exp(-t * 30) * np.minimum(1, t / 0.010))


def ouverture(avant=0.22, apres=0.9, clair=2400):
    """Un souffle qui s'ouvre et se referme lentement ; son sommet tombe « avant » secondes après le début."""
    t = temps(avant + apres)
    e = np.where(t < avant, np.sin(np.pi / 2 * t / avant) ** 2, np.cos(np.pi / 2 * np.clip((t - avant) / apres, 0, 1)) ** 2)
    return norme(bande(bruit(len(t)), 260, clair) * e)


def bulle(f0=260, f1=900, d=0.10):
    t = temps(d)
    return norme(np.sin(PI2 * np.cumsum(f0 * (f1 / f0) ** (t / d)) / SR) * np.sin(np.pi * t / d) ** 0.7 * np.exp(-t * 14))


def petillement(d=0.9, n=26, serre=2.2):
    """De minuscules bulles, comme dans un verre d'eau pétillante, réparties en stéréo. Le bruit d'eau évite le côté « bip »."""
    s = np.zeros((2, int((d + 0.25) * SR)))
    for _ in range(n):
        f0, f1, t = hasard.uniform(500, 1200), hasard.uniform(1400, 3000), temps(hasard.uniform(0.02, 0.05))
        u = t / t[-1]
        b = np.sin(PI2 * np.cumsum(f0 + (f1 - f0) * u ** 2) / SR) * np.exp(-3.2 * u) + 0.5 * norme(bande(bruit(len(t)), f0, 1.6 * f1)) * np.exp(-5 * u)
        b = norme(b * np.minimum(1, t / 0.003)) * (0.2 + 0.8 * hasard.random())
        i, p = int(d * hasard.random() ** serre * SR), hasard.random() * np.pi / 2
        s[0, i:i + len(b)] += b * np.cos(p)
        s[1, i:i + len(b)] += b * np.sin(p)
    return norme(s)


def doigt(d=0.13):
    """Le pouce qui glisse sur le verre."""
    return norme(bande(souffle(d, 2600, 1100, 0.40, 0.5), 500, 5200))


def papier(d=0.32):
    t = temps(d)
    g = 0.5 + 0.5 * np.sin(PI2 * (18 + 30 * t) * t) ** 2
    return norme(bande(bruit(len(t)), 1400, 7800) * g * np.sin(np.pi * t / d) ** 1.3)


def montee(d):
    """Le vent qui se lève jusqu'au plan suivant."""
    u = temps(d) / d
    return norme(souffle(d, 500, 6000, 0.86, 0.6) * np.minimum(1, 1.2 * u) ** 1.2)


# ------------------------------------------------------------------ ambiance : la chambre, le soir
ambiance = Piste()
for c in range(2):                                     # bruit filtré sur toute la durée : il se raccorde à la boucle
    ambiance.x[c, :N] = norme(bande(bruit(N), 70, 420)) * 10 ** (-43 / 20) + norme(bande(bruit(N), 1500, 5200)) * 10 ** (-60 / 20)
tt = np.arange(N) / SR
dedans = np.interp(tt, [0, 14.3, 15.6, 36.0, 36.5, DUREE], [1, 1, 0, 0, 1, 1])      # on quitte la pièce pendant la cinématique
ambiance.x[:, :N] *= dedans
for c in range(2):                                     # dans l'application : un souffle clair, pour ne jamais tomber dans le vide
    ambiance.x[c, :N] += norme(bande(bruit(N), 260, 1500)) * 10 ** (-37 / 20) * (1 - dedans) * (0.8 + 0.2 * np.sin(PI2 * 0.11 * tt + c))

# ------------------------------------------------------------------ effets calés sur l'image
piece, monde, pres = Piste(), Piste(), Piste()          # dans la chambre / dans le monde de l'application / tout près, sans écho
p, m, c = piece.pose, monde.pose, pres.pose

# 0 → 3 s : il fait défiler
for i, a in enumerate((0.34, 1.10, 1.86, 2.52)):
    p(a - 0.03, doigt(0.16 + 0.03 * (i % 2)), -15, 0.10)
# 3 → 6 s : il tombe sur le mot
p(2.99, doigt(0.16), -14)
p(3.05, souffle(0.5, 1500, 500, 0.15), -26)
c(3.54, clic(), -21)
for a, f in ((4.28, 560), (5.09, 480), (5.39, 410)):   # les trois « ? »
    c(a, pop(f * 0.62, f, 0.13), -19, (-0.3, 0.35, -0.2)[int(a > 5) + int(a > 5.2)])
# 6 → 9 s : il soupire et s'affaisse
p(6.02, bande(souffle(0.9, 700, 420, 0.3), 200, 2400), -29, 0.2)
p(7.95, bande(souffle(0.8, 500, 300, 0.4), 120, 1800), -28, 0.2)
# 9 → 12,6 s : la caméra pivote, la mascotte sort de l'écran
p(8.98, ouverture(0.45, 0.5, 1300), -28, -0.2)
p(9.50, np.concatenate([bulle(420, 1000, 0.07), np.zeros(1900), bulle(560, 1350, 0.07)]), -27, -0.1)
p(9.72, souffle(0.64, 700, 5200, 0.97, 0.45), -25)
for i in range(9):
    p(10.20 + 0.035 * i + 0.02 * hasard.random(), bulle(*hasard.uniform((230, 700), (620, 1700)), 0.09), -25 - 0.6 * i, 0.6 * hasard.random() - 0.3)
c(10.33, pop(300, 760, 0.16), -13)
p(10.11, ouverture(0.22, 1.1), -19)
p(10.34, petillement(1.1, 34), -21)
# 12,6 → 14,1 s : le saut
c(12.66, pop(420, 250, 0.16), -26, -0.4)
c(13.00, pop(210, 760, 0.24), -17, -0.35)
p(13.00, souffle(0.90, 420, 2900, 0.55), -13)
p(13.12, petillement(0.8, 24, 1.0), -26)
c(13.85, goutte(420, 1300), -20, 0.15)
c(13.85, choc(0.20), -12, 0.1)
p(13.86, petillement(0.5, 22), -22)
# 14,1 → 16 s : le plongeon
p(14.08, souffle(0.44, 3600, 700, 0.75), -17)
m(14.22, ouverture(0.25, 0.9, 1800), -19)
for i in range(10):
    m(14.52 + 0.045 * i, bulle(*hasard.uniform((300, 900), (640, 1700)), 0.08), -27, 0.9 * hasard.random() - 0.45)
m(14.55, montee(1.45), -21)
m(15.76, ouverture(0.24, 0.8, 3200), -19)

# 16 → 22,5 s : les lettres
for i, a in enumerate((16.42, 16.67, 16.92, 17.17)):
    c(a, pop(260, 430, 0.12), -22, (0.5, 0.25, -0.1, -0.4)[i])
for i, a in enumerate((17.5, 18.0, 18.5, 19.0)):        # la mascotte rebondit de lettre en lettre
    c(a, pop(230, 520, 0.16), -21)
    m(a, petillement(0.35, 9), -29)
m(19.46, souffle(0.5, 600, 2200, 0.7), -23)
m(20.08, souffle(0.70, 1800, 6400, 0.9, 0.35), -27)
m(20.70, ouverture(0.24, 0.8, 3000), -23)
m(21.00, petillement(1.0, 30), -24)
c(21.20, pop(620, 900, 0.08), -25, 0.2)
c(21.35, pop(700, 1000, 0.08), -25, -0.2)
c(21.42, papier(0.34), -28)
c(21.50, pop(330, 560, 0.12), -22)
# 22,5 → 25 s : les leçons
c(22.12, souffle(0.5, 700, 3200, 0.55), -23)          # les souffles de transition s'éteignent avant que la voix parte
for i in range(4):
    c(23.0 + 0.5 * i, pop(390, 700, 0.11), -20)
    c(23.03 + 0.5 * i, goutte(), -29)
# 25 → 28,5 s : lire et répondre
c(24.62, souffle(0.5, 700, 3200, 0.55), -23)
for i in range(3):
    c(25.28 + 0.12 * i, tic(), -29, 0.3)
c(26.08, clic(), -17)
c(26.37, goutte(480, 1300), -20)
c(26.49, goutte(700, 1900), -23)
m(26.58, souffle(0.35, 600, 1900, 0.5), -28)
c(26.86, pop(520, 820, 0.09), -25, -0.3)
c(27.30, pop(620, 980, 0.09), -25, 0.3)
# 28,5 → 31,5 s : à voix haute
c(28.02, souffle(0.5, 700, 3200, 0.55), -23)
c(29.28, tic(), -36)                                    # très discret : il tombe au milieu de « voix haute »
c(30.60, clic(), -25)
c(30.66, goutte(480, 1300), -21)
c(30.78, goutte(700, 1900), -24)
m(30.70, petillement(0.6, 16), -28)
# 31,5 → 34,5 s : la série
c(31.12, souffle(0.5, 700, 3200, 0.55), -23)
for i in range(7):
    c(32.0 + 0.25 * i, pop(390, 680, 0.10), -24 + 0.7 * i, -0.45 + 0.15 * i)
m(33.50, ouverture(0.10, 0.5, 3200), -27)
m(33.50, petillement(0.9, 26), -25)
c(33.72, goutte(600, 1700), -26, -0.3)
c(33.88, goutte(800, 2100), -28, 0.3)
# 34,5 → 36 s : le logo, puis retour
m(34.34, souffle(0.4, 700, 3000, 0.6), -22)
m(34.27, ouverture(0.24, 1.0), -19)
m(34.52, petillement(0.9, 26), -25)
m(35.36, montee(0.64), -21)
p(35.78, ouverture(0.24, 0.9, 3000), -21)
# 36 → 43 s : il lit
p(37.77, petillement(0.8, 24), -25)
p(39.45, souffle(0.5, 900, 3600, 0.6), -28)
c(40.33, pop(280, 500, 0.15), -17)
p(40.36, petillement(0.6, 16), -28)
p(42.34, souffle(0.35, 2200, 900, 0.4), -34)
effets = Piste()
effets.x = resonne(piece.x, salle(0.42, 250, 5200, 0.004), -13) + resonne(monde.x, salle(1.5, graine=8), -14) + resonne(pres.x, salle(0.30, 300, 5200, 0.003, 9), -20)

# ------------------------------------------------------------------ chœur
def aigus(x, f0, db):
    """Relève doucement ce qui est au-dessus de f0."""
    f = np.fft.rfftfreq(x.shape[-1], 1 / SR)
    return np.fft.irfft(np.fft.rfft(x) * 10 ** (db / 20 / (1 + (f0 / np.maximum(f, 1)) ** 2)), x.shape[-1])


NIVEAUX = {("basses", "tenu"): -4, ("barytons", "tenu"): -7, ("tenors", "tenu"): -7, ("basses", "court"): -1, ("tenors", "court"): -6,
           ("barytons", "melodie"): 0, ("tenors", "melodie"): -5, ("barytons", "serie"): -2, ("tenors", "serie"): -4}
sec = {k: x * 10 ** (NIVEAUX[k] / 20) for k, x in choeur().items()}
tous, chant = sum(sec.values()), sum(x for (_, maniere), x in sec.items() if maniere == "melodie")
echo = np.zeros_like(chant)                             # la mélodie revient en écho, d'un côté puis de l'autre
e = int(0.375 * SR)
for k, g in enumerate((0.22, 0.09), 1):
    echo[:, k * e:] += g * (chant[::-1] if k % 2 else chant)[:, :-k * e]
plaque = salle(2.3, 220, 6200, 0.028, 5)
anachid = Piste()
n = min(anachid.x.shape[1], tous.shape[1])
humide = np.stack([bande(c, 160, 9000) for c in tous + echo])
anachid.x[:, :n] = (aigus(np.stack([bande(c, 70, 15000) for c in tous]), 2500, 3.0) + 0.6 * echo + resonne(humide, plaque, -7.5) - humide)[:, :n]
# nuances d'ensemble, en dB : plus présent sur les lettres et l'exercice, plus discret à la fin, éteint avant la boucle
NUANCES = ((0, 0), (15.9, 0), (16.2, 5), (20.8, 5), (21.1, 3), (22.0, 0), (27.8, 0), (28.2, 3), (31.4, 3), (32.0, 1), (36.0, 0), (37.4, -3), (39.3, -3), (39.5, -6), (40.8, -6), (41.1, -3), (42.1, -4), (42.8, -60))
anachid.x *= 10 ** ((np.interp(np.arange(anachid.x.shape[1]) / SR, *zip(*NUANCES)) - 20) / 20)

# ------------------------------------------------------------------ voix
def consonnes(x, plus=6.0):
    """Remonte les sons brefs et faibles (le « t » de tâ', le « b » de bâ') sans toucher aux voyelles ni au silence."""
    r = np.sqrt(np.convolve(x ** 2, np.ones(192) / 192, "same"))
    n = 20 * np.log10(r + 1e-9)
    g = np.clip((-22 - n) * 0.7, 0, plus) * np.clip((n + 58) / 8, 0, 1)
    return x * 10 ** (np.convolve(g, np.hanning(240) / np.hanning(240).sum(), "same") / 20)


voix = Piste()
for v in SC["voix"]:
    with wave.open(str(PROJET / "voix" / f"{v['id']}.wav")) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    x = bande(np.concatenate([x, np.zeros(2048)]), 85, 15000)
    if v["qui"] == "arabe":
        x = consonnes(x)
    voix.pose(v["debut"], x, {"moi": -3.0, "mascotte": -3.0, "arabe": -3.5}[v["qui"]])      # la pose au centre ajoute 3 dB
seche = voix.x.copy()
t_ = np.arange(seche.shape[1]) / SR
chambre_ = ((t_ < 15) | (t_ > 36)).astype(float)
voix.x = seche + (resonne(seche * chambre_, salle(0.38, 250, 5000, 0.004, 11), -19) - seche * chambre_) + (resonne(seche * (1 - chambre_), plaque, -24) - seche * (1 - chambre_))


def presence(x):
    """0 → 1 quand une voix parle : montée en 60 ms (un peu d'avance), tenue 0,2 s, puis descente en 0,45 s."""
    b = SR // 200
    n = x.shape[1] // b
    r = np.sqrt((x[:, : n * b].reshape(2, n, b) ** 2).mean(axis=(0, 2)))
    k = np.clip((20 * np.log10(r + 1e-9) + 44) / 14, 0, 1)
    k = np.maximum.reduce([np.roll(k, d) for d in range(-13, 40)])
    for i in range(1, n):
        k[i] = max(k[i], k[i - 1] - 1 / 90) if k[i] < k[i - 1] else min(k[i], k[i - 1] + 1 / 12)
    return np.interp(np.arange(x.shape[1]), np.arange(n) * b, k)


def force(x, fenetre=0.4):
    """Niveau en dB dans la zone des mots (300 à 5000 Hz), lissé sur « fenetre » secondes."""
    c = np.cumsum(np.concatenate([[0], sum(bande(c, 300, 5000) ** 2 for c in x) / 2]))
    d, i = int(fenetre * SR / 2), np.arange(x.shape[1])
    return 10 * np.log10((c[np.minimum(i + d, x.shape[1])] - c[np.maximum(i - d, 0)]) / (2 * d) + 1e-12)


parle = presence(seche)
C_DB, E_DB = -11.5, 2.0                                   # niveaux généraux du chœur et des effets
MARGE = 14.5                                            # pendant une réplique, le chœur reste à cette distance sous la voix (dB)
parole = force(seche)
parole = np.median(parole[parole > parole.max() - 12])  # toutes les répliques sont au même niveau
anachid.x -= 0.6 * parle * np.stack([bande(c, 800, 4600) for c in anachid.x])      # le chœur libère d'abord la zone des mots…
efface = np.clip(force(anachid.x) + C_DB - (parole - MARGE), 4, 22)                     # … puis s'efface, d'autant plus qu'il est fort
anachid.x *= 10 ** ((C_DB - efface * parle) / 20)
effets.x *= 10 ** ((E_DB - 6.0 * parle) / 20)


# ------------------------------------------------------------------ mixage
def ecrit(f, x):
    d = (np.clip(x.T, -1, 1) * 32767).round().astype(np.int16)
    with wave.open(str(f), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(d.tobytes())


def sonie(f):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(f), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    r = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", r)[1]), float(re.search(r"LRA:\s+(-?[\d.]+) LU", r)[1])


def limite(x):
    """Limiteur doux : 5 ms d'avance, relâchement d'environ 80 ms."""
    b = SR // 400
    n = x.shape[1] // b + 1
    c = np.pad(np.abs(x).max(axis=0), (0, n * b - x.shape[1])).reshape(n, b).max(axis=1)
    c = np.maximum.reduce([np.roll(c, d) for d in (-2, -1, 0, 1)])
    g = np.minimum(1, PLAFOND / np.maximum(c, 1e-9))
    for i in range(1, n):
        g[i] = min(g[i], g[i - 1] + (1 - g[i - 1]) * 0.03 + 1e-4)
    g = np.minimum(g, np.roll(g, -1))
    return np.clip(x * np.interp(np.arange(x.shape[1]), np.arange(n) * b + b / 2, g), -PLAFOND, PLAFOND)


bords = np.clip(np.arange(N) / (0.01 * SR), 0, 1) * np.clip((N - np.arange(N)) / (0.03 * SR), 0, 1)
fixe = (ambiance.x + effets.x + voix.x)[:, :N] * bords
complet = fixe + anachid.x[:, :N] * bords


def finalise(x, f, cible):
    """Ramène à la sonie voulue, limite et écrit ; rend le gain appliqué."""
    g = 1.0
    for _ in range(3):
        ecrit(f, limite(x * g))
        g *= 10 ** ((cible - sonie(f)[0]) / 20)
    ecrit(f, limite(x * g))
    return g


gain = finalise(complet, ICI / "mixage.wav", CIBLE_LUFS)
finalise(fixe, ICI / "mixage-sans-choeur.wav", CIBLE_LUFS - 1.5)
for f in ("mixage", "mixage-sans-choeur"):
    print(f"{f:22s} sonie {sonie(ICI / f'{f}.wav')[0]:.1f} LUFS, crête {sonie(ICI / f'{f}.wav')[1]:.1f} dBTP, dynamique {sonie(ICI / f'{f}.wav')[2]:.1f} LU")
if "--pistes" in sys.argv:
    (ICI / "pistes").mkdir(exist_ok=True)
    for nom, q in (("voix", voix), ("effets", effets), ("choeur", anachid), ("ambiance", ambiance)):
        ecrit(ICI / "pistes" / f"{nom}.wav", q.x[:, :N] * bords * gain * 0.7)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(ICI / "pistes" / f"{nom}.wav"), str(ICI / "pistes" / f"{nom}.flac")], check=True)
        (ICI / "pistes" / f"{nom}.wav").unlink()
if "--mesures" in sys.argv:                             # écart voix / reste (300 à 5000 Hz) pendant chaque réplique, puis niveaux par seconde
    for v in SC["voix"]:
        i = int(v["debut"] * SR)
        k = np.abs(seche[:, i:i + int(1.8 * SR)]).max(axis=0)
        actif = np.convolve(k > 0.02, np.ones(960) / 960, "same") > 0.05
        q = [np.sqrt((np.stack([bande(c, 300, 5000) for c in z.x[:, i:i + len(k)]])[:, actif] ** 2).mean()) for z in (voix, anachid, effets)]
        print(f"{v['id']:18s} voix/chœur  {20 * np.log10(q[0] / (q[1] + 1e-9)):6.1f} dB   voix/effets {20 * np.log10(q[0] / (q[2] + 1e-9)):6.1f} dB")
    print("  s   voix  effets  chœur ambiance")
    for s in range(int(DUREE)):
        print(f"{s:3d} " + " ".join(f"{20 * np.log10(np.sqrt((q.x[:, s * SR:(s + 1) * SR] ** 2).mean()) * gain + 1e-6):7.1f}" for q in (voix, effets, anachid, ambiance)))
