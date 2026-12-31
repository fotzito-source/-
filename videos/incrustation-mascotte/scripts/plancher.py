"""Plancher de l'écran principal : pour chaque point de la dalle, la valeur la plus basse vue pendant le plan, c'est-à-dire l'image affichée sans reflet.
La vidéo moins ce plancher donne le reflet réel de la pièce, que la mascotte doit cacher quand elle passe devant."""
import geo; from compo_fin import *
W,H=int(geo.E1L),int(geo.E1h-geo.E1b); X=np.arange(W)+.5; Z=geo.E1h-(np.arange(H)+.5); s,z=np.meshgrid(X,Z); PE=geo.E1o[None]+np.outer(s.ravel(),geo.E1u); PE[:,2]=z.ravel(); A=[]
for f in range(110,286,5):
    c=PE@TR.R[f].T+TR.t[f]; uv,zc=TR.project(PE,f); bad=(c[:,2]<60)|(np.hypot(c[:,0]/np.maximum(c[:,2],1),c[:,1]/np.maximum(c[:,2],1))>.66)|(uv[:,0]<3)|(uv[:,0]>1076)|(uv[:,1]<3)|(uv[:,1]>1916); uv[bad]=-9999; uv=uv.reshape(H,W,2).astype(np.float32)
    q=cv2.remap(cv2.GaussianBlur(lin(plaque(f)),(0,0),2.0)/G[f].astype(np.float32),uv[...,0],uv[...,1],cv2.INTER_LINEAR); q[bad.reshape(H,W)]=np.nan; A.append(q[::2,::2].astype(np.float32))
import warnings; warnings.simplefilter('ignore'); A=np.stack(A); e=np.nanpercentile(A,8,axis=0); v=np.isfinite(A[...,0]).sum(0); np.savez(S+'sfm/ecran_plancher.npz',e=e.astype(np.float32),n=v); print('vu',(v>0).mean().round(2),'plancher médian',np.nanmedian(e[v>8],0).round(4))
