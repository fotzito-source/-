"""Affinage : grille fine de spots au plafond + ambiance ; compare plusieurs hauteurs de plafond."""
import sys, numpy as np, cv2, time, bpy
from mathutils.bvhtree import BVHTree
from scipy.optimize import nnls
from geo import tout
H=float(sys.argv[1]); PAS=int(sys.argv[2]) if len(sys.argv)>2 else 75; TAG=sys.argv[3] if len(sys.argv)>3 else ''; rng=np.random.default_rng(1)
V,F=[],[]
for g in tout():
    b=len(V); V+=[tuple(v) for v in g['V']]; F+=[tuple(int(i)+b for i in f) for f in g['F']]
bvh=BVHTree.FromPolygons(V,F); d=np.load('sfm/lum_mat.npz'); P,Y,Z,S=[d[k] for k in ('P','Y','Z','S')]
k=H/1700
L=np.array([(x*k,y*k,H) for x in np.arange(-1500,1201,PAS) for y in np.arange(-2100,201,PAS)]+[(2000,y,z) for y in range(-1500,201,150) for z in (150,300,500,800,1200)])
A=np.zeros((len(P),len(L)),np.float32)
for i,p in enumerate(P):
    o=(p[0],p[1],0.4); J=L+rng.normal(0,18,L.shape); v=J-np.array(o); r=np.linalg.norm(v,axis=1); v/=r[:,None]; g=np.maximum(v[:,2],0)/(r/1000)**2
    for q in range(len(L)):
        if bvh.ray_cast(o,tuple(v[q]),r[q])[0] is None: A[i,q]=g[q]
lum=Y@[.2126,.7152,.0722]; M0=np.c_[A,S]; nl=len(L); res=[]
for rho in ((.9,1.1,1.3,1.5) if not TAG else (1.2,)):
    M=M0*np.where(Z==0,1.0,rho)[:,None]; w=1/lum**.5
    R=np.eye(M.shape[1])*1e-3
    x,_=nnls(np.r_[M*w[:,None],R],np.r_[lum*w,np.zeros(len(R))],maxiter=30000)
    for it in range(2):
        r=lum-M@x; w=1/lum**.5/(1+(r/(.08*lum))**2)**.5; x,_=nnls(np.r_[M*w[:,None],R],np.r_[lum*w,np.zeros(len(R))],maxiter=30000)
    r=lum-M@x; res.append((np.sqrt(np.mean((r/lum)**2)),rho,x,np.median(abs(r/lum))))
e,rho,x,m=min(res,key=lambda a:a[0]); print('H',H,'erreurs par rapport',[(round(a[0],3),a[1]) for a in res],'médiane %.3f'%m)
tot=(A*x[:nl]).mean(0); amb=(S*x[nl:]).mean(0); T=tot.sum()+amb.sum(); print('directe %.2f'%(tot.sum()/T),'ambiance',(amb/T).round(3))
for q in np.argsort(-tot)[:14]: print('  lampe',L[q].astype(int),'part %.3f'%(tot[q]/T),'I %.2f'%x[q])
np.savez(f'sfm/lum3_{int(H)}{TAG}.npz',x=x,rho=rho,L=L,A=A)
st=4; Hh,W=int(130/st),int(280/st); a=np.zeros((int(180/st),W)); b=a.copy(); s=np.where(Z==0,1.0,rho)
for p,l,mm in zip(P,lum,(M0@x)*s):
    i,j=int((p[0]+170)/st),int((184-p[1])/st)
    if 0<=j<a.shape[0] and 0<=i<W: a[j,i]=l; b[j,i]=mm
k=.9/np.percentile(lum[Z>0],98); c=np.hstack([a*k,b*k,np.where(a>0,.5+1.5*(a-b)*k,0)]); c=(np.clip(c,0,1)**(1/2.2)*255).astype(np.uint8)
cv2.imwrite(f'sheets/lum3_{int(H)}{TAG}.png',cv2.resize(c,None,fx=8,fy=8,interpolation=cv2.INTER_NEAREST))
