"""Regroupe les lampes trouvées en une douzaine de spots + une ambiance, puis recalcule intensités et couleurs."""
import numpy as np, json, bpy, cv2
from mathutils.bvhtree import BVHTree
from scipy.optimize import nnls
from geo import tout
rng=np.random.default_rng(3); H=1700
d=np.load(f'sfm/lum3_{H}_f.npz'); L,x,A=d['L'],d['x'],d['A']; nl=len(L); w=(A*x[:nl]).mean(0)
m=np.load('sfm/lum_mat.npz'); P,Y,Z,S=[m[k] for k in ('P','Y','Z','S')]
def kmeans(K):
    c=L[np.argsort(-w)[:K]].astype(float).copy()
    c=[L[np.argmax(w)].astype(float)]
    while len(c)<K:
        D=np.min([np.linalg.norm(L-a,axis=1) for a in c],0); c.append(L[np.argmax(w*D**1.3)].astype(float))
    c=np.array(c)
    for _ in range(60):
        q=np.argmin(np.linalg.norm(L[:,None]-c[None],axis=2),1)
        c=np.array([np.average(L[q==k],axis=0,weights=w[q==k]+1e-12) if (w[q==k]).sum()>0 else c[k] for k in range(K)])
    return c
V,F=[],[]
for g in tout():
    b=len(V); V+=[tuple(v) for v in g['V']]; F+=[tuple(int(i)+b for i in f) for f in g['F']]
bvh=BVHTree.FromPolygons(V,F)
def mat(C,n=12,rad=35):
    A=np.zeros((len(P),len(C)),np.float32)
    for i,p in enumerate(P):
        o=np.array((p[0],p[1],0.4))
        for k,c in enumerate(C):
            J=c+rng.normal(0,1,(n,3))*rad*.6; v=J-o; r=np.linalg.norm(v,axis=1); v/=r[:,None]
            A[i,k]=np.mean([max(v[q,2],0)/(r[q]/1000)**2 if bvh.ray_cast(o,tuple(v[q]),r[q])[0] is None else 0 for q in range(n)])
    return A
lum=Y@[.2126,.7152,.0722]; ciel=S.sum(1); rho=1.2; s=np.where(Z==0,1,rho)
best=None
for K in (8,11,14):
    C=kmeans(K); A2=mat(C)
    for part in (0,.10,.15,.20,.25):
        a0=part*np.median(lum[Z==0])/np.median(ciel[Z==0])      # ambiance uniforme imposée
        t=lum/s-a0*ciel; ww=s/lum**.5; y=np.zeros(K)
        for it in range(3):
            y,_=nnls(A2*ww[:,None],t*ww); r=lum-(A2@y+a0*ciel)*s; ww=s/lum**.5/(1+(r/(.08*lum))**2)**.5
        e=np.sqrt(np.mean((r/lum)**2)); md=np.median(abs(r/lum)); print(K,'ambiance %.2f'%part,'err %.3f médiane %.3f'%(e,md))
        if K==14 and part==.15: best=(C,A2,y,a0)
C,A2,y,a0=best
# couleurs : mêmes positions, un facteur par canal et par famille (spots / ambiance)
col=[]
for c in range(3):
    M=np.c_[A2@y,a0*ciel]*s[:,None]; q=np.linalg.lstsq(M/lum[:,None],Y[:,c]/lum,rcond=None)[0]; col.append(q)
col=np.array(col); print('couleur spots',(col[:,0]/col[1,0]).round(3),'ambiance',(col[:,1]/col[1,1]).round(3))
E=(A2*y).mean(0); 
for k in np.argsort(-E): print('spot',C[k].round(0).astype(int),'part %.3f'%(E[k]/(E.sum()+a0*ciel.mean())),'I %.3f'%y[k])
json.dump(dict(C=C.tolist(),I=y.tolist(),amb=float(a0),rho=rho,coul=col.tolist()),open('sfm/lumieres.json','w'))
