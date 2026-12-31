"""Jeu de la mascotte, image par image (0..285). Produit poses.npz lu par rendu.py.
Histoire : il sort de la trousse, salue, relit la feuille, fête ça au-dessus du clavier, lit le message à l'écran, revient saluer."""
import numpy as np, sys
from math import *
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from camlib import Track
N=286; H=90.0; tr=Track.load('sfm/world.json'); fo=np.load('sfm/focus.npz')['D']; F=np.arange(N); C=np.array([tr.center(f) for f in F])
smooth=lambda x: (lambda t: t*t*t*(t*(6*t-15)+10))(np.clip(x,0,1))
# --------------------------------------------------------------- quaternions
def qa(ax,a): ax=np.asarray(ax,float); return np.r_[cos(a/2),ax/np.linalg.norm(ax)*sin(a/2)]
def qm(a,b): w,x,y,z=a; W,X,Y,Z=b; return np.array([w*W-x*X-y*Y-z*Z,w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W])
X_,Y_,Z_=(1,0,0),(0,1,0),(0,0,1); rad=radians
def piste(k,lisse=0.0):
    """valeurs clés (image, valeur) avec départs et arrivées doux ; paliers respectés"""
    k=sorted(k); f=np.array([a for a,_ in k],float); v=np.array([b for _,b in k],float); y=np.empty(N)
    for i in F:
        j=np.searchsorted(f,i,side='right')-1
        y[i]=v[0] if j<0 else v[-1] if j>=len(f)-1 else v[j]+(v[j+1]-v[j])*smooth((i-f[j])/(f[j+1]-f[j]))
    return gaussian_filter1d(y,lisse,mode='nearest') if lisse else y
def ressort(cible,w=.75,z=.45,x0=None):
    """suivi avec inertie : retard puis léger dépassement (w en rad/image)"""
    x=np.empty(N); p=cible[0] if x0 is None else x0; v=0.0; S=8; h=1/S
    for i in range(N):
        a=cible[i-1] if i else cible[0]
        for s in range(S): c=a+(cible[i]-a)*(s+1)/S; v+=h*(w*w*(c-p)-2*z*w*v); p+=h*v
        x[i]=p
    return x
# --------------------------------------------------------------- trajet (mm)
from traj import TRAJ, REGARD_CORPS, REGARD_TETE
f=np.array([k[0] for k in TRAJ],float); P=np.array([k[1] if k[1][0]!='px' else (lambda o,d,i,z: o+d[0]*z/(tr.R[i]@d[0])[2])(*tr.ray(k[1][1:3],int(k[0])),int(k[0]),k[1][3]) for k in TRAJ],float); V=np.zeros_like(P)
for i in range(1,len(f)-1):
    a,b=(P[i]-P[i-1])/(f[i]-f[i-1]),(P[i+1]-P[i])/(f[i+1]-f[i]); m=np.where(a*b>0,2*a*b/np.where(a+b==0,1,a+b),0); V[i]=m      # moyenne harmonique : pas de dépassement
for i,k in enumerate(TRAJ):
    if len(k)>2 and k[2] is not None: V[i]=k[2]
pos=gaussian_filter1d(CubicHermiteSpline(f,P,V)(F),1.0,axis=0,mode='nearest')
# vol sur place : petit balancement
amp=piste([(0,0),(18,0),(26,1),(285,1)]); pos[:,2]+=amp*2.2*np.sin(2*pi*F/43.0); pos[:,0]+=amp*1.2*np.sin(2*pi*F/61.0+1)
vit=np.gradient(pos,axis=0); acc=np.gradient(gaussian_filter1d(vit,1.0,axis=0),axis=0)
# --------------------------------------------------------------- regards
FE=lambda i: np.array([lit_x[i],lit_y[i],45.0]); 
lit_x=piste([(48,85),(55,85),(65,205),(68,95),(78,215),(82,150),(286,150)],1.0); lit_y=piste([(48,-235),(66,-238),(68,-262),(286,-262)],1.0)      # il parcourt deux lignes de la feuille
MSG=np.array([150.,38.,268.]); 
def cible(n,i):
    if n=='cam': return C[i]
    if n=='feuille': return FE(i)
    if n=='feuilleC': return np.array([140.,-262.,45.])
    if n=='msg': return MSG+np.array([piste_msg[i],piste_msg[i]*.18,0])
    if n=='avant': return pos[i]+vit[i]*[1,1,.3]*40+np.array([0,-30,0])
    return np.array(n,float)
piste_msg=piste([(196,-40),(206,-40),(222,70),(286,70)],1.0)
def angles(n,i): d=cible(n,i)-pos[i]; return atan2(d[0],-d[1]),atan2(d[2],hypot(d[0],d[1]))
def suivi(R):
    """R : [(début, fin de la transition, cible, décalage de lacet en degrés, tours complets)]"""
    y=np.empty(N); e=np.empty(N)
    for i in F:
        a,b=angles(R[0][2],i); a+=rad(R[0][3]); tour=0
        for (f0,f1,n,dec,t) in R[1:]:
            w=float(smooth((i-f0)/(f1-f0))); 
            if w<=0: break
            a2,b2=angles(n,i); a2+=rad(dec); d=(a2-a+pi)%(2*pi)-pi; d+=2*pi*t; a+=d*w; b+=(b2-b)*w
        y[i]=a; e[i]=b
    return np.unwrap(y),e
yc,ec=suivi(REGARD_CORPS); yt,et=suivi(REGARD_TETE)
yc=ressort(yc,.62,.62); yt=ressort(yt,.95,.62); ec=ressort(ec,.5,.8); et=ressort(et,.8,.65)
# --------------------------------------------------------------- inclinaison due au vol
vh=np.linalg.norm(vit[:,:2],axis=1)
pen=rad(26)*np.tanh(vit[:,:2]/14.0)+rad(12)*np.tanh(acc[:,:2]/3.5); pen=np.stack([ressort(pen[:,0],.7,.55),ressort(pen[:,1],.7,.55)],1)
from traj import JEU
J={k:piste(v) for k,v in JEU.items() if k not in('salut_onde',)}
onde=np.zeros(N)
for (a,b,am,per) in JEU['salut_onde']: onde+=am*np.sin(2*pi*(F-a)/per)*smooth((F-a)/4)*smooth((b-F)/5)
bras_y=ressort(J['bras_y']-1.6*np.clip(vit[:,2],-12,12),.85,.5)+onde; bras_x=ressort(J['bras_x'],.8,.55); bras_z=ressort(J['bras_z'],.8,.55)
livre=ressort(J['livre']-1.1*np.clip(vit[:,2],-12,12)+3*np.sin(2*pi*F/43.0+.8),.7,.5); incl=ressort(J['incl'],.7,.5); hoche=ressort(J['hoche'],1.1,.5); roul=ressort(J['roulis'],.7,.55); tang=ressort(J['tangage'],.7,.6)
ec_=J['ecrase']; dyn=1+np.clip(acc[:,2]*0-0,0,0)
rot=np.empty((N,4)); rt=np.empty((N,4)); rs=np.empty((N,4)); rl=np.empty((N,4)); ech=np.empty((N,3)); oe=np.ones((N,3)); u=np.array([0,0,1.])
for i in F:
    ax=np.array([-pen[i,1],pen[i,0],0]); an=float(np.linalg.norm(ax)); q=qa(ax,an) if an>1e-6 else np.array([1.,0,0,0])
    q=qm(q,qa(Z_,yc[i])); q=qm(q,qa(X_,-ec[i]*.30+rad(tang[i]))); q=qm(q,qa(Y_,rad(roul[i]))); rot[i]=q
    dy=np.clip((yt[i]-yc[i]+pi)%(2*pi)-pi,-rad(58),rad(58)); rt[i]=qm(qm(qa(Z_,dy),qa(X_,-np.clip(et[i]*.62,-rad(34),rad(26))+rad(hoche[i]))),qa(Y_,rad(incl[i])))
    rs[i]=qm(qm(qa(Z_,rad(bras_z[i])),qa(X_,rad(bras_x[i]))),qa(Y_,rad(bras_y[i]))); rl[i]=qa(X_,rad(livre[i]))
    s=ec_[i]; ech[i]=H*np.array([s**-.5,s**-.5,s]); oe[i]=[J['oeil_l'][i],1,J['oeil_h'][i]]
for a in (rot,rt,rs,rl):
    for i in range(1,N):
        if a[i]@a[i-1]<0: a[i]=-a[i]
# --------------------------------------------------------------- mise au point : la mascotte ne dépasse jamais un flou de ~1,7 px
z=np.array([(tr.R[i]@pos[i]+tr.t[i])[2] for i in F]); m=1.7/6426; fA=1/np.clip(1/fo,1/z-m,1/z+m)
np.savez('poses.npz',loc=pos,rot=rot,ech=ech,r_tete=rt,r_salut=rs,r_livre=rl,e_oeilD=oe,e_oeilG=oe,mise_au_point=fo,mise_au_point_A=fA)
if __name__=='__main__':
    from cles import infos
    for i in list(range(0,24,3))+list(range(24,286,8))+[285]:
        k=infos(i,pos[i],yc[i]); print(f"{i:3d} ({pos[i][0]:5.0f},{pos[i][1]:5.0f},{pos[i][2]:4.0f}) u {k['u']:5.0f} v {k['v']:5.0f} taille {k['taille']*H/100:4.0f} prof {k['prof']:4.0f} garde {k['garde']:4.0f} flou vrai {k['flou']:5.1f} vitesse {np.linalg.norm(vit[i]):4.1f} mm/im  corps {degrees(yc[i]):5.0f}° tête {degrees(yt[i]-yc[i]):4.0f}°")
