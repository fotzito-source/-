"""Reconstruction avec un seul objectif pour toute la vidéo : une focale et un terme de distorsion."""
import os
import pycolmap, time, pathlib, sys, sqlite3, shutil, numpy as np
root=pathlib.Path(os.environ.get('PROJET','.')); src=root/'sfm/db.db'; db=root/'sfm/db2.db'; shutil.copy(src,db)
# simple shared lens: one focal + one radial term, starting from a realistic phone value
c=sqlite3.connect(db); cam=np.array([1620.,540.,960.,0.0],np.float64)
print(c.execute('select camera_id,model,width,height,prior_focal_length from cameras').fetchall())
c.execute('update cameras set model=2, params=?, prior_focal_length=1',(cam.tobytes(),)); c.commit(); c.close()
mode=sys.argv[1]; out=root/f'sfm/{mode}'; shutil.rmtree(out,ignore_errors=True); out.mkdir()
t=time.time()
if mode=='inc':
    o=pycolmap.IncrementalPipelineOptions(); o.num_threads=2; o.multiple_models=False; o.ba_refine_focal_length=False; o.ba_refine_extra_params=False
    o.mapper.init_min_tri_angle=8; o.mapper.abs_pose_max_error=8; o.mapper.init_min_num_inliers=100
    o.ba_global_max_num_iterations=20
    r=pycolmap.incremental_mapping(db, root/'room/f1080', out, options=o)
else:
    o=pycolmap.GlobalPipelineOptions() if hasattr(pycolmap,'GlobalPipelineOptions') else None
    r=pycolmap.global_mapping(db, root/'room/f1080', out, **({'options':o} if o else {}))
print('time',round(time.time()-t,1))
for k,m in r.items():
    print(k, m.summary()); [print(c.model,[round(float(x),4) for x in c.params]) for c in m.cameras.values()]
