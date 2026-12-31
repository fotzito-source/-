"""Incrustation : rendu 3D (lumière linéaire) + image de l'iPhone. Distorsion de l'objectif, exposition, ombres, halo, grain."""
import numpy as np, cv2, json, sys, os
sys.path.insert(0,os.environ.get('PROJET','.'))
from exr import lire
from camlib import Track
S=os.path.join(os.environ.get('PROJET','.'),''); TR=Track.load(S+'sfm/world.json'); G=np.exp(np.load(S+'sfm/gain.npy')); F0=1725.0
lin=lambda c: np.where(c<=.04045,c/12.92,((np.maximum(c,0)+.055)/1.055)**2.4).astype(np.float32)
enc=lambda c: np.where(c<=.0031308,c*12.92,1.055*np.maximum(c,1e-9)**(1/2.4)-.055).astype(np.float32)
def coude(x,a=.80): return np.where(x>a,a+(1-a)*np.tanh((x-a)/(1-a)*.85),x)      # hautes lumières adoucies comme le téléphone
_C={}
def carte(k,marge):
    if (k,marge) in _C: return _C[(k,marge)]
    W,H=int(1080*k),int(1920*k); x,y=np.meshgrid((np.arange(W)+.5)/k-.5,(np.arange(H)+.5)/k-.5); n=cv2.undistortPoints(np.c_[x.ravel(),y.ravel()].reshape(-1,1,2),TR.K,TR.dist).reshape(H,W,2)
    u=((n[...,0]*F0+540+marge)*k-.5).astype(np.float32); v=((n[...,1]*F0+960+marge)*k-.5).astype(np.float32); _C[(k,marge)]=(u,v); return u,v
def plaque(f,k=1):
    if k==1: return cv2.imread(S+f'room/f1080/{f+1:04d}.jpg')[:,:,::-1].astype(np.float32)/255
    raise NotImplementedError
def compose(f,exr,boite,marge=24,k=1,ombre=1.0,halo=1.0,brut=False,P=None):
    """boite : (x0,y0) du coin haut gauche de la zone rendue, en pixels du rendu avec marge"""
    L=lire(exr); c=[n for n in L if n.endswith('Combined')][0]; s=[n for n in L if 'Catcher' in n]; e=[n for n in L if n.endswith('Emission')]
    C=L[c]; W,H=int((1080+2*marge)*k),int((1920+2*marge)*k); full=np.zeros((H,W,4),np.float32); sh=np.ones((H,W,3),np.float32); em=np.zeros((H,W,3),np.float32); x0,y0=boite; h,w=C.shape[:2]
    full[y0:y0+h,x0:x0+w]=C
    if s: sh[y0:y0+h,x0:x0+w]=np.nan_to_num(L[s[0]][...,:3],nan=1.0)
    if e: em[y0:y0+h,x0:x0+w]=L[e[0]][...,:3]*0+np.maximum(C[...,:3]-1.0,0)*0+L[e[0]][...,:3]*C[...,3:4]
    u,v=carte(k,marge); rm=lambda a,m=cv2.INTER_CUBIC: cv2.remap(a,u,v,m)
    A=rm(full); sh=rm(sh,cv2.INTER_LINEAR); a=np.clip(A[...,3:4],0,1); rgb=np.maximum(A[...,:3],0); p=plaque(f,k) if P is None else P; pl=lin(p); g=G[f].astype(np.float32)
    if brut:       # comparaison : 3D simplement posée, sans ombre ni accord de lumière
        return p, pl*(1-a)+rgb, a
    r=pl*(1+(sh-1)*ombre)*(1-a)+coude(rgb*g)
    if halo:
        E=rm(em)*g; b=cv2.GaussianBlur(E,(0,0),5*k)*.10+cv2.GaussianBlur(E,(0,0),22*k)*.07; r=r+b*halo
    return p,r,a
def sortie(r,graine=0,grain=.6):
    rng=np.random.default_rng(graine); x=enc(np.clip(r,0,1))*255; return np.clip(x+rng.normal(0,grain,x.shape[:2])[...,None]*0+rng.random(x.shape)-.5+.0,0,255).round().astype(np.uint8)
def deux(f,dos,k=1,marge=24,P=None,halo=1.0,ombre=1.0,brut=False):
    """assemble les passes A (mascotte) et B (ombres) d'un dossier de rendu"""
    W,H=int((1080+2*marge)*k),int((1920+2*marge)*k); p=plaque(f,k) if P is None else P; pl=lin(p); g=G[f].astype(np.float32); u,v=carte(k,marge)
    A=np.zeros((H,W,4),np.float32); E=np.zeros((H,W,3),np.float32); sh=np.ones((H,W,3),np.float32); fa=f'{dos}/A{f:04d}.exr'; fb=f'{dos}/B{f:04d}.exr'
    if os.path.exists(fa):
        L=lire(fa); z=json.load(open(fa[:-3]+'json')); C=L['ViewLayer.Combined']; e=L.get('ViewLayer.Emission'); s=k/z['k']; x0,y0=int(round(z['x0']*s)),int(round(z['y0']*s))
        if s!=1: C=cv2.resize(C,None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC); e=cv2.resize(e,None,fx=s,fy=s,interpolation=cv2.INTER_LINEAR)
        h,w=C.shape[:2]; h,w=min(h,H-y0),min(w,W-x0); A[y0:y0+h,x0:x0+w]=C[:h,:w]; E[y0:y0+h,x0:x0+w]=(e*np.clip(C[...,3:4],0,1))[:h,:w]
    if os.path.exists(fb) and not brut:
        L=lire(fb); z=json.load(open(fb[:-3]+'json')); C=np.nan_to_num(L['ViewLayer.Shadow Catcher'][...,:3],nan=1.0); s=k/z['k']; C=cv2.resize(C,(int(round(C.shape[1]*s)),int(round(C.shape[0]*s))),interpolation=cv2.INTER_LINEAR); x0,y0=int(round(z['x0']*s)),int(round(z['y0']*s))
        h,w=C.shape[:2]; h,w=min(h,H-y0),min(w,W-x0); n=int(16*k); m=np.ones((h,w),np.float32); r=np.linspace(0,1,n,dtype=np.float32)      # bord de zone fondu
        if x0>2: m[:,:n]*=r
        if y0>2: m[:n]*=r[:,None]
        if x0+w<W-2: m[:,-n:]*=r[::-1]
        if y0+h<H-2: m[-n:]*=r[::-1,None]
        sh[y0:y0+h,x0:x0+w]=1+(C[:h,:w]-1)*m[...,None]
    A=cv2.remap(A,u,v,cv2.INTER_CUBIC); a=np.clip(A[...,3:4],0,1); rgb=np.maximum(A[...,:3],0)
    if brut: return p,pl*(1-a)+rgb,a
    sh=cv2.remap(sh,u,v,cv2.INTER_LINEAR); r=pl*(1+(sh-1)*ombre)*(1-a)+coude(rgb*g)
    if halo: E=cv2.remap(E,u,v,cv2.INTER_LINEAR)*g; r=r+(cv2.GaussianBlur(E,(0,0),4*k)*.08+cv2.GaussianBlur(E,(0,0),24*k)*.06)*halo
    return p,r,a
