"""Netteté locale de chaque point suivi, dans chaque image (énergie du gradient, insensible à l'exposition)."""
import numpy as np, cv2, pycolmap
from multiprocessing import Pool
from camlib import Track
cv2.setNumThreads(1); tr=Track.load('sfm/world.json')
def un(a):
    f,xy=a; im=cv2.imread(f'room/f1080/{f+1:04d}.jpg',0).astype(np.float32); m=cv2.GaussianBlur(im,(0,0),6)
    gx=cv2.Sobel(im,cv2.CV_32F,1,0,ksize=3)/8; gy=cv2.Sobel(im,cv2.CV_32F,0,1,ksize=3)/8
    e=cv2.GaussianBlur(gx*gx+gy*gy,(0,0),5)/np.maximum(m,12)**2
    v=cv2.GaussianBlur((im-m)**2,(0,0),8)/np.maximum(m,12)**2
    q=lambda I: cv2.remap(I,xy[:,0].astype(np.float32).reshape(-1,1),xy[:,1].astype(np.float32).reshape(-1,1),cv2.INTER_LINEAR)[:,0]
    return f,q(e),q(v)
if __name__=='__main__':
    rec=pycolmap.Reconstruction('sfm/glo/0'); J=[]; ids={}
    for im in rec.images.values():
        f=int(im.name.split('.')[0])-1; pts=[(p.xy,p.point3D_id) for p in im.points2D if p.has_point3D()]
        J.append((f,np.array([p[0] for p in pts]))); ids[f]=np.array([p[1] for p in pts])
    F,I,E,V=[],[],[],[]
    with Pool(4) as p:
        for f,e,v in p.imap_unordered(un,J,4): F.append(np.full(len(e),f)); I.append(ids[f]); E.append(e); V.append(v)
    # profondeur de chaque point dans chaque image (mm) : similitude COLMAP -> monde
    A=[];B=[]
    for im in rec.images.values(): A.append(im.projection_center()); B.append(tr.center(int(im.name.split('.')[0])-1))
    A,B=np.array(A),np.array(B); ca,cb=A.mean(0),B.mean(0); U,s,Vt=np.linalg.svd((B-cb).T@(A-ca)); D=np.diag([1,1,np.sign(np.linalg.det(U@Vt))]); R=U@D@Vt; k=np.trace(np.diag(s)@D)/((A-ca)**2).sum(); t=cb-k*R@ca
    X={i:k*R@p.xyz+t for i,p in rec.points3D.items()}
    F,I,E,V=map(np.concatenate,(F,I,E,V)); P=np.array([X[i] for i in I]); Z=np.array([ (tr.R[f]@p+tr.t[f])[2] for f,p in zip(F,P)])
    np.savez('sfm/focus_obs.npz',F=F,I=I,E=E,V=V,Z=Z,P=P); print(len(F),'mesures, profondeurs (mm) 5/50/95 %',np.percentile(Z,[5,50,95]).round())
