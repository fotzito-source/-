#!/usr/bin/env python3
"""Voix provisoires de la vidéo POV, générées avec Cartesia puis mises au même niveau.

    export CARTESIA_API_KEY=…                # jamais écrite dans un fichier du dépôt
    python3 voix/voix.py --liste             # textes, voix et réglages
    python3 voix/voix.py masc-1-viens        # régénère une réplique (garder une copie : chaque essai est différent)
    python3 voix/voix.py --tout              # régénère tout

Pour remplacer une voix par un vrai enregistrement : déposer le fichier sous le même nom dans ce dossier
(WAV mono, 48 kHz), puis l'ajuster avec  python3 voix/voix.py --niveau moi-2-soupir
Le moment où chaque réplique démarre se règle dans scenario.json (« debut », « cales »).
"""
import json
import os
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
SR, NIVEAU = 48000, -18.0                              # niveau commun : −18 dBFS efficace
MODELE, VERSION = "sonic-3.6", "2025-04-16"
VOIX = {
    "moi": ("ce74c4da-4aee-435d-bc6d-81d1a9367e12", "fr"),       # Marc : le personnage, en attendant ta vraie voix
    "mascotte": ("c9f95851-235c-458c-acfb-67cdb2558538", "fr"),  # Solène : la voix déjà choisie pour le spot Nuraq
    "arabe": ("98bf39ce-b44a-49d7-9794-fb9a9329fd11", "ar"),     # Rania : nom des lettres et mot en arabe
}
# identifiant : (voix, texte prononcé, vitesse, émotion). Le texte prononcé peut différer du texte affiché.
TEXTES = {
    "moi-1-begaie": ("moi", "Ki… ka… kit… euh…", 0.9, "hesitant"),
    "moi-2-soupir": ("moi", "Aaah… j'aimerais trop apprendre à lire l'arabe.", 1.0, "resigned"),
    "masc-1-viens": ("mascotte", "Tu veux apprendre ? Viens, je te montre !", 1.0, "enthusiastic"),
    "masc-2-hop": ("mascotte", "Hop !", 1.0, "excited"),
    "masc-3-lettres": ("mascotte", "D'abord, les lettres.", 1.05, "enthusiastic"),
    "masc-4-assemble": ("mascotte", "Tu les assembles…", 1.05, "curious"),
    "masc-5-lecons": ("mascotte", "Des leçons courtes, pas à pas.", 1.05, "enthusiastic"),
    "masc-6-exercice": ("mascotte", "Tu lis, tu réponds, et on t'explique.", 1.05, "enthusiastic"),
    "masc-7-voix-haute": ("mascotte", "Tu t'entraînes à voix haute.", 1.05, "enthusiastic"),
    "moi-4-micro": ("moi", "Kitâb.", 1.0, "content"),
    "masc-8-serie": ("mascotte", "Et tu avances, un jour après l'autre.", 1.05, "enthusiastic"),
    "moi-3-relit": ("moi", "Kitâb… livre !", 1.0, "proud"),
    "masc-9-lien": ("mascotte", "Nouraq. Lien en bio !", 1.0, "happy"),
}
# les lettres sont dites d'un seul tenant, puis découpées aux silences : isolées, elles étaient mal prononcées
LETTRES = ("arabe", "كَافْ. تَاءْ. أَلِفْ. بَاءْ. كِتَابْ.", 0.95, None)
MORCEAUX = ["ar-kaf", "ar-ta", "ar-alif", "ar-ba", "ar-kitab"]
# sauf « tâ' » : dans la série, son « t » est trop mou. On le dit quatre fois et on garde l'attaque la plus nette
REPETES = {"ar-ta": ("arabe", "تَاءْ. تَاءْ. تَاءْ. تَاءْ.", 0.95, None)}


def genere(voix, texte, vitesse, emotion):
    ident, langue = VOIX[voix]
    reglages = {"speed": vitesse, "volume": 1.0, **({"emotion": emotion} if emotion else {})}
    corps = {"model_id": MODELE, "transcript": texte, "voice": {"mode": "id", "id": ident}, "language": langue,
             "output_format": {"container": "wav", "encoding": "pcm_s16le", "sample_rate": SR}, "generation_config": reglages}
    r = urllib.request.Request("https://api.cartesia.ai/tts/bytes", json.dumps(corps).encode(),
                               {"X-API-Key": os.environ["CARTESIA_API_KEY"], "Cartesia-Version": VERSION, "Content-Type": "application/json"})
    try:
        b = urllib.request.urlopen(r, timeout=60).read()
    except urllib.error.HTTPError as e:
        sys.exit(f"Cartesia a répondu {e.code} : {e.read()[:200]!r}")
    i = b.find(b"data") + 8
    return np.frombuffer(b[i:len(b) - (len(b) - i) % 2], np.int16).astype(float) / 32768


def actif(x, seuil=0.03):
    """Échantillons où la voix parle."""
    e = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, "same"))
    return e > max(e.max() * seuil, 1e-3)


def ecrit(nom, x):
    a = np.nonzero(actif(x))[0]
    x = x[max(0, a[0] - 2400):a[-1] + 7200]            # 50 ms avant, 150 ms après
    x = x * 10 ** (NIVEAU / 20) / np.sqrt((x[actif(x)] ** 2).mean())
    x *= min(1, 0.97 / np.abs(x).max())
    f = np.minimum(1, np.minimum(np.arange(len(x)) / 240, (len(x) - np.arange(len(x))) / 2400))
    with wave.open(str(ICI / f"{nom}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * f * 32767).astype(np.int16).tobytes())
    print(f"{nom} : {len(x) / SR:.2f} s")


def decoupe(x):
    """Coupe aux quatre silences les plus longs."""
    a = actif(x)
    bords = np.nonzero(np.diff(a.astype(int)))[0]
    silences = sorted(((bords[i + 1] - bords[i], (bords[i] + bords[i + 1]) // 2) for i in range(1, len(bords) - 1, 2)), reverse=True)[:4]
    c = [0, *sorted(m for _, m in silences), len(x)]
    return [x[c[i]:c[i + 1]] for i in range(5)]


def plus_nette(x):
    """Parmi les répétitions d'un même son, celle dont la consonne ressort le plus avant la voyelle."""
    b = np.nonzero(np.diff(actif(x).astype(int)))[0]
    zones = [[b[0], b[1]]]
    for d, f in zip(b[2::2], b[3::2]):
        if d - zones[-1][1] < 5760:                     # moins de 120 ms de silence : même son
            zones[-1][1] = f
        else:
            zones.append([d, f])

    def attaque(d, f):
        q = x[max(0, d - 4800):f]
        rms = lambda s: np.sqrt((s[:len(s) // 240 * 240].reshape(-1, 240) ** 2).mean(1))
        aigu, tout = rms(np.diff(q, 2, prepend=[0, 0])), rms(q)
        voyelle = int(np.argmax(tout > tout.max() * 0.35))
        return aigu[max(0, voyelle - 12):voyelle].max() / tout.max()

    d, f = max((z for z in zones if z[1] - z[0] > 4800), key=lambda z: attaque(*z))
    return x[max(0, d - 4800):f + 7200]


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or "--liste" in args:
        for k, (v, t, s, e) in {**TEXTES, "ar-*": LETTRES, **REPETES}.items():
            print(f"{k:18s} {v:9s} ×{s:<5} {e or '—':13s} {t}")
    elif args[0] == "--niveau":
        for nom in args[1:]:
            with wave.open(str(ICI / f"{nom}.wav")) as w:
                assert w.getframerate() == SR and w.getnchannels() == 1 and w.getsampwidth() == 2, "attendu : WAV mono, 48 kHz, 16 bits"
                ecrit(nom, np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768)
    else:
        noms = [*TEXTES, *MORCEAUX] if "--tout" in args else args
        for nom in (n for n in noms if n in TEXTES):
            ecrit(nom, genere(*TEXTES[nom]))
        for nom in (n for n in noms if n in REPETES):
            ecrit(nom, plus_nette(genere(*REPETES[nom])))
        if set(noms) & set(MORCEAUX) - set(REPETES):
            for nom, x in zip(MORCEAUX, decoupe(genere(*LETTRES))):
                if nom in noms and nom not in REPETES:
                    ecrit(nom, x)
