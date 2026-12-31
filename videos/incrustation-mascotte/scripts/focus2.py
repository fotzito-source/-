"""À partir des mesures de focus1.py : distance de mise au point et flou de chaque image."""
import numpy as np
from scipy.signal import medfilt, savgol_filter
d=np.load('sfm/focus_obs.npz'); F,I,E,V,Z=[d[k] for k in ('F','I','E','V','Z')]
_,I=np.unique(I,return_inverse=True); n=I.max()+1
ok=(V>2e-4)&(Z>120)&(Z<1200); cnt=np.bincount(I[ok],minlength=n); ok&=cnt[I]>=12
F,I,E,V,Z=F[ok],I[ok],E[ok],V[ok],Z[ok]; y=np.log(E+1e-7)-.5*np.log(V+1e-7)
print(len(F),'mesures')
KK=5.96**2/1.6/(5.96/1725); print('K',round(KK),'px.mm')
def h(c,c0): return np.log1p((c/c0)**2)
Dg=1/np.linspace(1/1100,1/170,90)      # distances testées, régulières en dioptries
D=np.full(286,380.0); b=np.zeros(286); a=np.zeros(n); c0=3.0
order=np.argsort(F,kind='stable'); F,I,Z,y=F[order],I[order],Z[order],y[order]; st=np.searchsorted(F,np.arange(287))
for it in range(14):
    c=KK*np.abs(1/Z-1/D[F]); r=y-b[F]+h(c,c0)
    # a_p : médiane pondérée approchée (moyenne robuste)
    w=1/(1+((r-a[I])/.5)**2) if it else np.ones(len(y)); a=np.bincount(I,w*r,minlength=n)/np.maximum(np.bincount(I,w,minlength=n),1e-9)
    cost=np.zeros((286,len(Dg)))
    for f in range(286):
        s=slice(st[f],st[f+1]); q=y[s]-a[I[s]]; z=Z[s]
        for k,dg in enumerate(Dg):
            e=q+h(KK*np.abs(1/z-1/dg),c0); m=np.median(e); cost[f,k]=np.mean(np.minimum(np.abs(e-m),1.0))
    # chemin lisse dans le temps (programmation dynamique)
    lam=.004; C=cost[0].copy(); B=[]; idx=np.arange(len(Dg)); T=lam*np.abs(idx[:,None]-idx[None])
    for f in range(1,286):
        M=C[None]+T; j=M.argmin(1); B.append(j); C=M[idx,j]+cost[f]
    p=[int(C.argmin())]
    for j in B[::-1]: p.append(int(j[p[-1]]))
    D=Dg[np.array(p[::-1])]
    for f in range(286):
        s=slice(st[f],st[f+1]); b[f]=np.median(y[s]-a[I[s]]+h(KK*np.abs(1/Z[s]-1/D[f]),c0))
    if it in (5,9): # ajuste c0
        L=[]
        for c1 in (1.5,2,2.5,3,4,5,7,10):
            c=KK*np.abs(1/Z-1/D[F]); L.append((np.mean(np.minimum(np.abs(y-a[I]-b[F]+h(c,c1)),1)),c1))
        c0=min(L)[1]; print('c0',c0,[(round(x,4),y_) for x,y_ in L])
c=KK*np.abs(1/Z-1/D[F]); print('résidu médian',np.median(np.abs(y-a[I]-b[F]+h(c,c0))).round(3),'sans modèle de mise au point',np.median(np.abs(y-np.array([np.median(y[I==0])]*len(y)))).round(3))
g=[cost[f].max()-cost[f].min() for f in range(286)]
Ds=1/savgol_filter(medfilt(1/D,7),9,2)
for f in list(range(0,286,12))+[285]: print(f,'mise au point %.0f mm'%Ds[f],'(brut %.0f)'%D[f],'contraste du critère %.3f'%g[f],'netteté globale b %.2f'%b[f],'profondeurs vues %s'%np.percentile(Z[st[f]:st[f+1]],[5,50,95]).round())
np.savez('sfm/focus.npz',D=Ds,b=b)
