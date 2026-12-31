"""Suivi de points d'une image à la suivante, au sous-pixel, avec aller-retour de contrôle."""
import cv2, numpy as np, os
cv2.setNumThreads(1)
d='room/f1080'; n=286
g=[cv2.imread(f'{d}/{i+1:04d}.jpg',0) for i in range(n)]
lk=dict(winSize=(21,21),maxLevel=4,criteria=(3,40,0.005))
tracks=[]; cur=np.zeros((0,1,2),np.float32); ids=[]; nxt=0; obs={}
for f in range(n):
    if f and len(cur):
        p,st,_=cv2.calcOpticalFlowPyrLK(g[f-1],g[f],cur,None,**lk); b,st2,_=cv2.calcOpticalFlowPyrLK(g[f],g[f-1],p,None,**lk)
        ok=(st[:,0]==1)&(st2[:,0]==1)&(np.abs(b-cur).max((1,2))<.35)&(p[:,0,0]>12)&(p[:,0,0]<1068)&(p[:,0,1]>12)&(p[:,0,1]<1908)
        cur=p[ok]; ids=[i for i,o in zip(ids,ok) if o]
        for i,q in zip(ids,cur[:,0]): obs[i].append((f,float(q[0]),float(q[1])))
    if len(cur)<900 or f%6==0:
        m=np.full(g[f].shape,255,np.uint8)
        for q in cur[:,0]: cv2.circle(m,(int(q[0]),int(q[1])),14,0,-1)
        new=cv2.goodFeaturesToTrack(g[f],1200-min(1200,len(cur)) or 1,.004,14,mask=m)
        if new is not None:
            cv2.cornerSubPix(g[f],new,(5,5),(-1,-1),(3,30,.01))
            for q in new[:,0]: obs[nxt]=[(f,float(q[0]),float(q[1]))]; ids.append(nxt); nxt+=1
            cur=np.concatenate([cur,new]).astype(np.float32)
L=[(k,v) for k,v in obs.items() if len(v)>=8]
arr=np.array([(k,f,x,y) for k,v in L for f,x,y in v],np.float64); np.save('sfm/klt.npy',arr)
per=np.bincount(arr[:,1].astype(int),minlength=n); print('tracks',len(L),'median length',np.median([len(v) for _,v in L]),'points/frame min',per.min(),'median',np.median(per)); print('weakest frames',np.argsort(per)[:12],np.sort(per)[:12])
