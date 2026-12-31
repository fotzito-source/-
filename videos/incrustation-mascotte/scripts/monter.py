"""Assemblage final en 4K (2160x3840), dans le format natif de la vidéo (YUV 4:2:0 8 bits).
Seule la différence apportée par la mascotte, ses ombres et ses reflets est ajoutée : partout ailleurs la vidéo d'origine reste identique au bit près.
usage : monter.py <dossier rendu> <dossier sortie> <début> <fin> [dossier des reflets]    -> une image .yuv par image vidéo"""
import sys,subprocess; from compo import *; from reglages import *; from sur_ecran import ajoute_reflet,zone_reflet,adoucir_trousse; cv2.setNumThreads(1)
dos,out,a0,b0=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); rfl=sys.argv[5] if len(sys.argv)>5 else 'reflets'; K=2; M=24; W,H=1080*K,1920*K; os.makedirs(out,exist_ok=True); n=W*H*3//2; U_,V_=carte(K,M); KR,KG,KB=.2126,.7152,.0722
P=subprocess.Popen(['ffmpeg','-v','quiet','-threads','2','-i',S+'video.mov','-map','0:v:0','-fps_mode','passthrough','-f','rawvideo','-pix_fmt','yuv420p','-'],stdout=subprocess.PIPE,bufsize=1<<24)
def rvb(Y,U,V):      # YUV BT.709 -> RVB 0..1
    y=(Y.astype(np.float32)-16)/219; s=(Y.shape[1],Y.shape[0]); cb=(cv2.resize(U.astype(np.float32),s,interpolation=cv2.INTER_LINEAR)-128)/224; cr=(cv2.resize(V.astype(np.float32),s,interpolation=cv2.INTER_LINEAR)-128)/224; r=y+2*(1-KR)*cr; b=y+2*(1-KB)*cb; return np.clip(np.stack([r,(y-KR*r-KB*b)/KG,b],-1),0,1)
def couche(chemin,nom,interp):
    L=lire(chemin); z=json.load(open(chemin[:-3]+'json')); s=K/z['k']; C=L['ViewLayer.'+nom]; C=nettoie(C[...,:3]) if 'Catcher' in nom else C[...,:3] if nom!='Combined' else C
    if s!=1: C=cv2.resize(np.nan_to_num(C,nan=1.0 if 'Catcher' in nom else 0),(int(round(C.shape[1]*s)),int(round(C.shape[0]*s))),interpolation=interp)
    return C,int(round(z['x0']*s)),int(round(z['y0']*s))
def poser(C,x0,y0): F=np.zeros(((1920+2*M)*K,(1080+2*M)*K,C.shape[2]),np.float32); h,w=min(C.shape[0],F.shape[0]-y0),min(C.shape[1],F.shape[1]-x0); F[y0:y0+h,x0:x0+w]=C[:h,:w]; return F
def demi(D): h=cv2.sepFilter2D(D,-1,np.array([.25,.5,.25],np.float32),np.array([1],np.float32))[:,::2]; return (h[0::2]+h[1::2])/2      # couleur sous-échantillonnée comme dans la vidéo
for f in range(b0):
    raw=P.stdout.read(n)
    if len(raw)<n: raise SystemExit(f'image {f} absente')
    if f<a0 or os.path.exists(f'{out}/{f:04d}.yuv'): continue
    b=np.frombuffer(raw,np.uint8).copy(); Y,U,V=b[:W*H].reshape(H,W),b[W*H:W*H*5//4].reshape(H//2,W//2),b[W*H*5//4:].reshape(H//2,W//2)
    fa,fb=f'{dos}/A{f:04d}.exr',f'{dos}/B{f:04d}.exr'; ia,ib=os.path.exists(fa),os.path.exists(fb); rr=zone_reflet(f,rfl)
    if not(ia or ib or rr): b.tofile(f'{out}/{f:04d}.yuv'); continue      # mascotte hors champ : image d'origine
    if ib: B,xb,yb=couche(fb,'Shadow Catcher',cv2.INTER_CUBIC)
    if ia: A,xa,ya=couche(fa,'Combined',cv2.INTER_CUBIC); E,_,_=couche(fa,'Emission',cv2.INTER_LINEAR)
    else: xa,ya=((xb+B.shape[1]//2,yb+B.shape[0]//2) if ib else ((rr[0]+M)*K,(rr[1]+M)*K)); A=np.zeros((4,4,4),np.float32); E=np.zeros((4,4,3),np.float32)
    if not ib: xb,yb=xa,ya; B=np.ones((4,4,3),np.float32)
    m=np.ones(B.shape[:2],np.float32); r=np.linspace(0,1,BORD*K,dtype=np.float32)      # bord de la zone d'ombre fondu
    if min(B.shape[:2])>2*len(r):
        if xb>2*K: m[:,:len(r)]*=r
        if yb>2*K: m[:len(r)]*=r[:,None]
        if xb+B.shape[1]<(1080+2*M-2)*K: m[:,-len(r):]*=r[::-1]
        if yb+B.shape[0]<(1920+2*M-2)*K: m[-len(r):]*=r[::-1,None]
    B=(B-1)*m[...,None]; hal=80*K; pair=lambda v: int(v)//2*2      # zone de travail : mascotte + halo + ombres
    x0=pair(max(0,min(xa-hal,xb)-M*K-8*K)); y0=pair(max(0,min(ya-hal,yb)-M*K-8*K)); x1=pair(min(W,max(xa+A.shape[1]+hal,xb+B.shape[1])-M*K+8*K)); y1=pair(min(H,max(ya+A.shape[0]+hal,yb+B.shape[0])-M*K+8*K))
    if rr: x0,y0,x1,y1=min(x0,pair(rr[0]*K)),min(y0,pair(rr[1]*K)),max(x1,pair(min(W,rr[2]*K+K))),max(y1,pair(min(H,rr[3]*K+K)))
    z=np.s_[y0:y1,x0:x1]; zc=np.s_[y0//2:y1//2,x0//2:x1//2]; u,v=U_[z],V_[z]
    AA=cv2.remap(poser(A,xa,ya),u,v,cv2.INTER_CUBIC)
    AA=cv2.GaussianBlur(AA,(0,0),flou(f)*K)
    a=np.clip(AA[...,3:4],0,1); rgb=np.maximum(AA[...,:3],0); sh=adoucir_trousse(cv2.remap(poser(B,xb,yb),u,v,cv2.INTER_LINEAR),f,K,x0,y0); EE=cv2.remap(poser(E*np.clip(A[...,3:4],0,1),xa,ya),u,v,cv2.INTER_LINEAR)
    p0=rvb(Y[z],U[zc],V[zc]); po=lin(p0); g=G[f].astype(np.float32); pl=ajoute_reflet(po,f,g,rfl,K,x0,y0); h=cv2.resize(EE*g,None,fx=1/K,fy=1/K,interpolation=cv2.INTER_AREA); hh=cv2.GaussianBlur(h,(0,0),4)*HALO[0]+cv2.GaussianBlur(h,(0,0),24)*HALO[1]; hh=cv2.resize(hh,(pl.shape[1],pl.shape[0]),interpolation=cv2.INTER_LINEAR)
    v0=voile(f)*g; res=np.clip((np.maximum(pl-v0,0)*(1+sh)+np.minimum(pl,v0))*(1-a)+capteur(rgb*g)+a*v0+hh,0,1); D=enc(res)-enc(po); dy=KR*D[...,0]+KG*D[...,1]+KB*D[...,2]; dcb=demi(224*(D[...,2]-dy)/(2*(1-KB))); dcr=demi(224*(D[...,0]-dy)/(2*(1-KR))); dy=219*dy; rng=np.random.default_rng(f)
    # là où la mascotte couvre l'image, il ne doit rien rester de la vidéo (détails de couleur perdus à la conversion)
    y0_=KR*p0[...,0]+KG*p0[...,1]+KB*p0[...,2]; aa=a[...,0]; ah=demi(aa); dy=dy-aa*(Y[z]-(16+219*y0_)); dcb=dcb-ah*(U[zc]-(128+demi(224*(p0[...,2]-y0_)/(2*(1-KB))))); dcr=dcr-ah*(V[zc]-(128+demi(224*(p0[...,0]-y0_)/(2*(1-KR)))))
    for C,s,d,lo,hi in ((Y,z,dy,16,235),(U,zc,dcb,16,240),(V,zc,dcr,16,240)):
        o=C[s].astype(np.float32); q=np.abs(d)>.05; C[s]=np.where(q,np.clip(np.round(o+d+(rng.random(d.shape,np.float32)-.5)*np.clip(np.abs(d),0,1)*.9),lo,hi),o).astype(np.uint8)
    b.tofile(f'{out}/{f:04d}.yuv')
P.kill()
