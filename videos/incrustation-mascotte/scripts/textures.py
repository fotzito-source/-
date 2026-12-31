"""Textures du vrai bureau (vues de dessus et écrans) : elles serviront aux rebonds de lumière et aux reflets sur la mascotte."""
from orthon import *
import geo
tr=Track.load('sfm/world.json')
def sauve(nom,a): 
    a=np.nan_to_num(a).astype(np.float32); cv2.imwrite(f'tex/{nom}.exr',a[:,:,::-1]) if False else np.save(f'tex/{nom}.npy',a); 
    cv2.imwrite(f'tex/{nom}.png',(np.clip(a,0,1)**(1/2.2)*255).astype(np.uint8)[:,:,::-1])
import os; os.makedirs('tex',exist_ok=True)
# écrans : plan vertical (u horizontal, z vertical)
def ecran(o,u,L,b,h,frames,ppm=1.0):
    W,H=int(L*ppm),int((h-b)*ppm); X=np.arange(W)+.5; Y=np.arange(H)+.5; s,z=np.meshgrid(X/ppm,h-Y/ppm); P=(o[None]+np.outer(s.ravel(),u)); P[:,2]=z.ravel(); A=[]
    for f in frames:
        uv,zc=tr.project(P,f); uv=uv.reshape(H,W,2).astype(np.float32); im=lin(cv2.imread(f'room/f1080/{f+1:04d}.jpg')[:,:,::-1].astype(np.float32)/255).astype(np.float32)
        im=cv2.GaussianBlur(im,(0,0),1.0); q=cv2.remap(im,uv[...,0],uv[...,1],cv2.INTER_LINEAR,borderValue=(np.nan,)*3); q[(zc.reshape(H,W)<=50)]=np.nan; A.append(q/G[f])
    return np.nanmedian(np.stack(A),0)
e1=ecran(geo.E1o,geo.E1u,geo.E1L,geo.E1b,geo.E1h,[200,212,224,236,248,256,262,268,274,280,284]); print('écran 1 vu à',np.isfinite(e1[...,0]).mean().round(2),'médiane',np.nanmedian(e1,(0,1)).round(4)); 
m=np.nanmedian(e1[:, :],(0,1)); e1=np.where(np.isfinite(e1),e1,m); sauve('ecran1',e1)
e2=ecran(geo.E2o,geo.E2u,geo.E2L,geo.E2b,geo.E2h,[0,2,4,6,8,10,12,16,20,26,32,38]); print('écran 2 vu à',np.isfinite(e2[...,0]).mean().round(2),'médiane',np.nanmedian(e2,(0,1)).round(4)); m=np.nanmedian(e2,(0,1)); sauve('ecran2',np.where(np.isfinite(e2),e2,m))
# radiances de référence (unités de la vidéo, exposition neutralisée)
O=np.load('sfm/ortho_desk.npy'); F=np.load('sfm/ortho_avant.npy')
z=lambda a,x0,y1,X0,X1,Y0,Y1: np.nanmedian(a[int((y1-Y1)*2):int((y1-Y0)*2),int((X0-x0)*2):int((X1-x0)*2)].reshape(-1,3),0).round(3)
print('sous-main devant',z(O,-250,210,20,120,-150,-105),'feuille',z(O,-250,210,90,180,-290,-215),'rouge',z(F,-320,-40,-60,-20,-240,-160),'bureau derrière',z(O,-250,210,20,90,95,135))
