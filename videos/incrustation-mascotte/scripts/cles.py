"""Vérifie des positions clés : place dans l'image, taille, distance aux vrais objets, netteté."""
import numpy as np, bpy, geo, sys; from camlib import Track
from mathutils.bvhtree import BVHTree
np.set_printoptions(suppress=True,linewidth=200); tr=Track.load('sfm/world.json'); fo=np.load('sfm/focus.npz')['D']
V,F=[],[]
for g in geo.tout():
    b=len(V); V+=[tuple(v) for v in g['V']]; F+=[tuple(int(i)+b for i in f) for f in g['F']]
b=len(V); V+=[(-700,-425,0),(900,-425,0),(900,330,0),(-700,330,0)]; F.append((b,b+1,b+2,b+3)); bvh=BVHTree.FromPolygons(V,F)
# gabarit de la mascotte (100 mm) : tête, corps, main, livre  (x droite, y profondeur, z haut ; face vers -y)
GAB=[((2,0,21),35),((0,3,-12),22),((0,5,-38),11),((-38,-25,2),14),((22,-25,-22),18),((37,-10,-22),14)]
def infos(f,P,yaw=0):
    P=np.array(P,float); uv,z=tr.project([P,P+[0,0,50],P-[0,0,49]],f); c,s=np.cos(yaw),np.sin(yaw); m=1e9
    for (x,y,zz),r in GAB:
        q=P+[c*x-s*y,s*x+c*y,zz]; h=bvh.find_nearest(tuple(q)); m=min(m,h[3]-r)
    return dict(f=f,u=uv[0,0],v=uv[0,1],haut=uv[1,1],bas=uv[2,1],taille=100*1725/z[0],prof=z[0],garde=m,flou=6426*(1/z[0]-1/fo[f]))
if __name__=='__main__':
    K=[(19,-165,-285,118),(32,-70,-235,100),(46,25,-185,88),(60,80,-150,80),(75,85,-135,78),(90,95,-120,75),(105,115,-75,95),(120,110,-52,110),(135,105,-55,108),(150,80,-80,85),(165,90,-85,100),(180,95,-85,150),(200,70,-80,205),(215,50,-85,190),(230,40,-90,185),(245,50,-120,185),(260,70,-190,190),(285,90,-230,200)]
    for k in K:
        i=infos(k[0],k[1:]); print(f"{k[0]:3d} {k[1:]}  u {i['u']:5.0f} v {i['v']:5.0f}  haut {i['haut']:5.0f} bas {i['bas']:5.0f}  taille {i['taille']:4.0f}px  prof {i['prof']:4.0f}  garde {i['garde']:5.0f} mm  flou {i['flou']:5.1f} px")
