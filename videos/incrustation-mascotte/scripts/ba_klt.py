"""Ajustement final sur les pistes KLT. ba_klt.py entrée.json sortie.json [modele: simple|radial2|perframe]"""
import sys, time, numpy as np, pycolmap
from camlib import *
from refine import triangulate_all
def run(tr, kl, mode='radial', iters=40, thr=2.5, rounds=3, loss=0.6, threads=2, X=None, verbose=True):
    kl=kl.copy()
    for r in range(rounds):
        if X is None: X=triangulate_all(tr,kl)
        # rejet des observations aberrantes
        keep=np.zeros(len(kl),bool); P=np.array([X.get(int(t),(np.nan,)*3) for t in kl[:,0]])
        for f in np.unique(kl[:,1]).astype(int):
            m=(kl[:,1]==f)&np.isfinite(P[:,0])
            if not m.any() or not tr.valid[f]: continue
            uv,z=tr.project(P[m],f); d=np.hypot(*(uv-kl[m,2:]).T); keep[np.where(m)[0]]=(d<(thr*(3 if r==0 else 1)))&(z>0)
        O=kl[keep]; n,c=np.unique(O[:,0],return_counts=True); good=set(n[c>=6].astype(int)); O=O[[int(t) in good for t in O[:,0]]]
        rec=pycolmap.Reconstruction()
        K,dist=tr.K,tr.dist
        def mk(cid,k): 
            if mode=='perframe': return pycolmap.Camera(model='SIMPLE_RADIAL',width=1080,height=1920,params=[k[0,0],k[0,2],k[1,2],dist[0]],camera_id=cid)
            if mode=='opencv': return pycolmap.Camera(model='OPENCV',width=1080,height=1920,params=[k[0,0],k[1,1],k[0,2],k[1,2],*dist[:4]],camera_id=cid)
            return pycolmap.Camera(model='RADIAL',width=1080,height=1920,params=[k[0,0],k[0,2],k[1,2],dist[0],dist[1]],camera_id=cid)
        fr=[f for f in range(tr.n) if tr.valid[f] and (O[:,1]==f).sum()>=20]
        if mode=='perframe':
            for f in fr: rec.add_camera_with_trivial_rig(mk(f+1,tr.Kf(f)))
        else: rec.add_camera_with_trivial_rig(mk(1,tr.K if tr.K.ndim==2 else tr.K.mean(0)))
        idx={}
        for f in fr:
            o=O[O[:,1]==f]; im=pycolmap.Image(name=f'{f+1:04d}.jpg',keypoints=o[:,2:4].astype(np.float64),camera_id=(f+1 if mode=='perframe' else 1),image_id=f+1)
            pose=pycolmap.Rigid3d(pycolmap.Rotation3d(tr.R[f]),tr.t[f]); rec.add_image_with_trivial_frame(im,pose)
            for i,t in enumerate(o[:,0].astype(int)): idx.setdefault(t,[]).append((f+1,i))
        pid={}
        for t,els in idx.items():
            if len(els)<4: continue
            T=pycolmap.Track(); [T.add_element(a,b) for a,b in els]; pid[t]=rec.add_point3D(X[t],T)
        op=pycolmap.BundleAdjustmentOptions(); op.print_summary=False; op.ceres.loss_function_type=pycolmap.LossFunctionType.SOFT_L1 if hasattr(pycolmap,'LossFunctionType') else op.ceres.loss_function_type
        op.ceres.loss_function_scale=loss; op.ceres.solver_options.max_num_iterations=iters; op.ceres.solver_options.num_threads=threads; op.ceres.solver_options.function_tolerance=1e-6
        t0=time.time(); pycolmap.bundle_adjustment(rec,op)
        R,t_,v=tr.R.copy(),tr.t.copy(),np.zeros(tr.n,bool); Ks=np.repeat((tr.K if tr.K.ndim==2 else tr.K.mean(0))[None],tr.n,0)
        for im in rec.images.values():
            f=int(im.name[:4])-1; p=im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world; R[f]=p.rotation.matrix(); t_[f]=p.translation; v[f]=True
            c=rec.cameras[im.camera_id]; q=list(map(float,c.params))
            if mode=='opencv': Ks[f]=[[q[0],0,q[2]],[0,q[1],q[3]],[0,0,1]]; d=[*q[4:8],0]
            elif mode=='perframe': Ks[f]=[[q[0],0,q[1]],[0,q[0],q[2]],[0,0,1]]; d=[q[3],0,0,0,0]
            else: Ks[f]=[[q[0],0,q[1]],[0,q[0],q[2]],[0,0,1]]; d=[q[3],q[4],0,0,0]
        tr=Track(Ks if mode=='perframe' else Ks[fr[0]],d,R,t_,valid=v); X={t:np.array(rec.points3D[p].xyz) for t,p in pid.items()}
        P=np.array([X.get(int(t),(np.nan,)*3) for t in O[:,0]]); e=np.full(len(O),np.nan)
        for f in fr:
            m=(O[:,1]==f)&np.isfinite(P[:,0]); uv,_=tr.project(P[m],f); e[m]=np.hypot(*(uv-O[m,2:]).T)
        if verbose: print(f'tour {r+1}: {len(fr)} images, {len(X)} points, {len(O)} obs, {time.time()-t0:.1f}s, erreur médiane {np.nanmedian(e):.3f} px, 95% {np.nanpercentile(e,95):.3f}, f={tr.Kf(fr[0])[0,0]:.1f}, dist={np.round(tr.dist,4)}',flush=True)
        kl=O
    return tr,X,O,e
if __name__=='__main__':
    tr=Track.load(sys.argv[1]); kl=np.load(ROOT/'sfm/klt.npy'); mode=sys.argv[3] if len(sys.argv)>3 else 'radial'
    if tr.dist.shape[0]<5: tr.dist=np.r_[tr.dist,np.zeros(5-len(tr.dist))]
    tr,X,O,e=run(tr,kl,mode); tr.save(sys.argv[2]); np.savez(sys.argv[2].replace('.json','_pts.npz'),ids=np.array(list(X)),X=np.array(list(X.values())),obs=O,err=e)
