"""Pose sur l'image le reflet calculé par reflet.py : la mascotte cache le reflet de la pièce déjà filmé et ajoute sa propre lumière."""
import os,cv2,numpy as np,geo; from camlib import Track
S=os.path.join(os.environ.get('PROJET','.'),''); tr=Track.load(S+'sfm/world.json'); eE=np.nan_to_num(np.load(S+'sfm/ecran_plancher.npz')['e'],nan=.02).astype(np.float32); o_,u_,n_=geo.E1o,geo.E1u,geo.E1n
TEINTE=np.array([1.0,.9,1.15],np.float32)      # couleur du reflet de la pièce dans la dalle, mesurée sur les zones sombres du fond d'écran
def zone_reflet(f,dos):
    """rectangle utile du reflet, en pixels 1080x1920, ou None"""
    c=f'{dos}/R{f:04d}.npz'
    if not os.path.exists(c): return None
    z=np.load(c); return None if 'X' not in z.files else (int(z['X'][0]),int(z['Y'][0]),int(z['X'][-1])+1,int(z['Y'][-1])+1)
def dalle(P,t,k,f,forme):
    """masque de la partie allumable de l'écran, bords adoucis. P : points de la dalle vus par une grille de pixels (et non le contour projeté,
    qui se déforme dès qu'un coin de l'écran sort du champ)"""
    x=(P-o_)@u_; d=np.minimum(np.minimum(x-1,geo.E1L-1-x),np.minimum(P[:,2]-geo.E1b-16,geo.E1h-2-P[:,2])); z=np.maximum((P@tr.R[f].T+tr.t[f])[:,2],60)
    return np.where(t>0,d*1725*k/z,-99).reshape(forme).astype(np.float32)      # distance au bord, en pixels
def ajoute_reflet(pl,f,g,dos,k=1,x0=0,y0=0):
    """pl : image linéaire, dont le coin est (x0,y0) à l'échelle k ; renvoie l'image avec le reflet"""
    r=zone_reflet(f,dos)
    if r is None: return pl
    z=np.load(f'{dos}/R{f:04d}.npz'); X,Y=z['X'],z['Y']; pas=float(X[1]-X[0]); h,w=pl.shape[:2]; a,b,c,d=[int(v*k) for v in r]; a,b,c,d=max(a-x0,0),max(b-y0,0),min(c-x0,w),min(d-y0,h)
    if c-a<8 or d-b<8: return pl
    u=((np.arange(a,c)+x0+.5)/k-.5-X[0])/pas; v=((np.arange(b,d)+y0+.5)/k-.5-Y[0])/pas; U,V=np.meshgrid(u.astype(np.float32),v.astype(np.float32)); fl=lambda x: cv2.GaussianBlur(x,(0,0),.7)
    bord=np.zeros_like(z['al']); bord[1:-1,1:-1]=1; al=np.clip(cv2.remap(fl(z['al'])*bord,U,V,cv2.INTER_CUBIC,borderValue=0),0,1)[...,None]; L=np.maximum(cv2.remap(fl(z['L'])*bord[...,None],U,V,cv2.INTER_CUBIC,borderValue=0),0); q=pl[b:d,a:c]
    # reflet de la pièce déjà présent dans la vidéo : image moins lumière propre de l'écran, en basse fréquence (sans le texte ni les icônes)
    e=max(1,int(4*k)); xs=np.arange(a,c,e); ys=np.arange(b,d,e); XX,YY=np.meshgrid(xs,ys); o,D=tr.ray(np.c_[(XX.ravel()+x0+.5)/k-.5,(YY.ravel()+y0+.5)/k-.5],f); t=((o_-o)@n_)/(D@n_); P=o+D*t[:,None]; mx=((((P-o_)@u_)-.5)/2).reshape(XX.shape).astype(np.float32); my=((geo.E1h-P[:,2]-.5)/2).reshape(XX.shape).astype(np.float32)
    pr=cv2.remap(eE,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)*g; qb=cv2.resize(cv2.GaussianBlur(q,(0,0),1.5*k),(XX.shape[1],XX.shape[0]),interpolation=cv2.INTER_AREA); R=np.maximum(qb-pr,0)
    n=int(9*1725/np.median(np.linalg.norm(P-o,axis=1))/4)|1; R=cv2.erode(R,np.ones((n,n))); R=(R/TEINTE).min(-1,keepdims=True)*TEINTE; R=cv2.GaussianBlur(R,(0,0),2.5)      # ni les icônes (moins de 9 mm), ni une zone colorée de l'écran ne sont prises pour un reflet
    R=cv2.resize(R,(c-a,d-b),interpolation=cv2.INTER_LINEAR)
    m=cv2.remap(dalle(P,t,k,f,XX.shape),*np.meshgrid((np.arange(c-a,dtype=np.float32))/e,(np.arange(d-b,dtype=np.float32))/e),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); m=np.clip(m/(3*k)+.5,0,1)[...,None]; s=pl.copy(); s[b:d,a:c]=np.maximum(q+m*(L*g-al*np.minimum(R,q*.95)),0); return s
_T=np.concatenate([np.asarray(g['V'],float) for g in geo.trousse()]); _T[:,2]=np.maximum(_T[:,2],0)
def adoucir_trousse(sh,f,k=1,x0=0,y0=0,fin=24):
    """La vraie trousse est en tissu souple, son volume invisible a des faces planes : l'ombre y est adoucie pour effacer les arêtes droites."""
    if f>=fin: return sh
    uv,z=tr.project(_T,f); q=((uv[z>60]+.5)*k-.5-[x0,y0]).astype(np.float32); h,w=sh.shape[:2]; m=np.zeros((h,w),np.uint8); cv2.fillConvexPoly(m,cv2.convexHull(np.round(np.clip(q,-9000,9000)).astype(np.int32)),255); e=int(8*k)|1; m=cv2.GaussianBlur(cv2.dilate(m,np.ones((e,e),np.uint8)).astype(np.float32)/255,(0,0),7*k)[...,None]
    return sh*(1-m)+cv2.GaussianBlur(sh,(0,0),8*k)*m
