"""Construit la scène Blender : caméra suivie, volumes invisibles du vrai bureau, lumières mesurées, mascotte.
Unités Blender : mètres (1 mm du suivi = 0,001). Image Blender n = image vidéo n (1..286)."""
import json, math, os, sys
import numpy as np, bpy, addon_utils
from mathutils import Matrix, Vector, Quaternion
S=os.path.join(os.environ.get('PROJET','.'),''); sys.path.insert(0,S)
import geo
from camlib import Track
MM=0.001; F0=1725.0; FOC=5.96; NB=286
RHO=0.70                       # part de lumière renvoyée par le sous-main clair
COULS=np.array([1.11,1.0,0.86])  # teinte des spots, lue sur la feuille et les touches blanches

def neuf(res=(1080,1920),marge=24,ech=64,seuil=.02,fils=4):
    bpy.ops.wm.read_factory_settings(use_empty=True); addon_utils.enable('cycles',default_set=True)
    sc=bpy.context.scene; r=sc.render; r.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.samples=ech; c.use_adaptive_sampling=True; c.adaptive_threshold=seuil
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='FAST'
    c.max_bounces=5; c.diffuse_bounces=3; c.glossy_bounces=3; c.transmission_bounces=2; c.caustics_reflective=False; c.caustics_refractive=False; c.sample_clamp_indirect=4.0
    r.threads_mode='FIXED'; r.threads=fils
    k=res[0]/1080; r.resolution_x=int(res[0]+2*marge*k); r.resolution_y=int(res[1]+2*marge*k); r.resolution_percentage=100; r.fps=30
    r.film_transparent=True; sc.view_settings.view_transform='Standard'; sc.view_settings.look='None'; sc.frame_start=1; sc.frame_end=NB
    sc.unit_settings.system='METRIC'; sc.unit_settings.length_unit='MILLIMETERS'
    sc['k']=k; sc['marge']=marge
    return sc

def camera(sc,mise_au_point=None,pose=0.37,fstop=1.6):
    tr=Track.load(S+'sfm/world.json'); cd=bpy.data.cameras.new('iPhone'); cam=bpy.data.objects.new('iPhone',cd); sc.collection.objects.link(cam); sc.camera=cam
    marge=sc['marge']; larg=1080+2*marge; haut=1920+2*marge
    cd.sensor_fit='VERTICAL'; cd.lens=FOC; cd.sensor_height=haut/F0*FOC; cd.sensor_width=larg/F0*FOC; cd.clip_start=.01; cd.clip_end=50
    cam.rotation_mode='QUATERNION'; q0=None
    for f in range(NB):
        R=tr.R[f].T@np.diag([1,-1,-1]); q=Matrix(R.tolist()).to_quaternion()
        if q0 is not None and q0.dot(q)<0: q.negate()
        q0=q; cam.location=Vector(tr.center(f)*MM); cam.rotation_quaternion=q
        cam.keyframe_insert('location',frame=f+1); cam.keyframe_insert('rotation_quaternion',frame=f+1)
    lineaire(cam)
    if pose: sc.render.use_motion_blur=True; sc.render.motion_blur_shutter=pose; sc.render.motion_blur_position='CENTER'; sc.cycles.rolling_shutter_type='NONE'
    if mise_au_point is not None:
        cd.dof.use_dof=True; cd.dof.aperture_fstop=fstop
        for f in range(NB): cd.dof.focus_distance=float(mise_au_point[f])*MM; cd.dof.keyframe_insert('focus_distance',frame=f+1)
        lineaire(cd)
    return cam,tr

def courbes(idb):
    a=idb.animation_data.action if idb.animation_data else None
    if a is None: return []
    if hasattr(a,'fcurves') and len(getattr(a,'fcurves',[])): return list(a.fcurves)
    R=[]
    for l in a.layers:
        for s in l.strips:
            for b in s.channelbags: R+=list(b.fcurves)
    return R
def lineaire(idb):
    for c in courbes(idb):
        for k in c.keyframe_points: k.interpolation='LINEAR'

def matiere(nom,coul,rug=.6,spec=.3,emi=None,metal=0):
    m=bpy.data.materials.new(nom); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*coul,1); b.inputs['Roughness'].default_value=rug; b.inputs['Specular IOR Level'].default_value=spec; b.inputs['Metallic'].default_value=metal
    return m
def image_np(nom,a):
    a=np.asarray(a,np.float32); h,w=a.shape[:2]; im=bpy.data.images.new(nom,w,h,float_buffer=True,is_data=False); im.colorspace_settings.name='Linear Rec.709' if 'Linear Rec.709' in [i.name for i in im.colorspace_settings.bl_rna.properties['name'].enum_items] else im.colorspace_settings.name
    b=np.ones((h,w,4),np.float32); b[...,:3]=a[::-1]; im.pixels.foreach_set(b.ravel()); im.update(); im.pack(); return im

MATS=dict(noir=((.018,.018,.022),.45),creme=((.72,.71,.60),.5),touche=((.78,.78,.67),.55),touche_noire=((.022,.022,.028),.5),rouge=((.62,.012,.03),.38),manga=((.42,.42,.40),.35),papier=((.80,.80,.80),.8),bleu=((.035,.045,.075),.85))
def maille(nom,V,F,mat,coll):
    me=bpy.data.meshes.new(nom); me.from_pydata([tuple(v*MM) for v in np.asarray(V,float)],[],F); me.materials.append(mat); me.update(); o=bpy.data.objects.new(nom,me); coll.objects.link(o); return o

def decor(sc,ombre=True):
    """volumes invisibles : ils reçoivent les ombres, cachent la mascotte et lui renvoient leur couleur"""
    co=bpy.data.collections.new('Vrai bureau (invisible)'); sc.collection.children.link(co); M={k:matiere('d_'+k,c,r) for k,(c,r) in MATS.items()}; R=[]
    for g in geo.tout(): R.append(maille(g['nom'],g['V'],[tuple(f) for f in g['F']],M[g['mat']],co))
    # sous-main clair (bord arrière vers y=4) puis plateau plus gris ; bord avant du bureau vers y=-425
    sm=matiere('d_sousmain',(.70,.70,.62),.55,.3); pl=matiere('d_plateau',(.54,.54,.48),.5,.3)
    R.append(maille('sousmain',[(-700,-425,0),(900,-425,0),(900,4,0),(-700,4,0)],[(0,1,2,3)],sm,co))
    R.append(maille('plateau',[(-1100,4,-1.0),(1200,4,-1.0),(1200,330,-1.0),(-1100,330,-1.0)],[(0,1,2,3)],pl,co))
    R.append(maille('chant',[(-700,-425,-40),(900,-425,-40),(900,-425,0),(-700,-425,0)],[(0,1,2,3)],sm,co))
    R.append(maille('sol',[(-2500,-3500,-740),(2500,-3500,-740),(2500,300,-740),(-2500,300,-740)],[(0,1,2,3)],matiere('d_sol',(.30,.24,.18),.6),co))
    R.append(maille('mur',[(-2500,340,-740),(2500,340,-740),(2500,340,1700),(-2500,340,1700)],[(0,1,2,3)],matiere('d_mur',(.62,.60,.54),.8),co))
    # écrans allumés
    for nom,o,u,n,L,b,h in (('ecran1',geo.E1o,geo.E1u,geo.E1n,geo.E1L,geo.E1b,geo.E1h),('ecran2',geo.E2o,geo.E2u,geo.E2n,geo.E2L,geo.E2b,geo.E2h)):
        t=np.load(S+f'tex/{nom}.npy'); m=matiere('d_'+nom,(.004,.004,.005),.36,.5); nt=m.node_tree; im=nt.nodes.new('ShaderNodeTexImage'); im.image=image_np('tex_'+nom,t); im.extension='EXTEND'
        nt.links.new(im.outputs['Color'],nt.nodes['Principled BSDF'].inputs['Emission Color']); nt.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=1.0
        p=[o+n*.6+[0,0,b],o+u*L+n*.6+[0,0,b],o+u*L+n*.6+[0,0,h],o+n*.6+[0,0,h]]; q=maille(nom+'_image',p,[(0,1,2,3)] if nom=='ecran1' else [(3,2,1,0)],m,co)
        uvl=q.data.uv_layers.new(name='uv'); uv=[(0,0),(1,0),(1,1),(0,1)] if nom=='ecran1' else [(0,1),(1,1),(1,0),(0,0)]
        for i,c in enumerate(uv): uvl.data[i].uv=c
        R.append(q)
    for o in R: o.is_shadow_catcher=ombre
    return co,R

def lumieres(sc,gain=.94,amb=1.0):
    d=json.load(open(S+'sfm/lumieres.json')); co=bpy.data.collections.new('Lumières de la chambre'); sc.collection.children.link(co); n=0
    for c,i in zip(d['C'],d['I']):
        if i<1e-4: continue
        l=bpy.data.lights.new(f'Spot {n+1}','POINT'); l.energy=4*math.pi**2/RHO*i*gain; l.color=tuple(COULS/COULS.max()*1.0); l.energy*=COULS.max(); l.shadow_soft_size=.045; o=bpy.data.objects.new(l.name,l); o.location=Vector(np.array(c)*MM); co.objects.link(o); n+=1
    # ambiance : pièce claire, silhouette sombre côté téléphone
    H,W=128,256; v=(np.arange(H)+.5)/H; el=(0.5-v)*np.pi; az=(0.5-(np.arange(W)+.5)/W)*2*np.pi; EL,AZ=np.meshgrid(el,az,indexing='ij')
    Lw=d['amb']*np.pi/RHO*gain*amb; g=np.ones((H,W)); g*=np.where(EL>.9,1.25,1.0)*np.where(EL<0,.55,1.0)
    da=np.angle(np.exp(1j*(AZ-np.radians(-65)))); g*=1-.8*np.exp(-((da/.42)**4))*(1/(1+np.exp((EL-.42)/.05)))     # la personne qui filme
    dy=np.angle(np.exp(1j*(AZ-np.pi/2))); g*=1+.35*np.exp(-(dy/.9)**2)*(EL>0)
    E=g[...,None]*Lw*np.array([1.08,1.0,.88]); w=bpy.data.worlds.new('Chambre'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground'); t=nt.nodes.new('ShaderNodeTexEnvironment'); t.image=image_np('ambiance',E); nt.links.new(t.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=1.0
    return co

ROOT=os.environ.get('MASCOTTE_RACINE','MASCOTTE')      # nom de l'objet vide qui porte tout le personnage
PART=dict(tete='Tête   |   Inclinaison',buste='Buste   |   Flottaison',salut='Bras droit   |   Salut',bras='Bras gauche   |   Lecture',livre='Livre   |   Nuraq',oeilD='Œil   |   sourire D',oeilG='Œil   |   sourire G',orD='Oreillette D',orG='Oreillette G')
def mascotte(sc,ech=.02,subdiv=None):
    with bpy.data.libraries.load(S+'mascotte/mascotte.blend',link=False) as (a,b): b.objects=list(a.objects)
    co=bpy.data.collections.new('Mascotte'); sc.collection.children.link(co)
    for o in list(b.objects):
        if o is None: continue
        if o.type in('CAMERA','LIGHT'): bpy.data.objects.remove(o,do_unlink=True)
        else: co.objects.link(o)
    pil=bpy.data.objects.new('Pilote mascotte',None); pil.empty_display_size=.03; co.objects.link(pil); r=bpy.data.objects[ROOT]; r.parent=pil; pil.scale=(ech,)*3; pil.rotation_mode='QUATERNION'
    P={k:bpy.data.objects[n] for k,n in PART.items()}
    for o in co.objects:
        for m in o.modifiers:
            if m.type=='SUBSURF' and subdiv is not None: m.levels=m.render_levels=subdiv
    # visière : le reflet de studio dessiné est réduit, les vrais reflets de la chambre le remplacent
    m=bpy.data.materials.get('11   /   Écran fumé'); b=m.node_tree.nodes['Principled BSDF']; mu=m.node_tree.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=.10; src=b.inputs['Emission Strength'].links[0].from_socket
    m.node_tree.links.new(src,mu.inputs[0]); m.node_tree.links.new(mu.outputs[0],b.inputs['Emission Strength']); b.inputs['Specular IOR Level'].default_value=.5; b.inputs['Roughness'].default_value=.09; b.inputs['Coat Weight'].default_value=.0
    # coque : blanc un peu plus neutre, sinon la lumière chaude de la chambre la fait virer au rose (les vraies touches blanches servent de repère)
    m=bpy.data.materials.get('01   /   Porcelaine nacrée'); b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(.91,.842,.918,1); b.inputs['Metallic'].default_value=0.0; b.inputs['Coat Weight'].default_value=.15      # sans métal : plus de grande tache blanche brûlée sous les spots
    return pil,P,co

def passes(sc):
    vl=sc.view_layers[0]; vl.cycles.use_pass_shadow_catcher=True; vl.use_pass_emit=True; vl.use_pass_z=True
    r=sc.render; r.image_settings.media_type='MULTI_LAYER_IMAGE' if hasattr(r.image_settings,'media_type') else None
    r.image_settings.file_format='OPEN_EXR_MULTILAYER'; r.image_settings.color_depth='16'; r.image_settings.exr_codec='ZIP'
def cadre(sc,x0,y0,x1,y1):
    """zone utile en pixels de l'image finale 1080x1920 (origine en haut à gauche)"""
    m=sc['marge']; W,H=1080+2*m,1920+2*m; r=sc.render; r.use_border=True; r.use_crop_to_border=True
    r.border_min_x=max(0,(x0+m)/W); r.border_max_x=min(1,(x1+m)/W); r.border_min_y=max(0,1-(y1+m)/H); r.border_max_y=min(1,1-(y0+m)/H)
