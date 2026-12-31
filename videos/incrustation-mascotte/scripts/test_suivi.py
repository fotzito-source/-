"""Test de suivi : cônes et contours fixés aux vrais objets. Si le suivi est juste, rien ne glisse. usage : test_suivi.py i n"""
import sys,os; import numpy as np, cv2, geo; from camlib import Track
cv2.setNumThreads(1); tr=Track.load('sfm/world.json'); i0,n=int(sys.argv[1]),int(sys.argv[2]); VI,BL=(248,87,97),(245,245,250)      # BGR
zf=lambda x,y: float(geo.zplan('feuille',x,y)) if False else None
g={o['nom']:o for o in geo.tout()}
def dessus(nom):      # face du haut d'un volume : les sommets les plus hauts, dans l'ordre du contour
    V=np.asarray(g[nom]['V'],float); m=len(V)//2; a,b=V[:m],V[m:]; return a if a[:,2].mean()>b[:,2].mean() else b
C=[('classeur',dessus('classeur')),('feuille',dessus('feuille')),('cadre',dessus('cadre')),('manga',dessus('manga'))]
E1=[geo.E1o+geo.E1n*.5+[0,0,geo.E1b],geo.E1o+geo.E1u*geo.E1L+geo.E1n*.5+[0,0,geo.E1b],geo.E1o+geo.E1u*geo.E1L+geo.E1n*.5+[0,0,geo.E1h],geo.E1o+geo.E1n*.5+[0,0,geo.E1h]]; C.append(('ecran',np.array(E1)))
zc=lambda x,y: geo.zclasseur(x,y); zt=lambda x,y: geo.ztouche(x,y)
F=np.asarray(dessus('feuille')); A=np.c_[F[:,:2],np.ones(len(F))]; pf=np.linalg.lstsq(A,F[:,2],rcond=None)[0]; zp=lambda x,y: float(pf@[x,y,1])
CO=[(-60,-330,zc),(-10,-210,zc),(-85,-130,zc),(60,-130,lambda x,y:0),(200,-125,lambda x,y:0),(45,-18,zt),(150,-18,zt),(245,-55,zt),(130,-235,zp),(230,-300,zp),(20,60,lambda x,y:-1),(260,70,lambda x,y:-1),(330,-40,lambda x,y:0)]
R,HA,NS=9.0,26.0,12
def champ(X,f):      # points réellement dans le champ : au-delà, le modèle d'objectif n'est plus valable
    Q=np.asarray(X,float)@tr.R[f].T+tr.t[f]; z=np.maximum(Q[:,2],1e-3); return (Q[:,2]>60)&(np.abs(Q[:,0]/z*1725)<720)&(np.abs(Q[:,1]/z*1725)<1180)
def poly(im,X,f,col,plein=True,ep=2):
    if not champ(X,f).all(): return
    uv,z=tr.project(np.asarray(X,float),f)
    p=(uv*16).round().astype(np.int32).reshape(-1,1,2)
    if plein: cv2.fillConvexPoly(im,p,col,cv2.LINE_AA,4)
    else: cv2.polylines(im,[p],True,col,ep,cv2.LINE_AA,4)
def segs(P,m=24): P=np.asarray(P,float); return np.concatenate([P[i]+(P[(i+1)%len(P)]-P[i])*np.linspace(0,1,m,endpoint=False)[:,None] for i in range(len(P))])
for f in range(i0,286,n):
    im=cv2.imread(f'room/f1080/{f+1:04d}.jpg'); c=tr.center(f)
    for nom,P in C:
        ok=champ(segs(P),f); uv,z=tr.project(segs(P),f); q=(np.where(ok[:,None],uv,0)*16).round().astype(np.int64)
        for a in range(len(q)):
            b=(a+1)%len(q)
            if ok[a] and ok[b]: cv2.line(im,tuple(int(v) for v in q[a]),tuple(int(v) for v in q[b]),VI,3,cv2.LINE_AA,4)
    T=[]
    for x,y,zf in CO:
        z0=zf(x,y); an=np.arange(NS+1)*2*np.pi/NS; B=np.c_[x+R*np.cos(an),y+R*np.sin(an),np.full(NS+1,z0)]; S_=np.array([x,y,z0+HA]); M=(B+S_)/2
        for k in range(NS):
            nn=np.cross(B[k+1]-B[k],S_-B[k])
            if nn@(c-B[k])<=0: continue
            d=np.linalg.norm(c-(B[k]+B[k+1])/2); T.append((d,[B[k],B[k+1],M[k+1],M[k]],VI if k%2 else BL)); T.append((d,[M[k],M[k+1],S_],BL if k%2 else VI))
    for d,X,col in sorted(T,key=lambda t:-t[0]): poly(im,X,f,col)
    cv2.imwrite(f'ts/{f:04d}.jpg',im,[1,94])
