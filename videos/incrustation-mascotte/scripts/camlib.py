"""Lecture de la reconstruction COLMAP + outils géométriques communs (projection, triangulation, plans)."""
import os
import json
import pathlib

import cv2
import numpy as np

ROOT = pathlib.Path(os.environ.get('PROJET','.'))


class Track:
    """Caméras par image. Convention OpenCV : x_cam = R X + t, pixels de l'image de travail (1080x1920)."""

    def __init__(self, K, dist, R, t, size=(1080, 1920), valid=None):
        self.K, self.dist, self.R, self.t = np.asarray(K, float), np.asarray(dist, float), np.asarray(R, float), np.asarray(t, float)
        self.size = size
        self.n = len(self.R)
        self.valid = np.ones(self.n, bool) if valid is None else np.asarray(valid, bool)

    # -- entrées/sorties -------------------------------------------------
    def save(self, path):
        json.dump(dict(K=self.K.tolist(), dist=self.dist.tolist(), R=self.R.tolist(), t=self.t.tolist(),
                       size=self.size, valid=self.valid.tolist()), open(path, 'w'))

    @staticmethod
    def load(path):
        d = json.load(open(path))
        return Track(d['K'], d['dist'], d['R'], d['t'], tuple(d['size']), d['valid'])

    # -- géométrie -------------------------------------------------------
    def Kf(self, f):
        """Matrice interne de l'image f (la focale peut varier par image)."""
        return self.K if self.K.ndim == 2 else self.K[f]

    def center(self, f):
        return -self.R[f].T @ self.t[f]

    def project(self, X, f):
        X = np.atleast_2d(np.asarray(X, float))
        uv, _ = cv2.projectPoints(X.reshape(-1, 1, 3), cv2.Rodrigues(self.R[f])[0], self.t[f], self.Kf(f), self.dist)
        z = (X @ self.R[f].T + self.t[f])[:, 2]
        return uv.reshape(-1, 2), z

    def ray(self, uv, f):
        """Origine et direction (monde) du rayon passant par le pixel uv."""
        uv = np.atleast_2d(np.asarray(uv, float))
        n = cv2.undistortPoints(uv.reshape(-1, 1, 2), self.Kf(f), self.dist).reshape(-1, 2)
        d = np.c_[n, np.ones(len(n))] @ self.R[f]
        return self.center(f), d / np.linalg.norm(d, axis=1, keepdims=True)

    def on_plane(self, uv, f, z=0.0):
        """Intersection du rayon avec le plan horizontal de hauteur z (repère aligné sur le bureau)."""
        o, d = self.ray(uv, f)
        s = (z - o[2]) / d[:, 2]
        return o + d * s[:, None]

    def triangulate(self, obs):
        """obs : liste (image, (u, v)). Moindres carrés non linéaires sur l'erreur de reprojection."""
        A, b = np.zeros((3, 3)), np.zeros(3)
        for f, uv in obs:
            o, d = self.ray(uv, f)
            P = np.eye(3) - np.outer(d[0], d[0])
            A += P
            b += P @ o
        X = np.linalg.solve(A, b)
        from scipy.optimize import least_squares
        fun = lambda x: np.concatenate([self.project(x, f)[0][0] - np.asarray(uv) for f, uv in obs])
        r = least_squares(fun, X)
        return r.x, np.sqrt(np.mean(r.fun ** 2) * 2)


def fit_plane(P, thr, iters=2000, seed=0):
    """RANSAC puis moindres carrés. Renvoie (n, d) avec n.x + d = 0 et le masque des points retenus."""
    P = np.asarray(P, float)
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(iters):
        a, b, c = P[rng.choice(len(P), 3, replace=False)]
        n = np.cross(b - a, c - a)
        l = np.linalg.norm(n)
        if l < 1e-12:
            continue
        n /= l
        m = np.abs(P @ n - n @ a) < thr
        if best is None or m.sum() > best.sum():
            best = m
    for _ in range(3):
        c = P[best].mean(0)
        n = np.linalg.svd(P[best] - c)[2][2]
        best = np.abs((P - c) @ n) < thr
    return n, -n @ c, best
