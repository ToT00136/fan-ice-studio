from init import *
from collections import defaultdict
# Preserve the source rig. Draw the backs of an expanded shell, with different nib width on each feature.
def col(h):
 h=h.strip('#');c=np.array([int(h[i:i+2],16)/255 for i in [0,2,4]])
 return tuple(np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4))+(1.,)
def dye(name,tone):
 m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;nt.nodes.clear()
 m.diffuse_color=col(tone);m.use_backface_culling=False
 def node(k,x,y):
  n=nt.nodes.new('ShaderNode'+k);n.location=(x,y);return n
 back=node('NewGeometry',-450,230)
 tr=node('BsdfTransparent',-222,-221)
 em=node('Emission',-225,2);em.inputs[0].default_value=col(tone)
 mix=node('MixShader',10,45)
 nt.links.new(back.outputs['Backfacing'],mix.inputs[0]);nt.links.new(tr.outputs[0],mix.inputs[1]);nt.links.new(em.outputs[0],mix.inputs[2])
 nt.links.new(mix.outputs[0],node('OutputMaterial',226,45).inputs['Surface'])
 return m
def contour():
 coords=np.array([v.co[:] for v in main.vertices])
 layer=defaultdict(list)
 for p in main.polygons:
  if p.material_index==2 or p.material_index>7:continue
  layer[p.material_index].append(p.vertices[:])
 ps=[];faces=[];keys=[];materials=[]
 for mi,tris in layer.items():
  v,indices=np.unique(np.asarray(tris,dtype=int),return_inverse=True)
  co=coords[v];_,first,remap=np.unique(co.round(5),return_index=True,return_inverse=True,axis=0); remap=remap.flatten()
  tri=remap[indices].reshape(-1,3)
  vv=co[first]
  a,b,c=vv[tri].transpose(1,0,2);nr=np.cross(b-a,c-a)
  nr/=np.maximum(1e-12,np.linalg.norm(nr,axis=1,keepdims=True))
  norms=np.zeros_like(vv)
  for j in range(3):np.add.at(norms,tri[:,j],nr)
  norms/=np.maximum(1.e-10,np.linalg.norm(norms,axis=1,keepdims=True))
  x,y,z=vv.T
  # Taper around fringe ends, knuckles, chest details and hands.
  if mi in (4,5):
   weight=(.00223+.00074*np.clip((y+.17)/.27,0,1))*(.83+.22*np.clip((2.385-z)*6,-1,1))
   weight*=np.where((abs(x)<.10)&(z>2.497),.72,1.)
   if mi==5:weight*=.78
   weight*=1+.18*np.sin(31*x+16*z)
   ink=0
  elif mi==3:weight=.00136+.00013*np.cos(60*x+29*z);ink=1
  elif mi==6:weight=.00122+.00028*np.cos(40*x+39*y);ink=1
  elif mi==7:weight=np.full(len(vv),.00099);ink=1
  elif mi==0:
   weight=np.where(z>2.36,.00187,.00255)*np.where((abs(x)<.144)&(z>2.097),.59,1.)
   ink=1
  else:weight=np.full(len(vv),.00114);ink=1
  count=len(ps);ps.extend((vv+norms*weight[:,None]).tolist());faces.extend((tri+count).tolist())
  keys.extend(v[first].tolist());materials.extend([ink]*len(tri))
 mesh=bpy.data.meshes.new('压感轮廓 · 与原动作为同一蒙皮');mesh.from_pydata(ps,[],faces);mesh.update()
 obj=bpy.data.objects.new('墨线层  /  外轮廓与发丝',mesh)
 actor.users_collection[0].objects.link(obj)
 obj.parent=actor.parent;obj.matrix_parent_inverse=actor.matrix_parent_inverse;obj.matrix_basis=actor.matrix_basis.copy()
 mesh.materials.append(dye('线 · 玫瑰墨','330d25'));mesh.materials.append(dye('线 · 乌梅墨','160d20'))
 mesh.polygons.foreach_set('material_index',np.array(materials,dtype=np.int32))
 groups=defaultdict(list)
 for i,k in enumerate(keys):
  for g in main.vertices[k].groups:
   if g.weight>.00001:groups[g.group,round(g.weight,6)].append(i)
 lut={}
 for (g,w),ii in groups.items():
  if g not in lut:lut[g]=obj.vertex_groups.new(name=actor.vertex_groups[g].name)
  lut[g].add(ii,w,'REPLACE')
 # Track the original jaw and cheek deformation, so the new outline stays registered.
 obj.shape_key_add(name='Basis',from_mix=False)
 for shape in main.shape_keys.key_blocks[1:]:
  a=np.zeros((len(coords),3),dtype=np.float32);shape.data.foreach_get('co',a.ravel())
  k=obj.shape_key_add(name=shape.name,from_mix=False)
  k.data.foreach_set('co',(np.asarray(ps)+a[keys]-coords[keys]).astype('f').ravel())
  d=k.driver_add('value').driver;d.type='SCRIPTED'
  v=d.variables.new();v.name='valueA';v.type='SINGLE_PROP';v.targets[0].id_type='KEY';v.targets[0].id=main.shape_keys;v.targets[0].data_path=shape.path_from_id('value');d.expression='valueA'
 mod=obj.modifiers.new('保留原表演','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=True
 obj.visible_shadow=False;obj.visible_diffuse=False;obj.visible_glossy=False
 obj.visible_transmission=False;obj.visible_volume_scatter=False
 say('Ink',len(ps),len(faces))
 return obj
# Stable rest coordinates for the hand-designed highlight shapes. Never projected from the camera.
def atlas():
 v=np.array([p.co[:]for p in main.vertices],dtype=np.float32)
 attr=main.attributes.new(name='RestPaint',type='FLOAT_VECTOR',domain='POINT')
 attr.data.foreach_set('vector',v.ravel())
 main.update()


def skip_loose_marks():
 # The source model has two painted glints on floating triangles outside the main hair silhouette.
 # Make just those decals invisible in this ink pass. No vertices, weights or actions are altered.
 from collections import defaultdict
 g=defaultdict(set)
 for a,b in [e.vertices[:] for e in main.edges]:
  g[a].add(b);g[b].add(a)
 pts=np.array([v.co[:] for v in main.vertices])
 vd=set()
 for p in main.polygons:
  if p.material_index==5:vd.update(p.vertices[:])
 # merge split UV edges only for identifying the two small strokes
 lut={}
 for i in sorted(vd):
  k=tuple(pts[i].round(5))
  if k in lut:g[i].add(lut[k]);g[lut[k]].add(i)
  lut[k]=i
 bad=set()
 while vd:
  root=vd.pop();q=[root];seen={root}
  while q:
   here=q.pop()
   for b in g[here]:
    if b in vd:vd.remove(b);q.append(b);seen.add(b)
  sub=pts[list(seen)]
  if len(seen)<27 and abs(sub[:,0].mean())>.320 and sub[:,1].mean()<.1 and 2.0<sub[:,2].mean()<2.1:bad.update(seen)
 tm=bpy.data.materials.new('空白  /  悬空白笔触');tm.use_nodes=True
 tm.node_tree.links.new(tm.node_tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0],read(tm,'OUTPUT_MATERIAL').inputs[0])
 main.materials.append(tm)
 for p in main.polygons:
  if p.vertices[0]in bad:p.material_index=8
 say('Suppressed glint decal vertices',len(bad))
