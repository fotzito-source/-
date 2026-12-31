"""Écrit le fichier Blender complet du plan : caméra de l'iPhone retrouvée, volumes du bureau, lumières, mascotte animée, vidéo en fond de caméra."""
from scene import *
out=sys.argv[1]; D=np.load(sys.argv[2] if len(sys.argv)>2 else 'poses.npz'); sc=neuf(ech=64,seuil=.01,fils=0 or 4); sc.render.threads_mode='AUTO'; sc.render.use_persistent_data=True
cam,tr=camera(sc,D['mise_au_point_A']); co0,R=decor(sc,ombre=True); lumieres(sc); pil,P,co=mascotte(sc); sc.view_layers[0].cycles.use_pass_shadow_catcher=True; sc.view_layers[0].use_pass_emit=True
for m in bpy.data.materials: m.cycles.emission_sampling='FRONT_BACK' if m.name.startswith('d_ecran') else 'NONE'
def cle(o,f,loc=None,rot=None,ech=None):
    if loc is not None: o.location=loc; o.keyframe_insert('location',frame=f)
    if rot is not None: o.rotation_mode='QUATERNION'; o.rotation_quaternion=rot; o.keyframe_insert('rotation_quaternion',frame=f)
    if ech is not None: o.scale=ech; o.keyframe_insert('scale',frame=f)
base={n:(o.location.copy(),o.rotation_euler.to_quaternion() if o.rotation_mode!='QUATERNION' else o.rotation_quaternion.copy(),o.scale.copy()) for n,o in P.items()}
for f in range(NB):
    cle(pil,f+1,Vector(D['loc'][f]*MM),Quaternion(D['rot'][f]),Vector(D['ech'][f]*MM/4.96))
    for n,o in P.items():
        if n in('bras','livre'): q=Quaternion(D['r_livre'][f]); pv=base['bras'][0]; cle(o,f+1,loc=pv+q@(base[n][0]-pv),rot=q@base[n][1]); continue
        if 'r_'+n in D: cle(o,f+1,rot=Quaternion(D['r_'+n][f])@base[n][1])
        if 'e_'+n in D: cle(o,f+1,ech=Vector(np.array(base[n][2])*D['e_'+n][f]))
for o in [pil,*P.values()]:
    if o.animation_data: lineaire(o)
# la vidéo de l'iPhone en fond de caméra : à poser dans le même dossier que ce fichier
cl=bpy.data.movieclips.load(S+'video.mov'); cl.name='Vidéo iPhone'; cd=cam.data; cd.show_background_images=True; b=cd.background_images.new(); b.source='MOVIE_CLIP'; b.clip=cl; b.alpha=1.0; b.display_depth='BACK'; b.frame_method='CROP'
cl.filepath='//video.mov'
for o in R: o.display_type='WIRE'
sc.name='Mascotte dans la chambre'; sc.frame_set(1); t=bpy.data.texts.new('LISEZ-MOI'); t.write("""Plan « Mascotte dans la chambre »
1. Place ta vidéo video.mov dans le même dossier que ce fichier : elle s'affiche derrière la mascotte dans la vue caméra (touche 0 du pavé numérique).
2. Le déplacement de la mascotte est sur l'objet « Pilote mascotte » (une clé par image).
3. Les volumes « Vrai bureau (invisible) » reçoivent les ombres et cachent la mascotte. Ils ne se voient pas au rendu.
4. La caméra « iPhone » suit le vrai mouvement du téléphone : ne pas la modifier.
5. Le rendu a 24 pixels de marge de chaque côté : la version finale corrige ensuite la légère déformation de l'objectif, ce que Blender ne fait pas ici.
""")
bpy.ops.file.pack_all() if False else None
bpy.ops.wm.save_as_mainfile(filepath=out,compress=True); print('écrit',out,os.path.getsize(out)//1024,'Ko')
