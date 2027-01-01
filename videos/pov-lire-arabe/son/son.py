#!/usr/bin/env python3
"""Bande-son de la vidéo POV : ambiance, effets, musique et voix. Aucun son tiers, tout est synthétisé ici.

    python3 son/son.py            # → son/mixage.wav et son/mixage-sans-musique.wav (48 kHz, stéréo)
    python3 son/son.py --pistes   # + son/pistes/{voix,effets,musique,ambiance}.flac pour un logiciel de montage

La musique est originale, écrite note par note plus bas : 120 BPM, ré majeur. Elle arrive avec la mascotte, monte
pendant la cinématique et se tait au retour dans la chambre. Quatre notes suivent les quatre lettres du mot :
elles trébuchent quand il n'arrive pas à lire, et s'enchaînent quand il y arrive.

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


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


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


def pop(f0=680, f1=340, d=0.11):
    t = temps(d)
    return norme(np.sin(PI2 * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 45)) / SR) * np.exp(-t * 32) * np.minimum(1, t / 0.002))


def clic():
    t = temps(0.045)
    return norme(bande(bruit(len(t)), 1800, 6000) * np.exp(-t * 160) + 0.5 * np.sin(PI2 * 1400 * t) * np.exp(-t * 90))


def tic():
    t = temps(0.03)
    return norme(bande(bruit(len(t)), 2500, 7000) * np.exp(-t * 220))


def tinte(f=988, d=0.9, vite=4.2):
    """Petit signal clair, comme un retour d'interface."""
    t = temps(d)
    return norme((np.sin(PI2 * f * t) + 0.5 * np.sin(PI2 * 1.5 * f * t) + 0.12 * np.sin(PI2 * 3 * f * t)) * np.exp(-t * vite) * np.minimum(1, t / 0.004))


def choc(d=0.35, bas=48):
    t = temps(d)
    s = np.sin(PI2 * np.cumsum(bas + 70 * np.exp(-t * 25)) / SR) * np.exp(-t * 9)
    return norme(s + 0.5 * bande(bruit(len(t)), 120, 1400) * np.exp(-t * 34))


def eclosion(d=1.6):
    """Ouverture lumineuse : grave qui descend et souffle doux."""
    t = temps(d)
    s = np.sin(PI2 * np.cumsum(54 + 42 * np.exp(-t * 9)) / SR) * np.exp(-t * 2.8)
    return norme(0.9 * s + 0.4 * norme(bande(bruit(len(t)), 200, 2600) * np.exp(-t * 3.6) * np.minimum(1, t / 0.02)))


def bulle(f0=260, f1=900, d=0.10):
    t = temps(d)
    return norme(np.sin(PI2 * np.cumsum(f0 * (f1 / f0) ** (t / d)) / SR) * np.sin(np.pi * t / d) ** 0.7 * np.exp(-t * 14))


def etincelles(d=0.9, n=26, bas=3200, haut=8500, serre=2.2):
    """Poussière de tintements très brefs, répartis en stéréo."""
    s = np.zeros((2, int((d + 0.25) * SR)))
    for _ in range(n):
        t = temps(0.2)
        f, a, p = bas * (haut / bas) ** hasard.random(), 0.25 + 0.75 * hasard.random(), hasard.random() * np.pi / 2
        g = a * np.sin(PI2 * f * t) * np.exp(-t * (26 + 30 * hasard.random())) * np.minimum(1, t / 0.0015)
        i = int(d * hasard.random() ** serre * SR)
        s[0, i:i + len(g)] += g * np.cos(p)
        s[1, i:i + len(g)] += g * np.sin(p)
    return norme(s)


def ressort(f=210, d=0.34, sens=1):
    """Rebond élastique de la mascotte."""
    t = temps(d)
    f_ = f * (1 + sens * 0.9 * (t / d) ** 0.7) * (1 + 0.10 * np.sin(PI2 * 17 * t) * np.exp(-t * 7))
    return norme((np.sin(PI2 * np.cumsum(f_) / SR) + 0.25 * np.sin(2 * PI2 * np.cumsum(f_) / SR)) * np.exp(-t * 8.5) * np.minimum(1, t / 0.004))


def gazouillis(notes, d=0.075):
    """Petite voix de robot, sans paroles."""
    s = []
    for f0, f1 in notes:
        t = temps(d)
        p = PI2 * np.cumsum(f0 + (f1 - f0) * (t / d)) / SR
        s.append(np.sin(p + 0.9 * np.sin(2.01 * p)) * np.sin(np.pi * t / d) ** 0.6)
        s.append(np.zeros(int(0.018 * SR)))
    return norme(np.concatenate(s))


def doigt(d=0.13):
    """Le pouce qui glisse sur le verre."""
    t = temps(d)
    return norme(bande(souffle(d, 3400, 1500, 0.28, 0.5), 700, 7000) * (1 + 0.25 * np.sin(PI2 * 85 * t)))


def papier(d=0.32):
    t = temps(d)
    g = 0.5 + 0.5 * np.sin(PI2 * (18 + 30 * t) * t) ** 2
    return norme(bande(bruit(len(t)), 1400, 7800) * g * np.sin(np.pi * t / d) ** 1.3)


def montee(d, f0=180, f1=2400):
    """Tension qui grimpe jusqu'au plan suivant."""
    t = temps(d)
    u = t / d
    f = f0 * (f1 / f0) ** (u ** 1.3)
    ton = sum(np.sin(PI2 * np.cumsum(f * k) / SR + i) for i, k in enumerate((1, 1.006, 2.003)))
    return norme(0.22 * norme(ton) * u ** 2.2 + norme(souffle(d, 500, 7600, 0.985, 0.6)) * u ** 1.3)


def impact(d=2.2):
    t = temps(d)
    g = np.sin(PI2 * np.cumsum(44 + 70 * np.exp(-t * 11)) / SR) * np.exp(-t * 3.2)
    a = bande(bruit(len(t)), 300, 9000) * (0.7 * np.exp(-t * 16) + 0.3 * np.exp(-t * 3.0))
    return norme(1.0 * g + 0.55 * norme(a))


# ------------------------------------------------------------------ instruments
def table(fc, n=4096, f=220.0):
    """Une période de dent de scie adoucie par un filtre à fc (pour une note de fréquence f)."""
    k = np.arange(1, max(2, int(min(16000, fc * 4) / f)))
    a = 1 / k / np.sqrt(1 + (k * f / fc) ** 4)
    x = np.arange(n) / n
    return (a[:, None] * np.sin(PI2 * k[:, None] * x)).sum(axis=0)


def lis(tab, f, n, phase=0.0):
    p = (phase + np.arange(n) * f / SR) % 1.0 * len(tab)
    i = p.astype(int)
    k = p - i
    return tab[i % len(tab)] * (1 - k) + tab[(i + 1) % len(tab)] * k


def nappe(notes, d, sombre=700, clair=2600, ouvre=(0.0, 1.0), attaque=0.18, fin=0.5):
    """Accord tenu, large ; « ouvre » : part du son clair au début et à la fin."""
    n = int((d + fin) * SR)
    t, s = np.arange(n) / SR, np.zeros((2, n))
    k = np.interp(t, [0, d], ouvre)
    for m in notes:
        f = hz(m)
        ts, tc = table(sombre, f=f), table(clair, f=f)
        for v, pan in zip((-1, -0.5, 0, 0.5, 1), (-0.8, 0.45, 0, -0.45, 0.8)):
            g, ph = f * 2 ** (v * 7.5 / 1200), hasard.random()
            x = lis(ts, g, n, ph) * (1 - k) + lis(tc, g, n, ph) * k
            s[0] += x * np.cos((pan + 1) * np.pi / 4)
            s[1] += x * np.sin((pan + 1) * np.pi / 4)
    e = np.minimum(1, t / attaque) * np.clip((d + fin - t) / fin, 0, 1) ** 1.5
    return s * e / (5 * np.sqrt(len(notes))) * 0.9


def lame(m, d=0.55, dur=1.0, vite=7.0):
    """Lame de bois et de verre (modulation de fréquence) : l'instrument principal."""
    t, f = temps(d), hz(m)
    mod = np.sin(PI2 * 3.98 * f * t) * 1.5 * dur * np.exp(-t * 24) + np.sin(PI2 * 2 * f * t) * 0.35 * np.exp(-t * 9)
    return (np.sin(PI2 * f * t + mod) + 0.22 * np.sin(PI2 * 2 * f * t) * np.exp(-t * 6)) * np.exp(-t * vite) * np.minimum(1, t / 0.002) * np.clip((d - t) / 0.05, 0, 1)


def cloche(m, d=1.6):
    """Cloche douce : la voix des lettres."""
    t, f = temps(d), hz(m)
    x = np.sin(PI2 * f * t + 0.8 * np.sin(PI2 * 2.0 * f * t) * np.exp(-t * 7)) * np.exp(-t * 3.4)
    x += 0.30 * np.sin(PI2 * 3.01 * f * t) * np.exp(-t * 8) + 0.16 * np.sin(PI2 * 5.02 * f * t) * np.exp(-t * 14)
    return x * np.minimum(1, t / 0.003) * np.clip((d - t) / 0.2, 0, 1)


def basse(m, d=0.22, rond=False):
    t, f = temps(d + 0.05), hz(m)
    x = np.sin(PI2 * f * t) + (0.35 if rond else 0.9) * lis(table(430, f=f), f, len(t)) * np.exp(-t * (2 if rond else 7))
    return np.tanh(1.3 * x) * np.minimum(1, t / 0.006) * np.clip((d + 0.05 - t) / 0.05, 0, 1)


def caisse():
    t = temps(0.30)
    return np.tanh(1.8 * (np.sin(PI2 * np.cumsum(49 + 130 * np.exp(-t * 42)) / SR) * np.exp(-t * 10.5) + 0.20 * bande(bruit(len(t)), 900, 5200) * np.exp(-t * 210)))


def mains():
    t = temps(0.26)
    e = sum(np.where(t >= a, np.exp(-(t - a) * 130), 0) for a in (0, 0.011, 0.021)) * 0.6 + np.where(t >= 0.028, np.exp(-(t - 0.028) * 21), 0) * 0.55
    return np.stack([norme(bande(bruit(len(t)), 900, 6200) * e) for _ in range(2)])


def charley(ouvert=False):
    t = temps(0.24 if ouvert else 0.06)
    return norme(bande(bruit(len(t)), 7200, 14500) * np.exp(-t * (15 if ouvert else 85)) * np.clip((t[-1] - t) / 0.02, 0, 1))


def cymbale(d=2.0, envers=False):
    t = temps(d)
    x = np.stack([bande(bruit(len(t)), 2600, 12500) * np.exp(-t * 2.6) for _ in range(2)])
    return norme(x[:, ::-1] if envers else x)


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
piece, monde = Piste(), Piste()                         # dans la chambre / dans le monde de l'application
p, m = piece.pose, monde.pose

# 0 → 3 s : il fait défiler
for i, a in enumerate((0.34, 1.10, 1.86, 2.52)):
    p(a - 0.03, doigt(0.13 + 0.02 * (i % 2)), -15, 0.10)
    p(a + 0.10, tic(), -24, 0.10)
# 3 → 6 s : il tombe sur le mot
p(2.99, doigt(0.16), -14)
p(3.05, souffle(0.5, 1500, 500, 0.15), -26)
p(3.54, clic(), -21)
for a, f in ((4.28, 520), (5.09, 470), (5.39, 400)):   # les trois « ? »
    p(a, pop(f, f * 0.62, 0.13), -19, (-0.3, 0.35, -0.2)[int(a > 5) + int(a > 5.2)])
# 6 → 9 s : il soupire et s'affaisse
p(6.02, bande(souffle(0.9, 700, 420, 0.3), 200, 2400), -29, 0.2)
p(7.95, bande(souffle(0.8, 500, 300, 0.4), 120, 1800), -28, 0.2)
# 9 → 12,6 s : la caméra pivote, la mascotte sort de l'écran
p(8.98, souffle(0.95, 320, 900, 0.5), -25, -0.2)
p(9.50, gazouillis([(820, 1180), (1180, 1560)]), -27, -0.1)
p(9.72, souffle(0.64, 700, 5200, 0.97, 0.45), -25)
for i in range(9):
    p(10.20 + 0.035 * i + 0.02 * hasard.random(), bulle(230 + 60 * i, 620 + 140 * i, 0.09), -25 - 0.6 * i, 0.6 * hasard.random() - 0.3)
p(10.33, pop(300, 760, 0.16), -13)
p(10.33, eclosion(1.3), -13)
p(10.34, etincelles(1.1, 34), -21)
p(12.05, gazouillis([(1320, 1120)], 0.06) * 0.8, -36)
# 12,6 → 14,1 s : le saut
p(12.66, ressort(330, 0.28, -0.5), -25, -0.4)
p(13.00, ressort(240, 0.36, 1.1), -17, -0.35)
p(13.00, souffle(0.90, 420, 2900, 0.55), -13)
p(13.12, etincelles(0.8, 24, 3600, 9000, 1.0), -26)
p(13.85, tinte(1318, 0.8, 5), -20, 0.15)
p(13.85, choc(0.4, 52), -12, 0.1)
p(13.86, etincelles(0.5, 22), -22)
# 14,1 → 16 s : le plongeon
p(14.08, souffle(0.44, 3600, 700, 0.75), -17)
m(14.47, eclosion(1.5), -9)
m(14.47, souffle(0.5, 2600, 260, 0.12), -17)
for i in range(10):
    m(14.52 + 0.045 * i, bulle(300 + 40 * i, 900 + 90 * i, 0.08), -27, 0.9 * hasard.random() - 0.45)
m(14.55, montee(1.45), -15)
m(16.00, impact(1.8), -11)

# 16 → 22,5 s : les lettres
for i, a in enumerate((16.42, 16.67, 16.92, 17.17)):
    m(a - 0.10, souffle(0.16, 2600, 800, 0.7), -30, (0.5, 0.25, -0.1, -0.4)[i])
    m(a, choc(0.22, 66), -21, (0.5, 0.25, -0.1, -0.4)[i])
for i, a in enumerate((17.5, 18.0, 18.5, 19.0)):        # la mascotte rebondit de lettre en lettre
    m(a - 0.01, choc(0.25, 60), -19)
    m(a + 0.02, ressort(250 + 30 * i, 0.26, 0.9), -25)
    m(a, etincelles(0.35, 9), -29)
m(19.46, souffle(0.5, 600, 2200, 0.7), -23)
m(20.08, souffle(0.70, 1800, 6400, 0.9, 0.35), -27)
m(21.00, impact(1.6), -12)
m(21.00, etincelles(1.0, 30), -24)
m(21.20, pop(900, 620, 0.08), -25, 0.2)
m(21.35, pop(1050, 760, 0.08), -25, -0.2)
m(21.42, papier(0.30), -27)
m(21.50, pop(520, 300, 0.12), -22)
# 22,5 → 25 s : les leçons
m(22.34, souffle(0.5, 700, 3200, 0.55), -21)
for i in range(4):
    m(23.0 + 0.5 * i, pop(700 + 60 * i, 390 + 40 * i, 0.11), -20)
    m(23.0 + 0.5 * i, tinte((1175, 1319, 1480, 1760)[i], 0.5, 8), -29)
# 25 → 28,5 s : lire et répondre
m(24.84, souffle(0.5, 700, 3200, 0.55), -21)
for i in range(3):
    m(25.28 + 0.12 * i, tic(), -29, 0.3)
m(26.08, clic(), -17)
m(26.37, tinte(988), -22)
m(26.47, tinte(1319, 0.7), -24)
m(26.58, souffle(0.35, 600, 1900, 0.5), -28)
m(26.86, pop(640, 820, 0.09), -25, -0.3)
m(27.30, pop(760, 980, 0.09), -25, 0.3)
# 28,5 → 31,5 s : à voix haute
m(28.32, souffle(0.5, 700, 3200, 0.55), -22)
m(29.28, clic(), -17)
m(29.33, gazouillis([(620, 640), (930, 950)], 0.07), -28)
m(30.60, gazouillis([(930, 940), (1240, 1250)], 0.06), -28)
m(30.66, tinte(1175, 0.8), -23)
m(30.70, etincelles(0.6, 16), -28)
# 31,5 → 34,5 s : la série
m(31.34, souffle(0.5, 700, 3200, 0.55), -21)
for i in range(7):
    m(32.0 + 0.25 * i, pop(620 + 45 * i, 360 + 30 * i, 0.10), -24 + 0.7 * i, -0.45 + 0.15 * i)
m(33.50, souffle(0.5, 380, 1900, 0.2), -21)
m(33.50, etincelles(0.9, 26), -25)
m(33.72, tinte(1568, 0.4, 9), -25, -0.3)
m(33.88, tinte(2093, 0.5, 8), -27, 0.3)
# 34,5 → 36 s : le logo, puis retour
m(34.34, souffle(0.4, 700, 3000, 0.6), -22)
m(34.49, eclosion(1.4), -13)
m(34.52, etincelles(0.9, 26), -25)
m(35.36, montee(0.64, 300, 1800), -18)
p(35.99, eclosion(1.2), -12)
p(36.00, souffle(0.6, 3800, 380, 0.06), -18)
# 36 → 43 s : il lit
for i, a in enumerate((37.03, 37.15, 37.24, 37.36)):
    p(a, tic(), -31)
p(37.77, etincelles(0.8, 24), -25)
p(39.45, souffle(0.5, 900, 3600, 0.6), -28)
p(40.33, pop(460, 250, 0.16), -17)
p(40.36, etincelles(0.6, 16), -28)
p(42.34, souffle(0.35, 2200, 900, 0.4), -34)
effets = Piste()
effets.x = resonne(piece.x, salle(0.42, 250, 5200, 0.004), -13) + resonne(monde.x, salle(1.5, graine=8), -12)

# ------------------------------------------------------------------ musique (120 BPM : un temps = 0,5 s)
D9, A_C, G9, BM, ASUS, LA = (50, 57, 62, 64, 66), (49, 57, 61, 64, 69), (43, 55, 59, 62, 69), (47, 54, 57, 62, 66), (45, 52, 57, 62, 64), (45, 52, 57, 61, 64)
LETTRES = (69, 74, 76, 78)                              # la, ré, mi, fa# : une note par lettre
accords = [(16, 2, D9), (18, 2, A_C), (20, 1, G9), (21, 1, D9), (22, 2, BM), (24, 2, G9), (26, 2, D9), (28, 2, ASUS), (30, 1, G9), (31, 1, LA),
           (32, 1, D9), (33, 1, BM), (34, 1, G9), (35, 1, LA)]
accord = lambda t: next(a for d, l, a in reversed(accords) if t >= d - 1e-6)
tenus, notes, graves, rythme, libre = Piste(), Piste(), Piste(), Piste(), Piste()
CLARTE = ([0, 16, 18, 20, 21, 24, 28, 28.5, 31, 32, 36], [0.05, 0.10, 0.25, 0.55, 0.55, 0.65, 0.65, 0.15, 0.55, 0.85, 1.0])
clarte = lambda t: float(np.interp(t, *CLARTE))

# la mascotte apporte les premières notes
libre.pose(10.34, nappe(D9[1:], 2.3, ouvre=(0.25, 0.05), attaque=0.05, fin=0.7), -15)
for i, n in enumerate((74, 78, 81, 86)):
    libre.pose(10.34 + 0.07 * i, cloche(n), -20, -0.3 + 0.2 * i)
libre.pose(13.86, cloche(86, 1.2), -18, 0.2)
libre.pose(14.50, nappe(G9, 1.5, 300, 3800, (0.0, 0.9), 1.2, 0.08), -12)
# il essaie de lire : les notes butent
libre.pose(3.30, cloche(69, 0.8), -24)
libre.pose(4.18, cloche(69, 0.7), -25)
libre.pose(4.93, cloche(69, 0.6), -25)
libre.pose(5.05, cloche(74, 0.5), -26)
libre.pose(5.36, cloche(68, 0.9), -24)
libre.pose(5.44, cloche(67, 0.9), -25)

for d, l, a in accords:
    fin = 0.10 if d == 20 else 0.16
    tenus.pose(d, nappe(a, l, ouvre=(clarte(d), clarte(d + l)), attaque=0.03 if d in (16, 21, 32) else 0.06, fin=fin), -10.5)
# basse : ronde au début, rebondissante ensuite
for d, l, a in accords:
    r = a[0] - (12 if a[0] >= 47 else 0)
    if d < 21 or 28 <= d < 32:
        graves.pose(d, basse(r + 12 if r < 33 else r, l - 0.06, True), -13 if d < 28 else -16)
    else:
        for k in range(int(l * 4)):
            if k % 2 or k % 8 == 0:
                graves.pose(d + 0.25 * k, basse(r + (12 if k % 8 in (3, 7) else 0), 0.19), -12)
# lames : discrètes, puis arpège en doubles croches
for k in range(16, 40):                                 # 16 → 20 s, à contretemps
    t = 16 + 0.25 * (k - 16)
    if t < 20 and (k % 2 or t >= 18):
        a = accord(t)
        notes.pose(t, lame(a[1 + (k * 3) % 4] + 12, 0.3, 0.5, 13), -24 + 1.2 * (t - 16), 0.45 if k % 4 < 2 else -0.45)
MOTIF = (0, 2, 4, 3, 1, 3, 4, 2, 0, 3, 2, 4, 1, 4, 3, 2)
for k in range(int((36 - 20) * 8)):
    t = 20 + 0.125 * k
    if 20.75 <= t < 21 or t >= 35.75:
        continue
    a = accord(t)
    calme = 28 <= t < 31.5
    if calme and k % 4:
        continue
    oct_ = 12 if not (t >= 32 and k % 8 >= 4) else 24
    v = {True: -25.5, False: -22 if t < 21 else -20.5 if t < 28 else -18.5}[calme] + (1.8 if k % 4 == 0 else 0) - (1.5 if k % 2 else 0)
    notes.pose(t, lame(a[MOTIF[k % 16]] + oct_, 0.42, 0.45 + 0.6 * clarte(t), 9), v, 0.55 * np.sin(k * 1.9))
# la mélodie des lettres
for i, n in enumerate(LETTRES):
    libre.pose(16.42 + 0.25 * i, cloche(n, 1.0), -20, 0.45 - 0.3 * i)
    libre.pose(17.5 + 0.5 * i, cloche(n + 12, 1.5), -16.5)
    libre.pose(17.5 + 0.5 * i, lame(n, 0.5), -19)
for i, n in enumerate(LETTRES):                         # le fil de lumière les relie
    libre.pose(20.14 + 0.17 * i, cloche(n, 0.9), -18, 0.5 - 0.33 * i)
for n in (74, 81, 86, 90):
    libre.pose(21.0, cloche(n, 2.0), -18, 0.15 * (n - 82) / 4)
for i, n in enumerate((74, 76, 78, 81)):                # un niveau validé, une note de plus
    libre.pose(23.0 + 0.5 * i, cloche(n + 12, 1.0), -20.5, -0.35)
for a, n in ((26.37, 81), (26.47, 86), (30.66, 78), (30.74, 81), (30.82, 86)):
    libre.pose(a, cloche(n, 1.2), -20)
for i, n in enumerate((74, 76, 78, 81, 83, 86, 90)):    # un jour de plus, une note plus haute
    libre.pose(32.0 + 0.25 * i, cloche(n, 1.0), -23 + 1.0 * i, -0.45 + 0.15 * i)
    libre.pose(32.0 + 0.25 * i, lame(n, 0.4), -25 + 1.0 * i)
for i, n in enumerate(LETTRES + (81,)):
    libre.pose(34.5 + 0.125 * i, cloche(n + 12, 1.6), -18, -0.3 + 0.15 * i)
# batterie
coups = [16 + 0.5 * k for k in range(9)] + [21 + 0.5 * k for k in range(14)] + [28.0, 30.0, 31.0, 31.5] + [32 + 0.5 * k for k in range(7)]
for c in coups:
    rythme.pose(c, caisse(), np.interp(c, [16, 20, 21, 28, 28.1, 31, 32], [-15, -11.5, -9.5, -9.5, -17, -14, -8.5]))
for k in range(7):
    rythme.pose(21.5 + k, mains(), -15.5)
for c in (32.5, 33.5, 34.5):
    rythme.pose(c, mains(), -15.5)
for k in range(int((28 - 18) * 4)):                     # charleston à contretemps, puis en continu
    t = 18 + 0.25 * k
    if not 20.5 <= t < 21 and (k % 2 or t >= 22):
        rythme.pose(t, charley(), (-25 if t < 21 else -20.5) - (0 if k % 2 else 6), 0.25)
for k in range(28):
    t = 32 + 0.125 * k
    rythme.pose(t, charley(k % 4 == 2), -21 if k % 4 == 2 else -27 + (k % 2 == 0), 0.3 if k % 2 else -0.15)
for k in range(12):                                     # roulement qui relance la fin
    t = 31 + (0.125 * k if k < 4 else 0.5 + 0.0625 * (k - 4))
    rythme.pose(t, mains(), -31 + 1.0 * k)
rythme.pose(20.0, cymbale(1.0, True), -21)
rythme.pose(21.0, cymbale(1.8), -23)
rythme.pose(31.0, cymbale(1.0, True), -20)
rythme.pose(32.0, cymbale(2.2), -21)
libre.pose(31.0, montee(1.0, 290, 1175), -25)
libre.pose(34.5, cymbale(1.5), -26)
# retour dans la chambre : l'accord s'éteint, puis le mot se lit d'un trait
libre.pose(36.0, nappe(D9, 0.5, ouvre=(0.6, 0.0), attaque=0.01, fin=1.3), -13)
for a, n in zip((37.03, 37.15, 37.24, 37.36), LETTRES):
    libre.pose(a, cloche(n, 1.2), -19)
for n in (74, 78, 81):
    libre.pose(37.77, cloche(n, 2.0), -20, (n - 78) * 0.1)
for d, l, a, ou in ((37.77, 1.7, D9, 0.25), (39.5, 1.4, G9, 0.35), (40.9, 1.3, D9, 0.25)):
    libre.pose(d, nappe(a, l, ouvre=(ou * 0.4, ou), attaque=0.25, fin=0.5), -18.5)
for i, n in enumerate((81, 86, 90)):
    libre.pose(39.48 + 0.12 * i, cloche(n, 1.5), -23, -0.3 + 0.3 * i)
for a, n in ((40.36, 78), (40.44, 86), (41.4, 81), (41.65, 78), (41.9, 74)):
    libre.pose(a, cloche(n, 1.3), -23.5)

# la grosse caisse fait respirer le reste
creux = np.ones(tenus.x.shape[1])
for c in coups:
    i, u = int(c * SR), temps(0.42)
    creux[i:i + len(u)] = np.minimum(creux[i:i + len(u)], 1 - (0.30 if c < 21 or 28 <= c < 32 else 0.62) * np.exp(-((u / 0.15) ** 2)) * np.minimum(1, u / 0.004))
echo = np.zeros_like(notes.x)                           # écho des lames : une croche pointée, d'un côté puis de l'autre
e = int(0.375 * SR)
for k, g in enumerate((0.34, 0.16, 0.07), 1):
    s = notes.x if k % 2 == 0 else notes.x[::-1]
    echo[:, k * e:] += g * s[:, :-k * e]
plaque = salle(1.9, 260, 7800, 0.018, 5)
musique = Piste()
musique.x = resonne(tenus.x * creux, plaque, -15) + graves.x * creux + resonne((notes.x + echo) * (0.35 + 0.65 * creux), plaque, -12) + resonne(rythme.x, plaque, -21) + resonne(libre.x, plaque, -11)
# la tension retombe net sur le retour au réel
musique.x *= np.interp(np.arange(musique.x.shape[1]) / SR, [0, 42.1, 42.8], [1, 1, 0])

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
    """0 → 1 quand une voix parle : montée en 60 ms (un peu d'avance), descente en 300 ms."""
    b = SR // 200
    n = x.shape[1] // b
    r = np.sqrt((x[:, : n * b].reshape(2, n, b) ** 2).mean(axis=(0, 2)))
    k = np.clip((20 * np.log10(r + 1e-9) + 44) / 14, 0, 1)
    k = np.maximum.reduce([np.roll(k, -d) for d in range(0, 14)])
    for i in range(1, n):
        k[i] = max(k[i], k[i - 1] - 1 / 60) if k[i] < k[i - 1] else min(k[i], k[i - 1] + 1 / 12)
    return np.interp(np.arange(x.shape[1]), np.arange(n) * b, k)


parle = presence(seche)
M_DB, E_DB = -4.5, 2.0                                  # niveaux généraux de la musique et des effets
musique.x -= 0.6 * parle * np.stack([bande(c, 800, 4600) for c in musique.x])      # la musique libère d'abord la zone des mots…
musique.x *= 10 ** ((M_DB - 11.0 * parle) / 20)                                         # … puis s'efface
effets.x *= 10 ** ((E_DB - 4.0 * parle) / 20)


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
complet = fixe + musique.x[:, :N] * bords


def finalise(x, f, cible):
    """Ramène à la sonie voulue, limite et écrit ; rend le gain appliqué."""
    g = 1.0
    for _ in range(3):
        ecrit(f, limite(x * g))
        g *= 10 ** ((cible - sonie(f)[0]) / 20)
    ecrit(f, limite(x * g))
    return g


gain = finalise(complet, ICI / "mixage.wav", CIBLE_LUFS)
finalise(fixe, ICI / "mixage-sans-musique.wav", CIBLE_LUFS - 1.5)
for f in ("mixage", "mixage-sans-musique"):
    print(f"{f:22s} sonie {sonie(ICI / f'{f}.wav')[0]:.1f} LUFS, crête {sonie(ICI / f'{f}.wav')[1]:.1f} dBTP, dynamique {sonie(ICI / f'{f}.wav')[2]:.1f} LU")
if "--pistes" in sys.argv:
    (ICI / "pistes").mkdir(exist_ok=True)
    for nom, q in (("voix", voix), ("effets", effets), ("musique", musique), ("ambiance", ambiance)):
        ecrit(ICI / "pistes" / f"{nom}.wav", q.x[:, :N] * bords * gain * 0.7)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(ICI / "pistes" / f"{nom}.wav"), str(ICI / "pistes" / f"{nom}.flac")], check=True)
        (ICI / "pistes" / f"{nom}.wav").unlink()
if "--mesures" in sys.argv:                             # écart voix / reste (300 à 5000 Hz) pendant chaque réplique, puis niveaux par seconde
    for v in SC["voix"]:
        i = int(v["debut"] * SR)
        k = np.abs(seche[:, i:i + int(1.8 * SR)]).max(axis=0)
        actif = np.convolve(k > 0.02, np.ones(960) / 960, "same") > 0.05
        q = [np.sqrt((np.stack([bande(c, 300, 5000) for c in z.x[:, i:i + len(k)]])[:, actif] ** 2).mean()) for z in (voix, musique, effets)]
        print(f"{v['id']:18s} voix/musique {20 * np.log10(q[0] / (q[1] + 1e-9)):6.1f} dB   voix/effets {20 * np.log10(q[0] / (q[2] + 1e-9)):6.1f} dB")
    print("  s   voix  effets musique ambiance")
    for s in range(int(DUREE)):
        print(f"{s:3d} " + " ".join(f"{20 * np.log10(np.sqrt((q.x[:, s * SR:(s + 1) * SR] ** 2).mean()) * gain + 1e-6):7.1f}" for q in (voix, effets, musique, ambiance)))
