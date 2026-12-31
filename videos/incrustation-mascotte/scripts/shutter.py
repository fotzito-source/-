"""Temps de pose : on prend une image calme, on la reprojette sur une image rapide, on la floute d'une longueur s x déplacement,
et on cherche la fraction s qui ressemble le plus à la vraie image rapide."""
import numpy as np, cv2, json
from camlib import *
cv2.setNumThreads(2); tr=Track.load('sfm/world.json'); PL=json.load(open('sfm/planes2.json'))
def zp(nom):
    n,d=PL[nom]; return lambda x,y:-(n[0]*x+n[1]*y+d)/n[2]
from geo import ztouche
surf={'feuille':(zp('feuille'),[(x,y) for x in range(75,250,16) for y in range(-340,-215,16)]),
      'clavier':(ztouche,[(x,y) for x in range(-10,240,16) for y in range(-70,5,14)]),
      'classeur':(zp('classeur'),[(x,y) for x in range(-90,10,14) for y in range(-330,-250,14)])}
def vis(P,f,m=40):
    uv,z=tr.project(P,f); return uv,(z>50)&(uv[:,0]>m)&(uv[:,0]<1080-m)&(uv[:,1]>m)&(uv[:,1]<1920-m)
speed={}
for nom,(zf,pts) in surf.items():
    P=np.array([(x,y,zf(x,y)) for x,y in pts],float)
    for f in range(1,285):
        a,va=vis(P,f-1); b,vb=vis(P,f+1); v=va&vb
        if v.sum()>8: speed[(nom,f)]=np.linalg.norm((b-a)[v]/2,axis=1).mean()
for nom in surf:
    s=[(round(v,1),f) for (n,f),v in speed.items() if n==nom]; s.sort(); print(nom,'calmes',s[:6],'rapides',s[-6:])
IM={}
def img(f):
    if f not in IM: IM[f]=cv2.imread(f'room/f1080/{f+1:04d}.jpg',0).astype(np.float32)
    return IM[f]
def ligne(dx,dy,n=33):
    k=np.zeros((n,n),np.float32); L=max(np.hypot(dx,dy),1e-6); N=200
    for t in (np.arange(N)+.5)/N-.5:
        x,y=n//2+t*dx,n//2+t*dy; i,j=int(np.floor(x)),int(np.floor(y)); a,b=x-i,y-j
        for u,v,w in ((i,j,(1-a)*(1-b)),(i+1,j,a*(1-b)),(i,j+1,(1-a)*b),(i+1,j+1,a*b)):
            if 0<=u<n and 0<=v<n: k[v,u]+=w/N
    return k
def test(nom,fr,f0,cand=np.arange(0,1.21,.1)):
    zf,pts=surf[nom]; H=26; res=np.zeros(len(cand)); m=0
    for x,y in pts:
        P=np.array([(x,y,zf(x,y))],float); uv,v=vis(P,fr,60); uv0,v0=vis(P,f0,60)
        if not(v[0] and v0[0]): continue
        a,_=vis(P,fr-1); b,_=vis(P,fr+1); d=(b-a)[0]/2
        if np.linalg.norm(d)<9: continue
        # grille de l'image rapide -> plan -> image calme
        gx,gy=np.meshgrid(np.arange(-H-18,H+19)+uv[0,0],np.arange(-H-18,H+19)+uv[0,1]); q=np.c_[gx.ravel(),gy.ravel()]
        e=1.0; zx,zy=(zf(x+e,y)-zf(x-e,y))/2,(zf(x,y+e)-zf(x,y-e))/2; n=np.array([-zx,-zy,1.0]); o,dd=tr.ray(q,fr); X=o+dd*((n@(P[0]-o))/(dd@n))[:,None]
        w,_=tr.project(X,f0); ref=cv2.remap(img(f0),w[:,0].reshape(gx.shape).astype(np.float32),w[:,1].reshape(gx.shape).astype(np.float32),cv2.INTER_CUBIC)
        obs=cv2.getRectSubPix(img(fr),gx.shape[::-1],(float(uv[0,0]),float(uv[0,1])))
        if ref.std()<9: continue
        S=[]
        for s in cand:
            B=cv2.filter2D(ref,-1,ligne(*(d*s))) if s>0 else ref
            # recalage fin +-3 px puis corrélation
            T=B[18+3-3:-18,18:-18] if 0 else B[18:-18,18:-18]; c=cv2.matchTemplate(obs[12:-12,12:-12],T,cv2.TM_CCOEFF_NORMED); S.append(c.max())
        res+=np.array(S); m+=1
    return res/max(m,1),m
if __name__=='__main__':
    for nom,paires in {'feuille':[(100,92),(103,92),(106,92),(50,62),(46,62),(142,154),(146,156),(172,160)],'clavier':[(104,122),(140,152),(145,152),(186,216),(180,216)],'classeur':[(36,8),(42,8)]}.items():
        for fr,f0 in paires:
            r,m=test(nom,fr,f0)
            if m>4: k=int(r.argmax()); print(nom,'image',fr,'réf',f0,'vitesse %.0f px'%speed.get((nom,fr),0),'n',m,'fraction %.1f'%np.arange(0,1.21,.1)[k],'corr',r.round(3)[::2],'max %.3f'%r.max())
