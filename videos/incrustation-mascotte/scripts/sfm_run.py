"""Première reconstruction de la caméra (COLMAP) : points communs entre images voisines."""
import pycolmap, time, pathlib, sys, os
root=pathlib.Path(os.environ.get('PROJET','.')); db=root/'sfm/db.db'
if db.exists(): db.unlink()
t=time.time()
ro=pycolmap.ImageReaderOptions(); ro.camera_model='OPENCV'
# rough prior: phone main camera ~26 mm equiv -> f ~ 0.75*1920 px on the long side (video crop makes it a bit longer)
f=1500; ro.camera_params=f'{f},{f},540,960,0,0,0,0'
fo=pycolmap.FeatureExtractionOptions(); fo.num_threads=3; fo.sift.max_num_features=6000; fo.sift.peak_threshold=0.003
pycolmap.extract_features(db, root/'room/f1080', camera_mode=pycolmap.CameraMode.SINGLE, reader_options=ro, extraction_options=fo)
print('extract',round(time.time()-t,1),flush=True); t=time.time()
mo=pycolmap.FeatureMatchingOptions(); mo.num_threads=3
po=pycolmap.SequentialPairingOptions(); po.overlap=12; po.quadratic_overlap=True; po.loop_detection=False
pycolmap.match_sequential(db, matching_options=mo, pairing_options=po)
print('match',round(time.time()-t,1),flush=True)
