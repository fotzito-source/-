"""Planche de contrôle des images finales : voir_fin.py <dossier> <sortie.jpg> <largeur vignette> images..."""
import sys; from compo_fin import *
from concurrent.futures import ThreadPoolExecutor
dos,out,l=sys.argv[1],sys.argv[2],int(sys.argv[3]); F=[]
for a in sys.argv[4:]: F+=list(range(*[int(v) for v in a.split(':')])) if ':' in a else [int(a)]
F=[f for f in F if os.path.exists(f'{dos}/A{f:04d}.exr')]
def v(f):
    try: im=zone(f,dos,560,640)
    except Exception as e: im=np.zeros((640,560,3),np.uint8)
    im=cv2.resize(im,(l,int(l*640/560)),interpolation=cv2.INTER_AREA); cv2.putText(im,str(f)+('' if os.path.exists(f'{dos}/B{f:04d}.exr') else ' (sans ombre)'),(6,18),0,.5,(0,0,0),3,cv2.LINE_AA); cv2.putText(im,str(f)+('' if os.path.exists(f'{dos}/B{f:04d}.exr') else ' (sans ombre)'),(6,18),0,.5,(0,255,255),1,cv2.LINE_AA); return im
carte(1,24); T=[v(f) for f in F]; n=max(1,2000//l); T+=[np.zeros_like(T[0])]*((-len(T))%n); cv2.imwrite(out,np.vstack([np.hstack(T[i:i+n]) for i in range(0,len(T),n)]),[1,90]); print(len(F),'images',F)
