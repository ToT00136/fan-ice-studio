from base import *
from mathutils.kdtree import KDTree
from math import radians as rad
rig.name='01 梵  |  原骨架 + 续接'
ob.name='梵 · Femme Soule  /  xxxlan'
rig.data.name='Femme Soule   •   D'
bpy.context.view_layer.objects.active=rig;rig.select_set(True)
for o in list(S.objects):
 if o.type in {'LIGHT','CAMERA'}:o.hide_set(False)
# Only rig-dependent groups are rebound, including the matching inverted hull.
extra=rig.data.collections.new('01   耳朵、前发、后发与尾巴')
body=rig.data.collections.new('02   躯干、眼与四肢')
fingers=rig.data.collections.new('03   手指')
helpers=rig.data.collections.new('04   游戏辅助骨')
for b in rig.data.bones:
 coll=fingers if b.name.startswith('finger_')else body if b.name.startswith(('head','neck_0','arm_','hand_','eye_','pelvis','clavicle','ankle','leg_','spine')) else helpers
 coll.assign(b)
for c in rig.data.collections:
 if c.name not in (extra.name,body.name,fingers.name):c.is_visible=False
bpy.ops.object.mode_set(mode='EDIT')
chains={}
def chain(label,parent,pts):
 pts=np.array(pts,float)
 ns=[]
 for i,(a,b)in enumerate(zip(pts,pts[1:])):
  n=label+'.%02d'%(i+1);ns.append(n)
  bone=rig.data.edit_bones.new(n)
  bone.head=Vector(a);bone.tail=Vector(b)
  bone.use_deform=True;bone.parent=rig.data.edit_bones[parent];bone.use_connect=i>0
  bone.align_roll(Vector((0,-1,0)));bone.use_inherit_rotation=True
  extra.assign(bone);parent=n
 chains[label]=(pts,ns)
tail=np.array([[0,.085,1.565],[-.027,.246,1.475],[-.128,.335,1.293],[-.302,.330,1.103],[-.369,.329,.953],[-.248,.322,.863],[.019,.320,.857],[.287,.314,.815],[.442,.311,.739],[.478,.312,.584],[.347,.347,.464],[.18,.427,.408],[.097,.553,.342],[.101,.701,.331],[.101,.814,.459],[.103,.927,.628],[.102,1.026,.672],[.098,1.119,.63]])
chain('Tail','pelvis',tail)
chain('Mane.M','head',[(0,.081,2.386),(0,.172,2.21),(0,.197,2.05),(0,.183,1.896),(0,.184,1.756)])
chain('Fringe.M','head',[(0,-.142,2.548),(0,-.195,2.471),(0,-.199,2.364)])
for side,s in [('R',-1),('L',1)]:
 def mc(name,pts):chain(name+'.'+side,'head',[(x*s,y,z)for x,y,z in pts])
 mc('Ear',[(.129,.054,2.43),(.205,.105,2.355),(.284,.140,2.262),(.325,.164,2.19),(.354,.175,2.211)])
 mc('Mane',[(.101,.054,2.343),(.167,.122,2.2),(.204,.129,2.06),(.249,.127,1.925),(.23,.122,1.798)])
 mc('Fringe',[(.074,-.094,2.534),(.137,-.109,2.415),(.146,-.125,2.324),(.077,-.146,2.247)])
 mc('Curl',[(.099,.005,2.34),(.149,-.012,2.243),(.172,.005,2.166),(.174,.035,2.098)])
 mc('Wisp',[(.103,.127,2.26),(.217,.16,2.20),(.317,.144,2.131),(.41,.141,2.01)])
bpy.ops.object.mode_set(mode='OBJECT')
for n,(pts,names) in chains.items():
 for name in names:
  b=rig.data.bones[name]
  b.color.palette='THEME04' if n.startswith('Ear')else 'THEME09' if n=='Tail'else 'THEME03'
  ob.vertex_groups.new(name=name)
themed={}
def setpiece(seg,tag):
 for num in seg:themed[num]=tag
setpiece([0,457],'Tail')
setpiece([936,464],'Ear.R');setpiece([945,466,16,90,101,684,825],'Ear.L')
for i in range(928,1065):
 if i in themed:continue
 ids=islands[i];pts=verts[ids]
 x,y,z=pts.mean(0);mi=pts.min(0);ma=pts.max(0)
 side='.L' if x>0 else '.R'
 if i in (928,943,944,954,966,968,969,972,993,994)or mi[2]>2.464: continue
 if i in (955,957,952,953):tag='Wisp'+side
 elif i in (970,986,989,990,991,992,964,965)or (abs(x)<.055 and y<-.108):tag='Fringe.M'
 elif i in (929,948,951,995):tag='Mane.M'
 elif i in (996,997)or(y<.069 and mi[2]<2.211 and ma[2]<2.37):tag='Curl'+side
 elif y<-.042:tag='Fringe'+side
 elif mi[2]<2.2 or x*y!=0 and mi[2]<2.325: tag='Mane'+(side if abs(x)>.07 else '.M')
 else:continue
 themed[i]=tag
# Match only hair hull islands to their nearest original strand. Do not pick up horns or collar.
kh=KDTree(len(verts));kc=KDTree(len(verts));iris={}
for j,ids in enumerate(islands):
 m=va[ids[0]]
 if m==2:continue
 for i in ids:
  (kh if m in (4,5)else kc).insert(verts[i],j)
kh.balance();kc.balance()
for j in range(455,927):
 if j in themed or verts[islands[j],2].max()<1.72:continue
 votes=collections.Counter()
 for i in islands[j]:
  p=verts[i];_,ref,d=kh.find(p);_,other,d2=kc.find(p)
  votes[themed.get(ref if d<d2 else other,None)]+=1
 tag=votes.most_common(1)[0][0]
 if tag:themed[j]=tag
# Skin smoothly at joints, one consistent interpolation field on split vertices and outline.
def clamp(x):return min(1,max(0,x))
def ss(x):
 t=clamp(x);return t*t*(3-2*t)
def skin(seg,tag):
 pts,names=chains[tag];ids=[k for j in seg for k in islands[j]]
 xyz=verts[ids]
 delta=pts[1:]-pts[:-1]
 l2=(delta*delta).sum(1)
 a=((xyz[:,None,:]-pts[None,:-1])*delta[None]).sum(2)/l2
 u=np.clip(a,0,1)
 err=np.linalg.norm((xyz[:,None,:]-pts[None,:-1])-u[:,:,None]*delta[None],axis=2)
 ind=err.argmin(1)
 w=ind+u[np.arange(len(ids)),ind]
 if tag.startswith('Mane'):
  w=np.interp(xyz[:,2],pts[::-1,2],np.arange(len(pts))[::-1])
 if tag.startswith('Curl'):w=np.interp(xyz[:,2],pts[::-1,2],np.arange(len(pts))[::-1])
 if tag.startswith('Fringe'):w=np.interp(xyz[:,2],pts[::-1,2],np.arange(len(pts))[::-1])
 if tag.startswith('Ear'):
  w=np.interp(.57*np.abs(xyz[:,0])-.43*xyz[:,2],.57*np.abs(pts[:,0])-.43*pts[:,2],np.arange(len(pts)))
 if tag=='Tail':
  w[xyz[:,2]>1.4]=np.minimum(w[xyz[:,2]>1.4],1.5)
 parent='pelvis' if tag=='Tail' else 'head'
 oldmap=collections.defaultdict(list)
 for k in ids:
  for g in me.vertices[k].groups:oldmap[g.group].append(k)
 for g,ii in oldmap.items():ob.vertex_groups[g].remove(ii)
 for k,t in zip(ids,w):
  q=min(len(names)-1,max(-.98,float(t)-.51))
  i=math.floor(q);f=q-i
  left=names[i] if i>=0 else parent
  right=names[min(i+1,len(names)-1)]
  v=.52*f+.48*ss(f)
  if left==right:ob.vertex_groups[left].add([k],1,'REPLACE')
  else:
   if 1-v>1e-6:ob.vertex_groups[left].add([k],1-v,'REPLACE')
   if v>1e-6:ob.vertex_groups[right].add([k],v,'REPLACE')
 say('SKIN',tag,len(ids),len(names))
for tag in chains:skin([i for i,k in themed.items()if k==tag],tag)
me.update()
rig.data.display_type='STICK'
rig.show_in_front=True
bpy.context.view_layer.update()

