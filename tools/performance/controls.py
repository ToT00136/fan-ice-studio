from face import *
from mathutils import Euler
V=Vector
def first(n):return rig.data.bones[n].head_local.copy()
def newBone(n,a,b,up=None,par=None,connected=False):
 bone=rig.data.edit_bones.new(n);bone.use_deform=False
 bone.head=a;bone.tail=b
 if up is not None:bone.align_roll(up)
 if par:bone.parent=rig.data.edit_bones[par];bone.use_connect=connected
 (controlgroup if n.startswith('CTRL')else mathgroup).assign(bone)
 return bone
controlgroup=rig.data.collections.new('00   手脚 IK · 肘膝朝向')
mathgroup=rig.data.collections.new('05   解算  |  保持隐藏');mathgroup.is_visible=False
links={};joints={}
for side in 'LR':
 for limb in ['arm','leg']:
  names=[limb+'_'+part+'_'+side for part in ('upper','lower')]+[('hand_' if limb=='arm'else 'ankle_')+side]
  p1,p2,p3=[first(n)for n in names]
  jDir=(p3-p1).normalized()
  pole=((p2-p1)-jDir.dot(p2-p1)*jDir).normalized()
  en=rig.data.bones[names[-1]]
  joints[(limb,side)]=(names,p1,p2,p3,pole,en.matrix_local.to_3x3().col[1].copy(),en.matrix_local.to_3x3().col[2].copy())
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='EDIT')
eb=rig.data.edit_bones
for (limb,side),(names,a,b,c,pole,ey,ez) in joints.items():
 arm=(limb=='arm')
 pr='clavicle_'+side if arm else 'pelvis'
 tag='.'+side
 ik='CTRL.'+('Wrist' if arm else 'Foot')+tag
 hint='CTRL.'+('Elbow' if arm else 'Knee')+tag
 h='MCH.'+limb+'.up'+tag;j='MCH.'+limb+'.lo'+tag
 z=pole.cross(b-a).normalized()
 newBone(h,a,b,z,pr);newBone(j,b,c,z,h,True)
 newBone(ik,c,c+ey*.122,ez,pr if arm else None)
 hintpos=b+pole*.35
 newBone(hint,hintpos,hintpos+V((0,0,.086)),V((0,-1,0)),pr if arm else None)
 for idx,base in ((0,h),(1,j)):
  eb[names[idx]].use_connect=False;eb[names[idx]].parent=eb[base]
 links[(limb,side)]=(h,j,ik,hint,hintpos)
 if arm:
  Y=(c-b).normalized()
  newBone('MCH.PalmAxis'+tag,c,c+Y*.06,z,ik)
  newBone('MCH.Roll'+tag,c,c+Y*.06,z,j)
  for i,suf in enumerate(('_TWIST','_TWIST1')):
   child=eb[names[1]+suf];base=child.head.copy();label='MCH.Radius%d'%i+tag
   newBone(label,base,base+Y*.07,z,j);child.use_connect=False;child.parent=eb[label]
bpy.ops.object.mode_set(mode='OBJECT')
pb=rig.pose.bones
def copyrot(dst,src):
 x=pb[dst].constraints.new('COPY_ROTATION');x.name='世界朝向 · '+src;x.target=rig;x.subtarget=src;x.target_space=x.owner_space='POSE'
 return x
def widget(name,points,edges):
 m=bpy.data.meshes.new(name);m.from_pydata(points,edges,[]);o=bpy.data.objects.new(name,m);hc.objects.link(o);o.hide_render=True;o.hide_set(True);return o
circle=widget('WGT·IK',[(math.sin(i*math.tau/32)*.74,0,math.cos(i*math.tau/32)*.74)for i in range(32)],[(i,(i+1)%32) for i in range(32)])
diamond=widget('WGT·Pole',[(0,0,1),(.72,0,0),(0,0,-1),(-.72,0,0),(0,-.72,0),(0,.72,0)],[(i,(i+1)%4) for i in range(4)]+[(i,j)for j in (4,5)for i in range(4)])
for (limb,side),(h,j,ik,hint,p)in links.items():
 n,a,b,c,po,_,_=joints[limb,side];arm=limb=='arm'
 for nm in (h,j,ik,hint):
  pb[nm].rotation_mode='QUATERNION';pb[nm].ik_stretch=0.
 for nm,widgetob in [(ik,circle),(hint,diamond)]:
  pb[nm].custom_shape=widgetob
  pb[nm].bone.color.palette='THEME04' if side=='L' else 'THEME02'
  pb[nm].lock_scale=(True,True,True)
 inv=pb[j].constraints.new('IK');inv.target=rig;inv.subtarget=ik;inv.chain_count=2
 inv.pole_target=rig;inv.pole_subtarget=hint;inv.pole_angle=0
 inv.use_stretch=False;inv.use_rotation=False;inv.iterations=120
 inv.name='固定骨长 · 双节解算'
 copyrot(n[-1],ik)
 if arm:
  copyrot('MCH.Roll.'+side,'MCH.PalmAxis.'+side)
  for i,amt in enumerate([.29,.68]):
   radius=pb['MCH.Radius%d.'%i+side];radius.rotation_mode='XYZ'
   dr=radius.driver_add('rotation_euler',1).driver;dr.type='SCRIPTED'
   v=dr.variables.new();v.name='twist';v.type='TRANSFORMS'
   target=v.targets[0];target.id=rig;target.bone_target='MCH.Roll.'+side;target.transform_type='ROT_Y'
   target.transform_space='LOCAL_SPACE';target.rotation_mode='SWING_TWIST_Y'
   dr.expression='twist*'+str(amt)
ob.modifiers[0].use_deform_preserve_volume=True
bpy.context.view_layer.update()
for (limb,side),(h,j,ik,hint,p)in links.items():
 n,a,b,c,po,_,_=joints[limb,side]
 say('CHECK',limb,side,'elbow/knee',tuple(round(x,4) for x in pb[n[1]].head-b),'tip error',round((pb[n[2]].head-c).length,6),'roll',pb['MCH.Radius1.'+side].rotation_euler.y)
def handle_loc(name,delta):
 t=rig.data.bones[name].matrix_local.to_quaternion()
 pb[name].location=t.inverted()@V(delta)
def local_rot(n,q):
 r=rig.data.bones[n].matrix_local.to_quaternion()
 return r.inverted()@q@r


