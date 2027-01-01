#!/usr/bin/env python3
"""Transforme les images rendues en petits fichiers vidéo, gardés dans le dépôt (plans/).

    python emballe.py                 # tous les plans complets
    python emballe.py 3-apparition    # un seul

Le montage peut alors être refait sans relancer Blender (une heure de calcul). Les plans pleins deviennent des MP4,
les plans transparents (trou de l'écran, lettres, mascotte détourée) des WebM avec couche alpha.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter

PROJET = Path(__file__).resolve().parent.parent
RENDU, PLANS = PROJET / "rendu", PROJET / "plans"
SC = json.loads((PROJET / "scenario.json").read_text())
ATTENDU = {p["id"]: round((p["a"] - p["de"]) * SC["fps"]) for p in SC["plans"] if p["cadre"] != "motion"}
ATTENDU |= {"5-lettres": 195, "m-saute": 15, "m-explique": 30, "m-ecoute": 30, "m-joie": 15, "m-salut": 30}

# sans ces options, ffmpeg tronque au lieu d'arrondir et l'image s'assombrit un peu à chaque conversion
EXACT = ":flags=accurate_rnd+full_chroma_int+full_chroma_inp+bicubic"


def deborde(f):
    """Étale les couleurs sous les zones transparentes : sans cela, la compression noircit les bords."""
    im = np.asarray(Image.open(f).convert("RGBA")).astype(np.float32)
    a = im[..., 3:] / 255
    if a.min() > 0.999:
        return im.astype(np.uint8).tobytes()
    c, fond = im[..., :3] * a, None
    for r in (121, 41, 13, 5):                            # du plus large au plus serré
        p = uniform_filter(a[..., 0], r)[..., None]
        q = np.stack([uniform_filter(c[..., k], r) for k in range(3)], -1) / np.maximum(p, 1e-4)
        k = np.clip(p * 40, 0, 1)
        fond = q if fond is None else fond * (1 - k) + q * k
    k = np.clip(a * 8, 0, 1)
    rgb = im[..., :3] * k + fond * (1 - k)
    return np.concatenate([np.clip(rgb, 0, 255), im[..., 3:]], -1).astype(np.uint8).tobytes()


def emballe(nom):
    fs = sorted((RENDU / nom).glob("f*.*"))
    if len(fs) < ATTENDU[nom]:
        return f"{nom:14s} incomplet : {len(fs)}/{ATTENDU[nom]}"
    fps = ["-framerate", str(SC["fps"])]
    if fs[0].suffix == ".jpg":
        out = PLANS / f"{nom}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", *fps, "-i", str(RENDU / nom / "f%05d.jpg"), "-c:v", "libx264", "-preset", "slow", "-crf", "15",
                        "-pix_fmt", "yuv420p", "-vf", "scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv" + EXACT, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-movflags", "+faststart", str(out)], check=True)
    else:
        out = PLANS / f"{nom}.webm"
        w, h = Image.open(fs[0]).size
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", *fps, "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
                              "-crf", "16", "-b:v", "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "3", "-vf", "scale=out_range=tv:out_color_matrix=bt709" + EXACT,
                              "-colorspace", "bt709", "-auto-alt-ref", "0", str(out)], stdin=subprocess.PIPE)
        for f in fs:
            p.stdin.write(deborde(f))
        p.stdin.close()
        if p.wait():
            return f"{nom} : échec"
    return f"{nom:14s} {len(fs)} images → {out.name}, {out.stat().st_size / 1e6:.1f} Mo"


if __name__ == "__main__":
    PLANS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(emballe, sys.argv[1:] or list(ATTENDU)):
            print(r, flush=True)
