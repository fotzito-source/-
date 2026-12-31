"""Rendu en deux passes. usage : rendu.py <A|B> <poses.npz> <dossier> <images...>   (images : 0-based ; a:b:c accepté)
A = la mascotte seule (cachée par les vrais objets, éclairée par eux) ; B = ce qu'elle change sur le vrai décor (ombres, reflets, lueur)."""
import os
import time; from scene import *
ps,fic,dos=sys.argv[1:4]; IM=[]
for a in sys.argv[4:]:
    if ':' in a: IM+=list(range(*[int(v) for v in a.split(':')]))
    else: IM.append(int(a))
os.makedirs(dos,exist_ok=True); IM=[f for f in IM if not os.path.exists(f'{dos}/{ps}{f:04d}.exr')]
if not IM: sys.exit()
D=np.load(fic,allow_pickle=True); k=float(os.environ.get('K',1.0 if ps=='A' else .5)); ech=int(os.environ.get('ECH',24 if ps=='A' else 20))
sc=neuf(ech=ech,seuil=float(os.environ.get('SEUIL',.01)),fils=int(os.environ.get('FILS',1))); sc.cycles.adaptive_min_samples=int(os.environ.get('MIN',0)); sc.render.use_persistent_data=True; assert abs(k*24-round(k*24))<1e-6,'K doit être un multiple de 1/24 (0,25  0,375  0,5  0,625  1) : sinon Blender tronque la taille'; sc.render.resolution_x=int(round(sc.render.resolution_x*k)); sc.render.resolution_y=int(round(sc.render.resolution_y*k))
cam,tr=camera(sc,D['mise_au_point_A'] if ps=='A' and 'mise_au_point_A' in D else D['mise_au_point']); co0,R=decor(sc,ombre=(ps=='B')); lumieres(sc); passes(sc); pil,P,co=mascotte(sc,subdiv=None if ps=='A' else 1); vl=sc.view_layers[0]
for m in bpy.data.materials: m.cycles.emission_sampling='NONE'
for m in bpy.data.materials:
    if m.name.startswith('d_ecran'): m.cycles.emission_sampling='FRONT_BACK'
if ps=='A':
    for o in R: o.is_holdout=True
    sc.cycles.max_bounces=4; sc.cycles.diffuse_bounces=2; sc.cycles.glossy_bounces=2
else:
    for o in co.objects: o.visible_camera=False
    sc.cycles.max_bounces=1; sc.cycles.diffuse_bounces=1; sc.cycles.glossy_bounces=1; vl.use_pass_emit=False; vl.use_pass_z=False
# ---- poses : matrices locales par image, déjà calculées
def cle(o,f,loc=None,rot=None,ech=None):
    if loc is not None: o.location=loc; o.keyframe_insert('location',frame=f)
    if rot is not None: o.rotation_mode='QUATERNION'; o.rotation_quaternion=rot; o.keyframe_insert('rotation_quaternion',frame=f)
    if ech is not None: o.scale=ech; o.keyframe_insert('scale',frame=f)
base={n:(o.location.copy(),o.rotation_euler.to_quaternion() if o.rotation_mode!='QUATERNION' else o.rotation_quaternion.copy(),o.scale.copy()) for n,o in P.items()}
for f in range(NB):
    cle(pil,f+1,Vector(D['loc'][f]*MM),Quaternion(D['rot'][f]),Vector(D['ech'][f]*MM/4.96))
    for n,o in P.items():
        if n in('bras','livre') and 'r_livre' in D:       # le bras qui tient le livre et le livre tournent ensemble autour de l'épaule
            q=Quaternion(D['r_livre'][f]); pv=base['bras'][0]; cle(o,f+1,loc=pv+q@(base[n][0]-pv),rot=q@base[n][1]); continue
        if 'r_'+n in D: cle(o,f+1,rot=Quaternion(D['r_'+n][f])@base[n][1])
        if 'e_'+n in D: cle(o,f+1,ech=Vector(np.array(base[n][2])*D['e_'+n][f]))
for o in [pil,*P.values()]:
    if o.animation_data: lineaire(o)
mg=sc['marge']; Z=json.load(open(f'{dos}/zones{ps}.json')) if os.path.exists(f'{dos}/zones{ps}.json') else {}
SP=np.array([[math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b)] for a in np.linspace(0,2*np.pi,24,endpoint=False) for b in np.linspace(-1.5,1.5,9)])
LA=json.load(open(S+'sfm/lumieres.json')); LA=[np.array(c) for c,i in zip(LA['C'],LA['I']) if i>.05]
for f in IM:
    t=time.time(); sc.frame_set(f+1); c=np.array(D['loc'][f]); h=float(np.max(D['ech'][f]))
    if ps=='A':
        q=[]; dg=bpy.context.evaluated_depsgraph_get()
        for ff in (f-1,f,f+1):       # boîte des sommets, avec le flou de mouvement
            if 0<=ff<NB:
                sc.frame_set(ff+1); dg=bpy.context.evaluated_depsgraph_get()
                X=np.concatenate([np.array([(o.evaluated_get(dg).matrix_world@Vector(v))[:] for v in o.bound_box]) for o in co.objects if o.type=='MESH'])/MM; q.append(tr.project(X,ff)[0])
        sc.frame_set(f+1); uv=np.concatenate(q); pad=14
    else:
        X=[c+SP*h*.62]
        for l in LA:                       # ombres sur le bureau et les touches (décalage limité : au-delà elles sont invisibles)
            for z in (0,40):
                u=c-l; q=(z-c[2])/u[2]
                if q>0: w=u*q; r_=np.hypot(w[0],w[1]); w[:2]*=min(1,230/max(r_,1e-6)); X.append(c+w+SP*[1,1,0]*h*.55)
        X.append(np.array([c[0],c[1],0])+SP*[1,1,0]*(190+.8*max(0,c[2]-100)))      # ombre d'ambiance, très douce, tout autour de l'aplomb
        for o_,n_ in ((geo.E1o,geo.E1n),(geo.E2o,geo.E2n)):     # reflet dans les écrans
            d_=float((c-o_)@n_)
            if 0<d_<170: X.append(c-2*d_*n_+SP*h*.62); X.append(c-d_*n_+SP*h*.55)
        uv,zc=tr.project(np.concatenate(X),f); uv=uv[zc>40]; pad=30
    a=np.maximum(np.floor(uv.min(0)-pad),-mg); b=np.minimum(np.ceil(uv.max(0)+pad),[1080+mg,1920+mg])
    if (b-a).min()<8: Z[str(f)]=None; continue
    cadre(sc,a[0],a[1],b[0],b[1]); sc.render.filepath=f'{dos}/{ps}{f:04d}.exr'; bpy.ops.render.render(write_still=True)
    r=sc.render; W,H=r.resolution_x,r.resolution_y; f32=np.float32; z=dict(x0=int(f32(r.border_min_x)*f32(W)),y0=H-int(f32(r.border_max_y)*f32(H)),k=k)      # même arrondi que Blender (troncature en simple précision)
    json.dump(z,open(f'{dos}/{ps}{f:04d}.json','w')); print('RENDU',ps,f,'%.1f s'%(time.time()-t),(b-a).astype(int),flush=True)
