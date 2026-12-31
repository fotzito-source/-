"""Reflet de la mascotte dans l'écran principal (dalle satinée). Aucun rendu Blender : lancer de rayons direct.
usage : reflet.py <poses.npz> <dossier> <début:fin:pas>   -> <dossier>/R####.npz  (al : part du miroir couverte ; L : lumière vue dans le miroir)
Réflectance et rugosité mesurées sur la vraie dalle, avec le reflet de la feuille et du classeur."""
import time; from scene import *
from mathutils.bvhtree import BVHTree
RUG=.20; F0=.038; PASP=7; NS=64
fic,dos,plage=sys.argv[1:4]; IM=[f for f in range(*[int(v) for v in plage.split(':')]) if not os.path.exists(f'{dos}/R{f:04d}.npz')]; os.makedirs(dos,exist_ok=True)
D=np.load(fic,allow_pickle=True); sc=neuf(ech=1,fils=1); pil,P,co=mascotte(sc,subdiv=1); tr=Track.load(S+'sfm/world.json') if 'Track' in globals() else None
if tr is None: from camlib import Track; tr=Track.load(S+'sfm/world.json')
LA=json.load(open(S+'sfm/lumieres.json')); LC,LI=np.array(LA['C']),np.array(LA['I']); q=LI>1e-3; LC,LI=LC[q],LI[q]; GA=.94; o_,u_,n_=geo.E1o,geo.E1u,geo.E1n
def decor_bvh():
    V,F=[],[]
    for g in geo.tout(): b=len(V); V+=[tuple(v) for v in g['V']]; F+=[tuple(int(i)+b for i in f) for f in g['F']]
    return BVHTree.FromPolygons(V,F)
DEC=decor_bvh(); base={n:(o.location.copy(),o.rotation_euler.to_quaternion() if o.rotation_mode!='QUATERNION' else o.rotation_quaternion.copy(),o.scale.copy()) for n,o in P.items()}
def pose(f):
    pil.location=Vector(D['loc'][f]*MM); pil.rotation_mode='QUATERNION'; pil.rotation_quaternion=Quaternion(D['rot'][f]); pil.scale=Vector(D['ech'][f]*MM/4.96)
    for n,o in P.items():
        if o.animation_data: o.animation_data_clear()
        if n in('bras','livre') and 'r_livre' in D: r=Quaternion(D['r_livre'][f]); pv=base['bras'][0]; o.location=pv+r@(base[n][0]-pv); o.rotation_mode='QUATERNION'; o.rotation_quaternion=r@base[n][1]; continue
        if 'r_'+n in D: o.rotation_mode='QUATERNION'; o.rotation_quaternion=Quaternion(D['r_'+n][f])@base[n][1]
        if 'e_'+n in D: o.scale=Vector(np.array(base[n][2])*D['e_'+n][f])
    bpy.context.view_layer.update()
def maillage():
    dg=bpy.context.evaluated_depsgraph_get(); V,T,C,E=[],[],[],[]; n0=0
    for o in co.objects:
        if o.type!='MESH' or o.hide_render: continue
        oe=o.evaluated_get(dg); me=oe.to_mesh(); me.calc_loop_triangles(); v=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',v); v=v.reshape(-1,3); M=np.array(oe.matrix_world); v=(v@M[:3,:3].T+M[:3,3])/MM
        t=np.empty(len(me.loop_triangles)*3,int); me.loop_triangles.foreach_get('vertices',t); mi=np.empty(len(me.loop_triangles),int); me.loop_triangles.foreach_get('material_index',mi); c,e=[],[]
        for s in o.material_slots:
            b=s.material.node_tree.nodes.get('Principled BSDF') if s.material else None
            c.append((.05,.02,.12) if (b is None or b.inputs['Base Color'].is_linked) else tuple(b.inputs['Base Color'].default_value)[:3])
            e.append((0,0,0) if (b is None or b.inputs['Emission Strength'].is_linked) else tuple(np.array(b.inputs['Emission Color'].default_value)[:3]*b.inputs['Emission Strength'].default_value))
        if not c: c,e=[(.5,.5,.5)],[(0,0,0)]
        mi=np.clip(mi,0,len(c)-1); V.append(v); T.append(t.reshape(-1,3)+n0); C.append(np.array(c)[mi]); E.append(np.array(e)[mi]); n0+=len(v); oe.to_mesh_clear()
    return [np.concatenate(x) for x in (V,T,C,E)]
def eclaire(c,n,bv):
    E=0.0
    for p,i in zip(LC,LI):
        d=p-c; r=np.linalg.norm(d); d=d/r; k=float(n@d)
        if k>0 and bv.ray_cast(tuple(c+n*.6),tuple(d),r)[0] is None and DEC.ray_cast(tuple(c+n*.6),tuple(d),r)[0] is None: E+=i*k/(r/1000)**2
    return E*GA/RHO*COULS+LA['amb']*np.pi/RHO*GA*np.array([1.08,1.0,.88])*(1+n[2])/2*.9+.45*np.array([1.1,1.0,.82])*(1-n[2])/2*.55      # spots + pièce + rebond du bureau
# normales de micro-facettes GGX, suite régulière : même motif partout, tourné d'un pixel à l'autre
i=np.arange(NS); u1=(i+.5)/NS; tm=np.arctan(RUG**2*np.sqrt(u1/(1-u1))); ph=i*2.399963; wv=np.array([0,0,1.])
def reflet(f):
    pose(f); V,T,C,E=maillage(); A,B,K=V[T[:,0]],V[T[:,1]],V[T[:,2]]; n=np.cross(B-A,K-A); n/=np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None]; bv=BVHTree.FromPolygons(V.tolist(),T.tolist())
    ce=(A+B+K)/3; _,am=np.unique(np.c_[np.round(ce/4),np.round(n*2.5)].astype(int),axis=0,return_inverse=True); am=am.ravel()      # petits paquets de facettes : même éclairage
    VM=V-2*((V-o_)@n_)[:,None]*n_; uv,z=tr.project(VM[::5],f)
    if z.min()<60: return None
    x0,y0=np.maximum(uv.min(0)-60,0); x1,y1=np.minimum(uv.max(0)+60,[1079,1919])
    if x1-x0<3*PASP or y1-y0<3*PASP: return None
    xs=np.arange(np.floor(x0),x1,PASP); ys=np.arange(np.floor(y0),y1,PASP); X,Y=np.meshgrid(xs,ys); oo,d=tr.ray(np.c_[X.ravel(),Y.ravel()],f); t=((o_-oo)@n_)/(d@n_); Q=oo+d*t[:,None]; s=(Q-o_)@u_; ok=(t>0)&(s>-4)&(s<geo.E1L+4)&(Q[:,2]>geo.E1b-4)&(Q[:,2]<geo.E1h+4)
    if ok.sum()<20: return None
    d=d/np.linalg.norm(d,axis=1)[:,None]; al=np.zeros(len(Q)); L=np.zeros((len(Q),3)); memo={}; am_=am.tolist()
    for j in np.where(ok)[0]:
        p=ph+(j*7919%997)/997*2*np.pi; m=np.cos(tm)[:,None]*n_+np.sin(tm)[:,None]*(np.cos(p)[:,None]*u_+np.sin(p)[:,None]*wv); R=d[j]-2*(m@d[j])[:,None]*m; k=.0; fr=F0+(1-F0)*(1-abs(float(d[j]@n_)))**5; q0=tuple(Q[j]+n_*.5)
        for r in R.tolist():
            rv=Vector(r); h=bv.ray_cast(q0,rv,700)
            if h[0] is None: continue
            a=h[2]; dv=h[1].dot(rv)<0; c=(am_[a],dv); e=memo.get(c)
            if e is None: e=memo[c]=eclaire(np.array(h[0]),n[a] if dv else -n[a],bv)
            k+=1; L[j]+=fr*(C[a]*e+E[a])
        al[j]=k
    return dict(X=xs,Y=ys,al=(al/NS).reshape(X.shape).astype(np.float32),L=(L/NS).reshape(*X.shape,3).astype(np.float32))
for f in IM:
    t=time.time(); R=reflet(f); np.savez_compressed(f'{dos}/R{f:04d}.npz',**(R or {})); print('REFLET',f,'couverture max %.2f'%R['al'].max() if R else 'aucun','%.1f s'%(time.time()-t),flush=True)
