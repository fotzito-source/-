"""Volumes simples du vrai bureau, en millimètres, dans le repère du suivi de caméra.
Chaque objet : dict(nom, V sommets, F faces, mat). Sert au calcul des lumières (numpy) et à Blender."""
import os
import json, numpy as np
PL=json.load(open(os.path.join(os.environ.get('PROJET','.'),'')+'sfm/planes2.json'))

def zplan(nom,x,y):
    n,d=PL[nom]; return -(n[0]*x+n[1]*y+d)/n[2]

def prisme(poly,z0,z1):
    """poly : liste (x,y) dans le sens direct ; z0/z1 : nombre ou fonction(x,y)"""
    f=lambda z,p: z(*p) if callable(z) else z
    n=len(poly); V=[(*p,f(z0,p)) for p in poly]+[(*p,f(z1,p)) for p in poly]
    F=[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return np.array(V,float),F

def boite(o,u,v,w):
    """boîte depuis le coin o, arêtes u, v, w (vecteurs)"""
    o,u,v,w=map(lambda a:np.array(a,float),(o,u,v,w))
    V=np.array([o,o+u,o+u+v,o+v,o+w,o+u+w,o+u+v+w,o+v+w])
    return V,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]

def cylindre(c,r,z0,z1,n=48,r2=None):
    a=np.arange(n)*2*np.pi/n; r2=r if r2 is None else r2
    V=np.r_[np.c_[c[0]+r*np.cos(a),c[1]+r*np.sin(a),np.full(n,z0)],np.c_[c[0]+r2*np.cos(a),c[1]+r2*np.sin(a),np.full(n,z1)]]
    return V,[tuple(range(n-1,-1,-1)),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]

# ---------------------------------------------------------------- clavier
CL=dict(x0=-31.5,y0=10.0,pas=19.05,tang=np.tan(np.radians(10.4)),pentex=-0.018,ztop=40.7)
def ztouche(x,y): return CL['ztop']+CL['pentex']*x+CL['tang']*(y-0.0)
RANGS=[[1]*13+[2],[1.5]+[1]*12+[1.5,1],[1.75]+[1]*11+[2.25,1],[2.25]+[1]*10+[1.75,1,1],[1.25,1.25,1.25,6.25,1.5,1.5,1,1,1]]
def clavier():
    """boîtier, cadre clair et touches (troncs de pyramide)"""
    R=[]
    c=np.cos(np.arctan(CL['tang'])); p=CL['pas']; pr=p*c
    bas=[(-40,-92),(281,-89),(279.5,23.5),(-42,21.6)]
    haut=lambda x,y: 15.6+(31.7-15.6)*(y+92)/113.6
    R.append(dict(nom='boitier',mat='noir',V=(q:=prisme(bas,0.0,haut))[0],F=q[1]))
    cad=[(-31.7,-89),(273,-86.5),(272,19.5),(-33.5,18.0)]
    R.append(dict(nom='cadre',mat='creme',V=(q:=prisme(cad,lambda x,y:haut(x,y)-1,lambda x,y:haut(x,y)+5))[0],F=q[1]))
    for r,rang in enumerate(RANGS):
        x=CL['x0']; y1=CL['y0']-r*pr; y0=y1-pr
        for k,l in enumerate(rang):
            w=l*p; m=.5; tx,ty0,ty1=3.0,2.0,3.6     # la face supérieure est plus petite que la base
            zt=[ztouche(xx,(y0+y1)/2)+(yy-(y0+y1)/2)*CL['tang']*1.25 for xx,yy in ((x+tx,y0+ty0),(x+w-tx,y0+ty0),(x+w-tx,y1-ty1),(x+tx,y1-ty1))]
            zb=[haut(xx,yy)+4.5 for xx,yy in ((x+m,y0+m),(x+w-m,y0+m),(x+w-m,y1-m),(x+m,y1-m))]
            V=np.array([(x+m,y0+m,zb[0]),(x+w-m,y0+m,zb[1]),(x+w-m,y1-m,zb[2]),(x+m,y1-m,zb[3]),
                        (x+tx,y0+ty0,zt[0]),(x+w-tx,y0+ty0,zt[1]),(x+w-tx,y1-ty1,zt[2]),(x+tx,y1-ty1,zt[3])])
            sombre=(r==0 and k==13) or (r in(1,2) and k in(0,13)) or (r==1 and k==13) or (r==2 and k==12) or (r==3 and k in(0,11)) or (r==4 and k<6)
            R.append(dict(nom=f'touche_{r}_{k}',mat='touche_noire' if sombre else 'touche',V=V,F=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]))
            x+=w
    V,F=cylindre((264,1.5),8.5,36,52,32); R.append(dict(nom='molette',mat='noir',V=V,F=F))
    return R

# ---------------------------------------------------------------- écrans
E1n=np.array([0.17633,-0.98431,0.0]); E1u=np.array([0.98431,0.17633,0.0])   # écran principal : normale vers l'utilisateur, axe horizontal
E1o=np.array([-139.5,-15.3,0.0]); E1L,E1b,E1h=611.0,80.0,431.0
import os
E2u=np.array([-0.954,-0.300,0.0]); E2n=np.array([0.300,-0.954,0.0]); E2o=np.array([float(os.environ.get('E2X',-156.0)),float(os.environ.get('E2Y',5.0)),0.0]); E2L,E2b,E2h=611.0,7.0,365.0
import os
EP1=float(os.environ.get('EP1',8)); EP2=float(os.environ.get('EP2',9))    # épaisseur au bord : fine (la lumière passe entre les deux écrans)
def ecrans():
    R=[]
    V,F=boite(E1o+[0,0,E1b],E1u*E1L,-E1n*EP1,[0,0,E1h-E1b]); R.append(dict(nom='ecran1',mat='noir',V=V,F=F))
    V,F=boite(E1o+E1u*130-E1n*EP1+[0,0,E1b+25],E1u*350,-E1n*38,[0,0,250]); R.append(dict(nom='dos1',mat='noir',V=V,F=F))
    V,F=boite(E2o+[0,0,E2b],-E2n*EP2,E2u*E2L,[0,0,E2h-E2b]); R.append(dict(nom='ecran2',mat='noir',V=V,F=F))
    V,F=boite(E2o+E2u*120-E2n*EP2+[0,0,E2b+25],-E2n*38,E2u*350,[0,0,250]); R.append(dict(nom='dos2',mat='noir',V=V,F=F))
    # barre lumineuse (éteinte) posée sur l'écran principal
    V,F=boite(E1o+E1u*75+E1n*12+[0,0,440],E1u*460,E1n*24,[0,0,24]); R.append(dict(nom='barre',mat='noir',V=V,F=F))
    return R

# ---------------------------------------------------------------- trousse ouverte : contour relevé au pixel (4K) dans la 1re image
ZIP=[(-40,840),(20,826),(85,820),(120,817),(158,817),(175,803),(195,796),(212,797),(224,806),(226,811),(245,802),(258,794),(272,782),(290,773),(310,760),(330,748),(350,735),(365,726),(385,714),(400,705),(430,690),(460,675),(480,665),(495,658),(505,656),(530,658),(555,660),(575,672),(595,685),(612,705),(622,730),(630,770),(640,810),(646,860),(646,900)]
def bord_trousse():
    """bord avant de la trousse en 3D : rayons de la 1re image coupés par le plan vertical du bord mesuré"""
    from camlib import Track
    tr=Track.load(os.path.join(os.environ.get('PROJET','.'),'')+'sfm/world.json'); uv=(np.array(ZIP,float)+.5)/2-.5; o,d=tr.ray(uv,0); A,B=np.array([-400.,-254.]),np.array([-382.,-343.]); n=np.array([B[1]-A[1],A[0]-B[0]]); t=((A-o[:2])@n)/(d[:,:2]@n); return o+d*t[:,None]
def trousse():
    P=bord_trousse(); n=len(P); bas=P.copy(); bas[:,2]=-60; V=np.r_[P,bas]; F=[(i,i+1,i+1+n,i+n) for i in range(n-1)]; R=[dict(nom='trousse_avant',mat='bleu',V=V,F=F)]
    q=[(-482,-372),(-492,-236)]; V=np.array([(*q[0],2),(*q[1],2),(*q[1],84),(*q[0],80)]); R.append(dict(nom='trousse_fond',mat='bleu',V=V,F=[(0,1,2,3)]))
    V=np.array([(-385,-372,2),(-482,-372,2),(-492,-236,2),(-402,-236,2)]); R.append(dict(nom='trousse_bas',mat='bleu',V=V,F=[(0,1,2,3)]))
    V=np.array([(-402,-236,2),(-492,-236,2),(-492,-236,84),(-402,-236,74)]); R.append(dict(nom='trousse_cote',mat='bleu',V=V,F=[(0,1,2,3)]))
    return R

# ---------------------------------------------------------------- petits objets
CLASSEUR=[(35.1,-348.3),(-57.5,-50.5),(-215,-95),(-153,-440.4)]
def zclasseur(x,y):
    # la couverture se relève vers le fond à gauche : plan + léger bombé
    return zplan('classeur',x,y)
MANGA=[(-84.4,-366.3),(-133.9,-198.9),(-240.4,-227.5),(-240.4,-247.6),(-194.3,-400.9)]
FEUILLE_AG=np.array([57.0,-203.3]); 
def feuille():
    # A4 : bord gauche mesuré vers l'avant, bord du fond perpendiculaire
    u=np.array([79.6,-384.8])-FEUILLE_AG; L=np.linalg.norm(u); u=u/L; w=np.array([-u[1],u[0]])
    a=FEUILLE_AG; return [tuple(a+u*210),tuple(a+u*210+w*297),tuple(a+w*297),tuple(a)] , L
def objets():
    R=[]
    add=lambda nom,mat,q: R.append(dict(nom=nom,mat=mat,V=q[0],F=q[1]))
    add('classeur','rouge',prisme(CLASSEUR,0.0,zclasseur))
    add('manga','manga',prisme(MANGA,lambda x,y:max(0,zplan('manga',x,y)-20),lambda x,y:zplan('manga',x,y)))
    f,_=feuille(); add('feuille','papier',prisme(f,lambda x,y:zplan('feuille',x,y)-1.0,lambda x,y:zplan('feuille',x,y)))
    a=np.array(f); c=a.mean(0); 
    add('chemise','noir',prisme([(93,-397),(355,-372),(340,-102.5),(37.2,-235)],lambda x,y:zplan('feuille',x,y)-14,lambda x,y:zplan('feuille',x,y)-1.5))
    add('enceinte','noir',cylindre((-100,115),36,0,52))
    add('pied2','noir',cylindre((-205,160),52,0,8)); add('mat2','noir',cylindre((-205,160),24,8,300))
    add('pied1','noir',cylindre((165,195),70,0,6)); 
    R+=trousse()
    add('mouchoirs','creme',prisme([(-206,-342),(-249,-224),(-354,-262),(-311,-380)],0,44))
    return R
def tout(): return clavier()+ecrans()+objets()
if __name__=='__main__':
    import cv2; from camlib import Track
    tr=Track.load(os.path.join(os.environ.get('PROJET','.'),'')+'sfm/world.json')
    print('longueur bord feuille',feuille()[1])
    G=tout(); print(len(G),'objets')
    def trace(f,out,noms=None,s=1.0):
        im=cv2.imread(os.path.join(os.environ.get('PROJET','.'),'')+f'room/f1080/{f+1:04d}.jpg')
        for g in G:
            if noms and not any(g['nom'].startswith(n) for n in noms): continue
            uv,z=tr.project(g['V'],f); col=(0,255,255) if g['nom'].startswith('touche') else (0,255,0) if g['nom'].startswith('ecran') else (255,120,0)
            for q in g['F']:
                if min(z[list(q)])<60: continue
                p=uv[list(q)]
                if np.abs(p).max()>6000: continue
                cv2.polylines(im,[np.round(p*8).astype(np.int32)],True,col,1,cv2.LINE_AA,3)
        cv2.imwrite(out,im,[1,90])
    trace(250,'sheets/g250.jpg'); trace(24,'sheets/g24.jpg'); trace(0,'sheets/g0.jpg'); trace(120,'sheets/g120.jpg')
