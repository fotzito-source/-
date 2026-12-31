"""Réglages de l'assemblage final, mesurés sur la vraie vidéo."""
import numpy as np, cv2
# voile : les noirs réels sont un peu relevés quand la lumière de l'écran entre dans l'objectif (valeurs linéaires, avant exposition)
VOILE=[(0,(.018,.0135,.016)),(24,(.0205,.0150,.0178)),(66,(.0200,.0150,.0190)),(72,(.0155,.0130,.0145)),(78,(.0115,.0105,.0115)),(84,(.0045,.0030,.0040)),(90,(.0023,.0009,.0016)),(96,(0,0,0)),(285,(0,0,0))]
HALO=(.04,.01)      # lueur des yeux et des oreillettes : serrée (4 px), large (24 px)
# adoucissement final, en pixels 1080p : il suit la netteté des vrais objets, qui change avec la mise au point et le mouvement
FLOU=[(0,.45),(30,.45),(44,.75),(60,.9),(104,.9),(116,.55),(140,.5),(148,.85),(176,.85),(190,.65),(222,.6),(250,.55),(264,.45),(274,.75),(285,.9)]
BORD=48             # fondu au bord de la zone d'ombre, en pixels 1080p
def flou(f): return float(np.interp(f,*zip(*FLOU)))
BLANC=.75           # une lumière très forte vire au blanc, comme dans un vrai capteur (yeux, anneaux, reflets)
def nettoie(C):
    """passe des ombres : retire les points isolés (bruit de calcul sur les surfaces très sombres)"""
    C=np.nan_to_num(C,nan=1.0).astype(np.float32); m=np.stack([cv2.medianBlur(np.ascontiguousarray(C[...,c]),3) for c in range(3)],-1); d=np.abs(C-m).max(-1,keepdims=True); return np.where(d>.04,m,C)
def voile(f): k=[a for a,_ in VOILE]; return np.array([np.interp(f,k,[v[c] for _,v in VOILE]) for c in range(3)],np.float32)
def capteur(x,a=.80,blanc=BLANC):
    """hautes lumières : la teinte est gardée jusqu'à la saturation, puis le coeur devient blanc"""
    m=x.max(-1,keepdims=True); t=np.where(m>a,a+(1-a)*np.tanh((m-a)/(1-a)*.85),m); y=x*(t/np.maximum(m,1e-6)); w=np.clip((m-.9)/1.6,0,1); w=w*w*(3-2*w)*blanc
    return (y+(t-y)*w).astype(np.float32)
