import bpy,sys,os,math,collections,json
from pathlib import Path
from mathutils import Vector,Matrix,Quaternion
import numpy as np
R=Path(__file__).resolve().parent
O=R.parents[1]/'local'
A=O/'rig';FR=O/'cache'
for path in [A,FR]:path.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(O/'source.blend'))
bpy.context.preferences.filepaths.save_version=0
S=bpy.context.scene
ob=next(o for o in S.objects if o.type=='MESH')
rig=ob.find_armature(); rig.hide_set(False);me=ob.data
verts=np.array([v.co[:] for v in me.vertices])
va=np.zeros(len(verts),int); uv=np.zeros((len(verts),2))
for p in me.polygons:
 for loop in p.loop_indices:
  vi=me.loops[loop].vertex_index
  va[vi]=p.material_index
  u,v=me.uv_layers.active.data[loop].uv;uv[vi]=(u*2048,(1-v)*2048)
def parts():
 index=list(range(len(verts)))
 def root(i):
  while i!=index[i]:
   index[i]=index[index[i]];i=index[i]
  return i
 def combine(i,j):
  a,b=root(i),root(j);index[max(a,b)]=min(a,b)
 lut={}
 for i,co in enumerate(np.round(verts,5)):
  key=tuple(co)+(va[i],)
  if key in lut:combine(lut[key],i)
  lut[key]=i
 for edge in me.edges:combine(*edge.vertices)
 by=collections.defaultdict(list)
 for i in range(len(verts)):by[root(i)].append(i)
 return sorted(by.values(),key=lambda ids:(va[ids[0]],-len(ids),ids[0]))
islands=parts()
def say(*args):print(*args,flush=True)
if __name__=='__main__':
 say('matrix',ob.matrix_world,rig.matrix_world)
 say('arm',[(mod.name,mod.type)for mod in ob.modifiers])
 with open(R/'parts.txt','w')as f:
  for j,ids in enumerate(islands):
   co=verts[ids]; tex=uv[ids];names=collections.Counter(ob.vertex_groups[max(me.vertices[i].groups,key=lambda g:g.weight).group].name if len(me.vertices[i].groups)else 'none'for i in ids)
   print('%03d'%j,va[ids[0]],len(ids),' '.join('%.3f..%.3f'%(a,b)for a,b in zip(co.min(0),co.max(0))),names.most_common(2),np.round(tex.min(0)).astype(int),np.round(tex.max(0)).astype(int),file=f)
 with open(R/'bones.txt','w')as f:
  for b in rig.pose.bones:
   if not b.name.startswith(('$cloth','cloth')):
    print(b.name,b.parent.name if b.parent else '-',*['%.3f'%c for c in b.head],file=f)
 fidx=np.array([p.vertices[:]for p in me.polygons if p.material_index==3])
 np.savez(R/'dat.npz',verts=verts,va=va,uv=uv,face=fidx)
 say('face',fidx.shape)
 for m in ob.data.materials:
  say(m.name,[(nd.name,nd.type)for nd in m.node_tree.nodes if nd.type in ['TEX_IMAGE','MIX_SHADER']])

