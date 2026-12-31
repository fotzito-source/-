"""Aperçu 1080p avec les réglages de l'assemblage final (mêmes formules que monter.py)."""
import os
from compo import *; from reglages import *; from sur_ecran import ajoute_reflet,adoucir_trousse
RFT=os.environ.get('RFT','reflets')
def plaque(f,k=1):      # images extraites avec la bonne conversion de couleur (BT.709)
    im=cv2.imread(S+f'room/f709/{f+1:04d}.jpg')[:,:,::-1].astype(np.float32)/255
    return im if k==1 else cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC)
def fin(f,dos,k=1,marge=24):
    W,H=int((1080+2*marge)*k),int((1920+2*marge)*k); p=plaque(f,k); pl=lin(p); g=G[f].astype(np.float32); u,v=carte(k,marge)
    A=np.zeros((H,W,4),np.float32); E=np.zeros((H,W,3),np.float32); sh=np.zeros((H,W,3),np.float32); fa=f'{dos}/A{f:04d}.exr'; fb=f'{dos}/B{f:04d}.exr'
    if os.path.exists(fa):
        L=lire(fa); z=json.load(open(fa[:-3]+'json')); C=L['ViewLayer.Combined']; e=L['ViewLayer.Emission'][...,:3]; s=k/z['k']; x0,y0=int(round(z['x0']*s)),int(round(z['y0']*s))
        if s!=1: C=cv2.resize(C,None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC); e=cv2.resize(e,None,fx=s,fy=s,interpolation=cv2.INTER_LINEAR)
        h,w=C.shape[:2]; h,w=min(h,H-y0),min(w,W-x0); A[y0:y0+h,x0:x0+w]=C[:h,:w]; E[y0:y0+h,x0:x0+w]=(e*np.clip(C[...,3:4],0,1))[:h,:w]
    if os.path.exists(fb):
        L=lire(fb); z=json.load(open(fb[:-3]+'json')); C=nettoie(L['ViewLayer.Shadow Catcher'][...,:3]); s=k/z['k']; C=cv2.resize(C,(int(round(C.shape[1]*s)),int(round(C.shape[0]*s))),interpolation=cv2.INTER_CUBIC); x0,y0=int(round(z['x0']*s)),int(round(z['y0']*s))
        h,w=C.shape[:2]; h,w=min(h,H-y0),min(w,W-x0); n=min(BORD,h//2,w//2); m=np.ones((h,w),np.float32); r=np.linspace(0,1,n,dtype=np.float32)
        if x0>2: m[:,:n]*=r
        if y0>2: m[:n]*=r[:,None]
        if x0+w<W-2: m[:,-n:]*=r[::-1]
        if y0+h<H-2: m[-n:]*=r[::-1,None]
        sh[y0:y0+h,x0:x0+w]=(C[:h,:w]-1)*m[...,None]
    A=cv2.remap(A,u,v,cv2.INTER_CUBIC); A=cv2.GaussianBlur(A,(0,0),flou(f)*k); a=np.clip(A[...,3:4],0,1); rgb=np.maximum(A[...,:3],0); sh=adoucir_trousse(cv2.remap(sh,u,v,cv2.INTER_LINEAR),f,k); E=cv2.remap(E,u,v,cv2.INTER_LINEAR)*g; v0=voile(f)*g
    pl=ajoute_reflet(pl,f,g,RFT,k) if RFT else pl
    r=(np.maximum(pl-v0,0)*(1+sh)+np.minimum(pl,v0))*(1-a)+capteur(rgb*g)+a*v0+cv2.GaussianBlur(E,(0,0),4*k)*HALO[0]+cv2.GaussianBlur(E,(0,0),24*k)*HALO[1]; return p,r,a
def zone(f,dos,w=600,h=700,dy=0):
    p,r,a=fin(f,dos); im=sortie(r,f)[:,:,::-1]; ys,xs=np.where(a[...,0]>.5); cx,cy=int(xs.mean()),int(ys.mean())+dy; x=int(np.clip(cx-w/2,0,1080-w)); y=int(np.clip(cy-h/2,0,1920-h)); return im[y:y+h,x:x+w]
if __name__=='__main__':
    dos,out=sys.argv[1:3]; cv2.setNumThreads(1); L=[zone(int(f),dos) for f in sys.argv[3:]]; cv2.imwrite(out,np.hstack(L),[1,92])
