"""Étape 1 : visibilité de chaque lampe candidate depuis chaque point du bureau (lancer de rayons sur les volumes simples)."""
import numpy as np, cv2, time, bpy
from mathutils.bvhtree import BVHTree
from geo import tout
rng=np.random.default_rng(1)
V,F=[],[]
for g in tout():
    b=len(V); V+=[tuple(v) for v in g['V']]; F+=[tuple(int(i)+b for i in f) for f in g['F']]
bvh=BVHTree.FromPolygons(V,F)
# ---- récepteurs : zones de bureau nues, relevées sur la vue de dessus
Z=dict(devant=[(5,-97),(148,-96),(150,-155),(48,-163),(20,-190),(8,-160)],
       gauche=[(-150,14),(-72,12),(-66,14),(-66,60),(-58,84),(-74,96),(-84,86),(-102,75),(-124,78),(-140,90),(-155,90),(-165,60),(-155,30)],
       derriere=[(-74,100),(-50,90),(100,90),(100,178),(66,178),(66,150),(38,148),(8,178),(-68,178),(-72,130)])
O=np.load('sfm/ortho_desk.npy'); ppm=2.0; x0,y1=-250,210
P,Y,Zid=[],[],[]
for k,(nom,pg) in enumerate(Z.items()):
    pg=np.array(pg,np.float32); st=4.0
    for x in np.arange(pg[:,0].min(),pg[:,0].max(),st):
        for y in np.arange(pg[:,1].min(),pg[:,1].max(),st):
            if cv2.pointPolygonTest(pg,(float(x),float(y)),True)<2.0: continue
            i,j=int((x-x0)*ppm),int((y1-y)*ppm); c=O[j-2:j+3,i-2:i+3].reshape(-1,3); 
            if not np.isfinite(c).all(): continue
            P.append((x,y,0.0)); Y.append(np.median(c,0)); Zid.append(k)
P,Y,Zid=np.array(P),np.array(Y),np.array(Zid); print('récepteurs',len(P),[int((Zid==k).sum()) for k in range(3)])
# ---- lampes candidates : plafond (1,70 m au-dessus du bureau) et murs ; le mur du fond est juste derrière les écrans
L=[]
for x in np.arange(-2400,2401,150):
    for y in np.arange(-3000,201,150): L.append((x,y,1700.))
for z in np.arange(150,1601,180):
    for y in np.arange(-2600,201,200): L+= [(-2000.,y,z),(2000.,y,z)]
    for x in np.arange(-1800,1801,200): L.append((x,-2800.,z))
L=np.array(L); nl=len(L); print('candidates',nl)
t=time.time(); A=np.zeros((len(P),nl),np.float32)
for i,p in enumerate(P):
    o=(p[0],p[1],0.4); J=L+rng.normal(0,28,L.shape); d=J-np.array(o); r=np.linalg.norm(d,axis=1); d/=r[:,None]
    g=np.maximum(d[:,2],0)/(r/1000)**2
    for k in range(nl):
        if g[k]>1e-4 and bvh.ray_cast(o,tuple(d[k]),r[k])[0] is None: A[i,k]=g[k]
# ---- ambiance : ciel découpé en 6 secteurs x 2 hauteurs
S=np.zeros((len(P),12),np.float32); N=360
u=(np.arange(N)+.5)/N; ph=np.arange(N)*2.399963; ct=np.sqrt(1-u); st=np.sqrt(u); D=np.c_[st*np.cos(ph),st*np.sin(ph),ct]     # cos-pondéré
sec=(((ph%(2*np.pi))/(2*np.pi)*6).astype(int)%6)+6*(ct>.70)
for i,p in enumerate(P):
    for k in range(N):
        if bvh.ray_cast((p[0],p[1],0.4),tuple(D[k]),1500)[0] is None: S[i,sec[k]]+=np.pi/N
print('rayons en %.0f s'%(time.time()-t))
np.savez('sfm/lum_mat.npz',P=P,Y=Y,Z=Zid,L=L,A=A,S=S)
