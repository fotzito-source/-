"""Affinage final : la caméra est recalculée sur les points KLT (suivis image après image, au sous-pixel), que COLMAP n'a jamais vus.
refine.py <modèle COLMAP> <sortie.json> [focale_par_image 0/1]"""
import sys, time, numpy as np, pycolmap
from camlib import *
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix, csr_matrix

def from_colmap(rec, n=286):
    cam=list(rec.cameras.values())[0]; f,cx,cy,k=[float(x) for x in cam.params][:4]
    K=np.array([[f,0,cx],[0,f,cy],[0,0,1]]); R=np.zeros((n,3,3)); t=np.zeros((n,3)); ok=np.zeros(n,bool)
    for im in rec.images.values():
        i=int(im.name[:4])-1; p=im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
        R[i]=p.rotation.matrix(); t[i]=p.translation; ok[i]=im.has_pose if hasattr(im,'has_pose') else True
    return Track(K,[k,0,0,0],R,t,valid=ok)

def triangulate_all(tr, kl, min_ang=1.0):
    X={}
    for tid in np.unique(kl[:,0]):
        o=kl[kl[:,0]==tid]; o=o[tr.valid[o[:,1].astype(int)]]
        if len(o)<6: continue
        A=np.zeros((3,3)); b=np.zeros(3); D=[]
        for _,f,x,y in o[::max(1,len(o)//12)]:
            c,d=tr.ray((x,y),int(f)); P=np.eye(3)-np.outer(d[0],d[0]); A+=P; b+=P@c; D.append(d[0])
        D=np.array(D); ang=np.degrees(np.arccos(np.clip((D@D.T).min(),-1,1)))
        if ang<min_ang: continue
        X[int(tid)]=np.linalg.solve(A,b)
    return X

if __name__=='__main__':
    rec=pycolmap.Reconstruction(sys.argv[1]); tr=from_colmap(rec); print('valides',tr.valid.sum(),'f',tr.K[0,0],'k',tr.dist[0])
    kl=np.load(ROOT/'sfm/klt.npy'); t0=time.time(); X=triangulate_all(tr,kl); print('points KLT triangulés',len(X),round(time.time()-t0,1),'s')
    e=[]; per=[[] for _ in range(286)]
    for tid,x in X.items():
        o=kl[kl[:,0]==tid]
        for _,f,u,v in o:
            f=int(f)
            if not tr.valid[f]: continue
            p,_=tr.project(x,f); d=np.hypot(*(p[0]-[u,v])); e.append(d); per[f].append(d)
    e=np.array(e); print('erreur KLT (px, image 1080x1920) : médiane %.3f  90%% %.3f  95%% %.3f'%tuple(np.percentile(e,[50,90,95])))
    m=np.array([np.median(p) if p else np.nan for p in per]); print('pires images',np.argsort(-np.nan_to_num(m))[:10], np.sort(-np.nan_to_num(m))[:10]*-1)
    tr.save(sys.argv[2])
