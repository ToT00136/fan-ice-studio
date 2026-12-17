from pathlib import Path
import sys,os,math,bpy,numpy as np,json,time
from mathutils import Quaternion,Euler,Vector as V,Matrix
from math import *
R=Path(__file__).resolve().parent;O=R.parents[1]/'outputs'
PUB=R.parent/'local'
DI=PUB/'制作工程/梵';DI.mkdir(exist_ok=True,parents=True)
T=PUB/'制作工程/剪辑'
D=R;sys.path.insert(0,str(D/'performance'));from cuda import cuda
def read(s):return (D/'performance'/s).read_text(encoding='utf-8-sig')
def fragment(s,a,b):
 s=read(s);return s[s.index(a):s.index(b,s.index(a))]
exec(fragment('acting.py','def track','def facial'))
exec(read('controls.py').split('def handle_loc')[0][-0:] if False else 'def handle_loc'+read('controls.py').split('def handle_loc')[1])
rad=radians;fps=24
def first(n):return rig.data.bones[n].head_local.copy()
def ss(x):x=min(1,max(x,0));return x*x*(3.-2*x)
exec(fragment('acting.py','def smooth','def arms'))
exec(fragment('acting.py','def spring','tt=np.arange'))
exec(fragment('acting.py','def hair_tail','def mainkeys'))
def say(*a):print(*a,flush=True)
def take_source():
 global S,rig,pb,ctrl,props,chains,camera,c0,actor
 bpy.ops.wm.open_mainfile(filepath=str(PUB/'rig/cel.blend'))
 bpy.context.preferences.filepaths.save_version=0
 S=bpy.context.scene
 rig=next(o for o in S.objects if o.type=='ARMATURE' and o.name.startswith('01 梵'));pb=rig.pose.bones
 ctrl=next(o for o in S.objects if o.name.startswith('00   表情'));props=sorted(k for k in ctrl.keys() if k[:2].isdigit())
 actor=next(o for o in S.objects if o.name.startswith('梵 · Femme'))
 for ob in (ctrl,rig):
  if ob.animation_data:ob.animation_data.action=None
 for x in list(S.timeline_markers):S.timeline_markers.remove(x)
 chains={}
 for n in pb.keys():
  if n.split('.')[0]in ('Tail','Mane','Fringe','Curl','Ear','Wisp'):
   chains.setdefault(n.rsplit('.',1)[0],(None,[]))[1].append(n)
 for _,ls in chains.values():ls.sort()
 camera=bpy.data.objects.new('D / 摄影机',bpy.data.cameras.new('D · 摄影机'))
 S.collection.objects.link(camera);S.camera=camera;camera.rotation_mode='QUATERNION';camera.data.clip_start=.012
 # keep all approved materials; hide distant wings and floor sculptures outside this lens
 cammain=bpy.data.collections.get('07   万魔殿 · 原场景')
 for ob in (cammain.objects if cammain else []):
  if ob.type in ('MESH','CURVE','FONT','EMPTY')and ob.parent:
   x,y,z=ob.matrix_world.translation
   if abs(x)>7.95 or y<-4.5 or z>7.3:ob.hide_render=True
 # A single colored silk surface for the bar mat avoids random glossy sparks.
 for item in S.objects:
  if not item.name.startswith(('吧台酒诡垫','垫边银线','垫边花纹','灯焰','烛芯','灯芯','烛台'))or not hasattr(item.data,'materials'):continue
  ismat=item.name.startswith('吧台酒诡垫')
  isflame=item.name.startswith(('灯焰','烛芯','灯芯'))
  nm='D 桌垫'if ismat else ('D 烛焰'if isflame else 'D 压花')
  m=bpy.data.materials.get(nm)
  if not m:
   m=bpy.data.materials.new(nm);m.use_nodes=True;nodes=m.node_tree.nodes
   e=nodes.new('ShaderNodeEmission');e.inputs[0].default_value=(.027,.007,.023,1.) if ismat else ((1.,.56,.18,1)if isflame else (.45,.168,.11,1))
   m.node_tree.links.new(e.outputs[0],next(n for n in nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
  item.data.materials.clear();item.data.materials.append(m)
 S.render.fps=24;S.render.fps_base=1;S.render.resolution_x=1600;S.render.resolution_y=900;S.render.resolution_percentage=100
 S.cycles.samples=16;S.cycles.use_adaptive_sampling=False
 S.render.image_settings.file_format='PNG';S.render.image_settings.compression=14
 S.render.use_persistent_data=True;S.cycles.use_denoising=False
 # deterministic screen tones
 S.cycles.use_animated_seed=False
 S.render.filepath='//分镜出帧/'
# hand coordinates are shoulder-relative; the elbow hint and axial roll are separate from wrist direction.
poses={
 'lap':((.025,-.40,-.375),(.20,-.78,-.52),(.30,-.21,.4),.18),
 'down':((-.216,-.33,-.49),(-.22,-.56,-.83),(1,-.04,.08),.21),
 'heart':((.073,-.39,-.122),(.88,.06,.55),(.15,1,.17),.28),
 'swear':((.009,-.362,-.059),(.84,-.20,.74),(.20,1,.12),.074),
 'hold':((.02,-.401,-.1),(.75,-.1,.57),(.18,1,.085),.59),
 'sip':((.07,-.349,.028),(.55,.1,.86),(.23,1,.095),.33),
 'lips':((.095,-.337,.064),(.455,.03,1.),(.35,.94,.1),.45),
 'beckon':((.02,-.488,-.04),(.38,-.66,.586),(.35,.32,.91),.58),
 'open':((.077,-.61,-.048),(.15,-1,.19),(.16,.05,1),.058),
 'stretch':((.107,-.626,.024),(.12,-.99,.33),(.08,.24,.98),.06),
 'curl':((.107,-.576,-.034),(.21,-.86,.31),(.18,.32,.99),.92),
 'no':((-.051,-.569,.019),(.13,-.29,.96),(.19,-1,-.13),.015),
 'wall':((-.082,-.495,.112),(.28,-.16,.95),(.22,-.97,-.18),.076),
 'claw':((-.008,-.567,.049),(.33,-.52,.82),(.59,-.77,-.18),.73),
 'hide':((.019,-.391,.174),(.95,.15,.21),(.12,1,.17),.19),
 'cheek':((-.01,-.295,.144),(.57,.0,.85),(.50,.82,.22),.154),
 'pull':((-.146,-.486,-.155),(.21,-.834,.35),(.52,.28,.90),.79)
}
def hp(n):
 q=poses[n];return (*q[0],*q[1],*q[2],q[3])
def hands(f):
 for side,s in [('R',-1.),('L',1.)]:
  hand=actionR if side=='R'else actionL
  u=hand(f);v=V(u[:3]);d=V(u[3:6]);pn1=V(u[6:9]);bend=u[9]
  if side=='L':
   v.x=-v.x+.079;d.x*=-1;pn1.x*=-1
   v.y-=.022
  else:v.y-=.026*smooth(v.y,-.52,-.402)
  if side=='L'and v.z>-.24:v.x+=.028;v.z-=.031
  goal,upper,m=motion.wrist(f,side,v)
  v=V(goal)
  if v.length>.646:v.length=.646
  reach=smooth(-v.y,.37,.62);lift=min(7,1+max(0,v.z+.08)*23+reach*2.1)
  go('clavicle_'+side,(0,-s*lift,-s*(1+reach*8.65)),f)
  elbow=V((s*(.44-.146*reach),-.13+.231*reach,-.656))
  elbow=elbow.lerp(V(upper)*.78,.43*m)
  c=first('hand_'+side);a=first('arm_upper_'+side)
  pos('CTRL.Wrist.'+side,a+v-c,f);pos('CTRL.Elbow.'+side,a+elbow-first('CTRL.Elbow.'+side),f)
  mid=first('finger_middle_0_'+side);ix=first('finger_index_0_'+side);pk=first('finger_pinky_0_'+side)
  fdir=(mid-c).normalized();normal=(pk-ix).cross(fdir).normalized()*s
  ori=basis(d,pn1)@basis(fdir,normal).inverted()
  rot('CTRL.Wrist.'+side,ori,f);axis=fdir.cross(normal).normalized()
  for digit,amp,sp,delay in [('index',.78,-5.,2.0),('middle',.93,-1.,1.37),('ring',1.03,1.,.54),('pinky',1.10,4.,0.)]:
   b=hand(f-delay)[9]
   if digit=='index'and d.z>.7:b*=.44
   for j,ang in enumerate((43,58,26)):
    q=Quaternion(axis,rad((1.7+ang*b)*amp))
    if not j:q=Quaternion(normal,rad(sp*(1-b)))@q
    rot('finger_'+digit+'_'+str(j)+'_'+side,q,f)
  for j,z in enumerate([8,20,12]):rot('finger_thumb_'+str(j)+'_'+side,Quaternion(axis,rad(1.7+z*bend))@Quaternion(normal,rad((-6 if j==0 else 0)*(1.-.86*bend))),f)
# A palette of facial intentions. Gaze and blinking are separately timed.
emote={
#  soften raise slant rBrow lBrow brow arch jaw smile side round stretch blush shadow shrink
 'still':(.13,.02,.04,-.04,0.,.2,.02,-.12,0,.0,.0,.09,.08,.08),
 'curious':(-.08,.01,.12,.53,.36,.25,.28,-.21,0.,.67,0.,.13,.06,.12),
 'light':(.04,.18,.02,.31,.29,-.05,.0,.49,.12,.01,.08,.37,0,-.08),
 'happy':(.07,.93,-.15,.32,.28,.08,.0,.66,-.15,0,.07,.50,0,-.05),
 'fond':(.335,.24,-.16,.22,.38,.18,.108,.52,.14,.03,.06,.56,.09,-.1),
 'stung':(-.23,.0,.02,.64,.43,.18,.33,-.39,-.02,.74,0,.17,.12,.69),
 'doubt':(.21,.0,.07,-.24,.23,.42,.05,-.33,.15,.14,.02,.20,.28,.28),
 'lost':(.36,.032,.23,-.24,-.26,.83,.08,-.81,-.18,.26,0,.13,.41,.27),
 'hurt':(.15,.023,.24,-.37,-.11,.95,.25,-.84,-.17,.18,.0,.26,.36,.38),
 'dark':(.56,.0,-.23,-.39,-.25,-.51,.0,.01,.41,0,.09,.26,.88,.60),
 'smirk':(.451,.14,-.39,-.32,.22,-.58,.0,.65,.75,0,.11,.53,.91,.56),
 'want':(-.088,.0,-.22,-.58,-.42,-.72,.34,-.22,.06,.34,.19,.47,.75,.96),
 'quiet':(.417,.09,.18,-.21,-.12,.63,.0,.12,-.245,0,.08,.23,.28,.19),
 'gone':(.37,.01,.07,-.19,-.21,.33,.0,-.12,0.,0.,0.,.02,.58,.39)
}
def plan(label,duration,cam,head,expression,eyes,rh,lh,earcue,blinks,tw=0):
 global motion
 from library import Stage
 motion=Stage(label,round(duration*24))
 rig['动捕参考']=motion.key;rig['腕部迁移权重']=list(motion.m)
 global actionR,actionL,headarr,torsarr,response,ears,earlag,springTail,bounce,wave
 N=round(duration*24);fscale=(N-1)/100
 def curve(x,d=None):
  q=[(1+e[0]*fscale,*((e[1:])if d is None else d(e[1])))for e in x]
  return track(q)
 actionR=curve(rh,hp);actionL=curve(lh,hp);body=curve(head);eye=curve(eyes);expression=curve(expression,lambda a:emote[a]);ec=curve(earcue)
 camT=curve(cam);tt=np.arange(-40,N+1,1)
 headarr=np.array([body(f)[:3]for f in tt]);torsarr=np.array([body(f)[3:6]for f in tt])
 ears=np.array([ec(f)[:2]for f in tt])
 response={}
 for typ,w,z in [('Mane',13,.59),('Wisp',15,.48),('Fringe',25,.66),('Curl',19,.57)]:
  response[typ]=spring(headarr,w,z)-headarr
 earlag=spring(ears,17,.49)-ears
 wave=np.array([ec(f)[2]for f in tt]);springTail=spring(wave,9,.65);bounce=spring(-wave,12,.55)
 hist.clear();cq=None
 for f in sorted(set(list(range(1,N+1,3))+[N])):
  z=body(f);hd=z[:3];tor=z[3:6];t=2*pi*f/(24*4)+tw
  b=motion.get(motion.t,f)
  tor=tor+[sin(t)*.47,0,0]+b*.83
  hd=hd+b*.36
  dp=np.clip(motion.get(motion.move,f),[-.045,-.037,-.027],[.045,.037,.027])*.6
  pos('pelvis',dp+(z[6]*.021,-.004,-.006+cos(t)*.002),f)
  for i,k in enumerate((.21,.31,.30,.18)):go('spine_'+str(i),tor*k,f)
  neck=(body(f-1.6)[:3]-tor)*.30;go('neck_0',neck,f);go('head',hd-tor-neck,f)
  hands(f);hair_tail(f)
  a,b,c,az,el,dist,fl,roll=camT(f)
  pt=V((a,b,c));theta,phi=rad(az),rad(el)
  off=V((sin(theta)*cos(phi),-cos(theta)*cos(phi),sin(phi)))
  camera.location=pt+off*dist
  q=((-off).to_track_quat('-Z','Y')@Quaternion((0,0,1),rad(roll)))
  if cq and q.dot(cq)<0:q.negate()
  cq=q.copy();camera.rotation_quaternion=q
  camera.keyframe_insert(data_path='location',frame=f);camera.keyframe_insert(data_path='rotation_quaternion',frame=f)
  camera.data.lens=fl;camera.data.keyframe_insert(data_path='lens',frame=f)
 for f in sorted(set(list(range(1,N+1,2))+[N])):
  e=expression(f);ex=eye(f);v=[ex[0],ex[1],e[13],.06,0.,0.,*e[:13]]
  for j,k in enumerate(props):
   if j in (4,5):continue
   val=float(v[j])
   if j==12 and val>.07:val+=.038*sin(f*.48)*min(1.,val/.15)
   ctrl[k]=val;ctrl.keyframe_insert(data_path='["'+k+'"]',frame=f,group='表情')
 for j,k in enumerate(props[4:6]):
  chain=[(1.,0.)]
  for target,hold in blinks:
   b=target*fscale+1+j*.175
   chain+=[(max(1,b-2.8),0.),(max(1,b),1.),(min(N,b+hold),1.),(min(N,b+hold+4.1),0.)]
  if not blinks or chain[-1][0]<N:chain.append((N,0.))
  for f,y in chain:ctrl[k]=y;ctrl.keyframe_insert(data_path='["'+k+'"]',frame=f,group='眨眼')
 S.frame_start=1;S.frame_end=N;S.frame_set(1)
 for o,tag in [(rig,'骨骼'),(ctrl,'表情'),(camera,'轨道'),(camera.data,'焦距')]:
  a=o.animation_data.action;a.name=label+' / '+tag;a.use_fake_user=True
  for layer in a.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for c in bag.fcurves:
      for p in c.keyframe_points:
       p.interpolation='BEZIER';p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
      c.update()
 return [label,N]


