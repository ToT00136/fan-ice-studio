from base import islands,ob
import numpy as np
regions={'i'+str(k):np.array(z,dtype=np.int32) for k,z in enumerate(islands)}
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0.,1.);return t*t*(3.-2*t)
def meshco(obj):
 co=np.empty(len(obj.data.vertices)*3,np.float32);obj.data.vertices.foreach_get('co',co);return co.reshape(-1,3)
def fix(obj,outline=False):
 data=obj.data;co=meshco(obj)
 x=np.abs(co[:,0]);y=co[:,1];z=co[:,2];s=np.sign(co[:,0])
 m=np.zeros(len(co));ch=np.zeros(len(co))
 # keep the original painted details and inverted outline registered with the sleeve.
 for v in data.vertices:
  i=v.index
  if not 1.875<z[i]<2.17 or x[i]<.071 or x[i]>.373:continue
  for g in v.groups:
   tag=obj.vertex_groups[g.group].name
   if tag.startswith(('arm_upper_','clavicle_','scapula')):m[i]+=g.weight
   elif tag.startswith(('spine_3','spine_2')):ch[i]+=g.weight
 ids=(m>.035)&(y>-.142)
 if not outline:
  for k in [3,4,459,460]:
   ii=regions['i'+str(k)];ids[ii]=(z[ii]>1.87)&(x[ii]<.373)
 torso=(ch>.47)&~ids&(x>.083)&(x<.18)&(y>-.14)
 # The socket is a tapered extension of the native garment. It sits inside the torso root.
 core=smooth(.263,.185,x)*smooth(1.946,2.034,z)*ids
 shoulder=smooth(.216,.125,x)*smooth(1.909,2.027,z)*ids
 shoulder=np.maximum(shoulder,core)
 delta=np.zeros_like(co);delta[:,0]-=s*(.060*core+.008*shoulder)
 delta[:,1]-=.034*core+.005*shoulder
 delta[:,2]+=.023*core
 puff=smooth(.092,.152,x)*smooth(1.955,2.042,z)*smooth(2.165,2.11,z)*smooth(-.14,-.082,y)*torso
 delta[:,0]+=s*.010*puff;delta[:,1]+=.015*puff
 delta[:,2]+=.001*puff
 new=co+delta
 # Blend to the same clavicle and spine along the seam, leaving the elbow and hand entirely intact.
 for i in np.where((shoulder>.0001)|(puff>.0001))[0]:
  v=data.vertices[int(i)]
  weights={obj.vertex_groups[g.group].name:g.weight for g in v.groups}
  side='L' if s[i]>0 else 'R'
  factor=float(smooth(.08,.94,shoulder[i])*.995 if ids[i]else puff[i]*.84)
  if factor<.0001:continue
  shared={'clavicle_'+side:.55,'spine_3':.39,'spine_2':.06}
  for n in set(weights)|set(shared):
   a=weights.get(n,0.)*(1.-factor)+factor*shared.get(n,0.)
   vg=obj.vertex_groups.get(n)
   if not vg:vg=obj.vertex_groups.new(name=n)
   vg.add([int(i)],float(a),'REPLACE')
 data.vertices.foreach_set('co',new.ravel())
 if data.shape_keys:
  for kb in data.shape_keys.key_blocks:
   a=np.empty(co.size,dtype='f');kb.data.foreach_get('co',a);kb.data.foreach_set('co',a+delta.ravel())
 data.update()
 print(obj.name,'sleeve/coattop',int((shoulder>0).sum()),int((puff>0).sum()),flush=True)
fix(ob)
