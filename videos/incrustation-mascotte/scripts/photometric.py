"""Suit l'exposition et la balance des blancs automatiques de l'iPhone.

Chaque point 3D de la reconstruction est un petit capteur : posé sur une surface mate et fixe, sa couleur ne devrait pas
changer d'une image à l'autre. Si elle change, c'est l'iPhone qui a réglé son exposition. On résout donc, par canal,
    log(couleur du point p dans l'image f) = a_p + g_f
et g_f devient la courbe de gain à appliquer à la 3D."""
import cv2
import numpy as np
import pycolmap

from camlib import *

cv2.setNumThreads(1)


def srgb_to_lin(c):
    c = np.asarray(c, np.float32)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def solve(rec, names_to_idx, n, lo=.02, hi=.80, iters=40, min_len=8):
    obs_p, obs_f, obs_c = [], [], []
    pid = {}
    for im in rec.images.values():
        f = names_to_idx[im.name]
        img = cv2.imread(str(ROOT / 'room/f1080' / im.name))
        img = cv2.GaussianBlur(img, (0, 0), 2.0)[:, :, ::-1].astype(np.float32) / 255
        pts = [(p.xy, p.point3D_id) for p in im.points2D if p.has_point3D()]
        if not pts:
            continue
        xy = np.array([p[0] for p in pts], np.float32)
        c = cv2.remap(img, xy[:, 0].reshape(-1, 1) - .5, xy[:, 1].reshape(-1, 1) - .5, cv2.INTER_LINEAR).reshape(-1, 3)
        obs_p += [pid.setdefault(p[1], len(pid)) for p in pts]
        obs_f += [f] * len(pts)
        obs_c.append(c)
    P, F, C = np.array(obs_p), np.array(obs_f), srgb_to_lin(np.concatenate(obs_c))
    ok = (C.min(1) > lo) & (C.max(1) < hi)
    P, F, C = P[ok], F[ok], np.log(C[ok])
    cnt = np.bincount(P, minlength=len(pid))
    k = cnt[P] >= min_len
    P, F, C = P[k], F[k], C[k]
    g = np.zeros((n, 3))
    a = np.zeros((len(pid), 3))
    w = np.ones((len(P), 1))
    for _ in range(iters):
        ww = np.maximum(np.bincount(P, w[:, 0], minlength=len(pid)), 1e-9)
        for c in range(3):
            a[:, c] = np.bincount(P, w[:, 0] * (C[:, c] - g[F, c]), minlength=len(pid)) / ww
        wf = np.maximum(np.bincount(F, w[:, 0], minlength=n), 1e-9)
        for c in range(3):
            g[:, c] = np.bincount(F, w[:, 0] * (C[:, c] - a[P, c]), minlength=n) / wf
        g -= g.mean(0)
        r = C - a[P] - g[F]
        s = np.abs(r).max(1)
        w = (1 / (1 + (s / .08) ** 2))[:, None]
    return g, np.bincount(F, minlength=n), r, w[:, 0]


if __name__ == '__main__':
    import sys
    rec = pycolmap.Reconstruction(sys.argv[1])
    idx = {f'{i + 1:04d}.jpg': i for i in range(286)}
    g, cnt, r, w = solve(rec, idx, 286)
    np.save(ROOT / 'sfm/gain_raw.npy', g)
    print('observations par image (min/médiane)', cnt[cnt > 0].min() if (cnt > 0).any() else 0, np.median(cnt), 'images sans mesure', int((cnt == 0).sum()))
    print('résidu médian (log)', np.median(np.abs(r)).round(4), ' ~', round(100 * float(np.median(np.abs(r))), 1), '%')
    e = np.exp(g)
    print('gain R', e[::20, 0].round(3)); print('gain G', e[::20, 1].round(3)); print('gain B', e[::20, 2].round(3))
    print('écart exposition (max/min, vert) :', round(float(e[:, 1].max() / e[:, 1].min()), 2), '| dérive R/B (max/min) :', round(float((e[:, 0] / e[:, 2]).max() / (e[:, 0] / e[:, 2]).min()), 2))
