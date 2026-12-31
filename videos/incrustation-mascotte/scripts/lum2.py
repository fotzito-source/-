"""Intensité de chaque lampe candidate, par moindres carrés positifs, d'après la carte de lumière du bureau."""
import numpy as np, cv2
from scipy.optimize import nnls
d=np.load('sfm/lum_mat.npz'); P,Y,Z,L,A,S=[d[k] for k in ('P','Y','Z','L','A','S')]
lum=Y@[.2126,.7152,.0722]; nl=A.shape[1]
print('luminance médiane par zone', [round(float(np.median(lum[Z==k])),3) for k in range(3)])
M0=np.c_[A,S]
def solve(rho,reg=0.02,w=None):
    s=np.where(Z==0,1.0,rho)[:,None]; M=M0*s; w=np.ones(len(P)) if w is None else w
    R=np.eye(M.shape[1])*reg*np.sqrt(len(P))*M.max(0).mean()*.05
    x,_=nnls(np.r_[M*w[:,None],R],np.r_[lum*w,np.zeros(len(R))],maxiter=20000); r=lum-M@x; return x,r
best=None
for rho in (.7,.8,.9,1.0,1.1,1.2):
    x,r=solve(rho); e=np.sqrt(np.mean((r/lum)**2)); print('rapport bureau/sous-main',rho,'erreur relative %.3f'%e,[round(float(np.sqrt(np.mean((r[Z==k]/lum[Z==k])**2))),3) for k in range(3)])
    if best is None or e<best[0]: best=(e,rho,x,r)
e,rho,x,r=best
for it in range(3):    # pondération robuste
    w=1/(1+(r/(.06*lum))**2)**.5; x,r=solve(rho,w=w)
print('retenu',rho,'err médiane %.3f'%np.median(abs(r/lum)))
tot=(A*x[:nl]).mean(0); amb=(S*x[nl:]).mean(0); T=tot.sum()+amb.sum()
print('part directe %.2f  ambiance %.2f'%(tot.sum()/T,amb.sum()/T), 'ambiance par secteur', (amb/T).round(3))
o=np.argsort(-tot)[:18]
for k in o:
    if tot[k]/T>.005: 
        v=L[k]/np.linalg.norm(L[k]); print('lampe',L[k].astype(int),'part %.3f'%(tot[k]/T),'élévation %.0f° azimut %.0f°'%(np.degrees(np.arcsin(v[2])),np.degrees(np.arctan2(v[1],v[0]))))
np.savez('sfm/lum_sol.npz',x=x,rho=rho)
# carte mesurée / simulée
st=4; H,W=int(300/st),int(330/st); a=np.zeros((H,W)); b=np.zeros((H,W)); s=np.where(Z==0,1.0,rho)
for p,l,m in zip(P,lum,(M0@x)*s):
    i,j=int((p[0]+170)/st),int((190-p[1])/st)
    if 0<=j<H and 0<=i<W: a[j,i]=l; b[j,i]=m
k=.9/np.percentile(lum,99); c=np.vstack([np.hstack([a*k,b*k]),np.hstack([np.where(a>0,.5+2*(a-b)*k,0),np.zeros_like(a)])]); c=(np.clip(c,0,1)**(1/2.2)*255).astype(np.uint8)
cv2.imwrite('sheets/lum.png',cv2.resize(c,None,fx=7,fy=7,interpolation=cv2.INTER_NEAREST))
