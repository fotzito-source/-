"""Test de lumière : une boule grise et une boule miroir posées sur les vrais objets. usage : billes.py <A|B> image"""
import os
import time; from scene import *
ps,f=sys.argv[1],int(sys.argv[2]); os.makedirs('bl',exist_ok=True); K=float(os.environ.get('K',1 if ps=='A' else .5)); foc=np.load('sfm/focus.npz')['D']
sc=neuf(ech=int(os.environ.get('ECH',48)),seuil=.01,fils=int(os.environ.get('FILS',2))); sc.render.resolution_percentage=int(100*K); cam,tr=camera(sc,foc); co,R=decor(sc,ombre=(ps=='B')); lumieres(sc); passes(sc)
for m in bpy.data.materials: m.cycles.emission_sampling='FRONT_BACK' if m.name.startswith('d_ecran') else 'NONE'
POS={30:[(-60,-255,'classeur'),(-20,-225,'classeur')],75:[(105,-130,0),(150,-135,0)],150:[(40,-140,0),(85,-145,0)],270:[(60,-150,0),(105,-155,0)]}[f]; RA=16; X=[]
gr=matiere('b_gris',(.36,.36,.36),.75,.2); mi=matiere('b_miroir',(.95,.95,.95),.03,.5,metal=1); L=[]
for (x,y,z),m in zip(POS,(gr,mi)):
    z=geo.zclasseur(x,y) if z=='classeur' else z; bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=RA*MM,location=(x*MM,y*MM,(z+RA)*MM)); o=bpy.context.object; bpy.ops.object.shade_smooth(); o.data.materials.append(m); L.append(o); X+=[(x+a*RA*1.1,y+b*RA*1.1,z+c*RA*2.1) for a in(-1,1) for b in(-1,1) for c in(0,1)]; X+=[] if ps=='A' else [(x+a,y+b,z) for a in(-120,120) for b in(-110,90)]
if ps=='A':
    for o in R: o.is_holdout=True
    sc.cycles.max_bounces=4
else:
    for o in L: o.visible_camera=False
    sc.cycles.max_bounces=1; sc.cycles.diffuse_bounces=1; sc.cycles.glossy_bounces=1
uv,_=tr.project(X,f); a,b=np.maximum(uv.min(0)-14,-24),np.minimum(uv.max(0)+14,[1104,1944]); cadre(sc,a[0],a[1],b[0],b[1]); sc.frame_set(f+1); sc.render.filepath=f'bl/{ps}{f:04d}.exr'; t=time.time(); bpy.ops.render.render(write_still=True)
r=sc.render; W,H=int(r.resolution_x*K),int(r.resolution_y*K); json.dump(dict(x0=int(round(r.border_min_x*W)),y0=int(round((1-r.border_max_y)*H)),k=K),open(f'bl/{ps}{f:04d}.json','w')); print('OK',f,ps,round(time.time()-t,1),flush=True)
