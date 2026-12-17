from controls import *
from math import radians,cos,sin,pi,sqrt,atan2,exp
F=264;fps=24
S.frame_start=1;S.frame_end=F;S.render.fps=fps;S.render.fps_base=1.
# Smooth segmented curves, monotone tangents, controlled overshoot at independent joints.
def track(stops):
 T=np.array([i[0]for i in stops],float);P=np.array([i[1:]for i in stops],float)
 K=np.zeros_like(P);h=np.diff(T)
 D=np.diff(P,axis=0)/h[:,None]
 for i in range(1,len(T)-1):
  l=D[i-1];r=D[i];m=(l*r>0)
  K[i,m]=2*l[m]*r[m]/(l[m]+r[m])
 def read(f):
  i=np.searchsorted(T,f,side='right')-1
  if i<0:return P[0]
  if i>=len(T)-1:return P[-1]
  t=(f-T[i])/h[i]
  return (P[i]*(2*t+1)+K[i]*h[i]*t)*(1-t)**2+(P[i+1]*(3-2*t)+K[i+1]*h[i]*(t-1))*t*t
 return read
def cr(*pts):return track(pts)
def facial(field,*pts):
 n=props[field]
 for t,v in pts:
  ctrl[n]=float(v);ctrl.keyframe_insert(data_path='["'+n+'"]',frame=t,group='表情 · '+n)
# The cue is offscreen. Eyes dart before neck turns, then catch the viewer.
facial('gx',(1,-.32),(13,-.33),(15,.91),(20,.94),(27,.38),(31,.31),(37,.42),(46,.38),(51,.32),(53,-.47),(58,-.19),(66,-.04),(77,-.04),(83,.12),(93,-.07),(108,-.1),(114,-.06),(117,.18),(121,.12),(128,.18),(130,-.37),(137,-.41),(141,-.28),(146,-.26),(150,-.53),(166,-.28),(187,-.2),(205,-.25),(207,.2),(215,.19),(223,-.06),(236,-.02),(247,.04),(252,.012),(264,.02))
facial('gy',(1,-.63),(12,-.65),(16,.27),(19,.29),(28,.05),(33,.14),(42,.23),(47,.21),(52,.09),(61,.0),(81,.12),(91,.06),(112,-.04),(116,-.1),(120,.15),(127,.14),(132,-.51),(142,-.64),(151,-.88),(167,-.68),(187,-.51),(204,-.46),(209,.73),(217,.61),(225,.23),(231,.0),(238,.067),(264,.071))
for side,delay in [('R',0),('L',1)]:
 facial('blink'+side,(1,.03),(14,0),(21+delay,0),(23+delay,1),(24+delay,1),(27+delay,0),(45,0),(48+delay,.92),(49+delay,1),(53+delay,0),(64,0),(68+delay,1),(75+delay,1),(81+delay,0),(114,0),(128,0),(132+delay,.36),(135+delay,0),(157,0),(161+delay,1),(163+delay,.98),(168+delay,.14),(176,.14),(184+delay,1),(198,1),(201+delay,.83),(207+delay,.11),(211+delay,0),(263,0))
facial('soft',(1,.35),(12,.37),(17,-.04),(29,-.23),(33,-.23),(44,-.041),(62,.13),(82,.015),(106,.08),(129,.12),(134,.23),(145,.09),(162,.32),(178,.46),(195,.58),(203,.61),(213,.01),(219,-.09),(236,.31),(248,.46),(264,.426))
facial('cheer',(1,.02),(34,0),(55,.2),(66,.87),(73,1),(81,.36),(97,.53),(113,.38),(136,0),(168,.02),(199,0),(220,0),(251,.16),(264,.18))
facial('slant',(1,.11),(29,.0),(66,-.18),(111,-.04),(151,.19),(196,.24),(215,.05),(239,-.45),(264,-.37))
facial('shrink',(1,.09),(18,-.014),(30,.32),(39,.25),(61,-.11),(120,-.04),(131,.12),(147,.39),(171,.21),(201,.29),(208,.89),(221,.67),(245,.54),(264,.53))
facial('near',(1,.11),(28,-.2),(58,.13),(91,.35),(127,.25),(146,.89),(171,.55),(211,.09),(252,.31))
facial('highR',(1,-.13),(14,-.15),(20,.72),(31,.86),(49,.38),(65,.19),(84,.48),(110,.34),(123,.63),(132,.15),(154,-.18),(170,-.41),(203,-.47),(214,.13),(239,-.34),(264,-.36))
facial('highL',(1,-.09),(14,-.18),(22,.33),(33,.91),(48,.55),(65,.08),(90,.39),(114,.54),(131,.23),(151,-.25),(182,-.27),(199,-.33),(222,.31),(237,.02),(264,.17))
facial('worry',(1,.23),(23,-.27),(36,.052),(68,.25),(98,-.05),(119,.14),(132,.39),(163,.96),(183,.83),(202,.79),(218,-.65),(237,-.57),(264,-.6))
facial('smile',(1,-.22),(15,-.18),(30,-.35),(44,-.16),(54,.14),(64,.47),(72,.66),(81,.53),(95,.47),(114,.42),(127,.27),(131,.13),(138,-.08),(144,-.38),(153,-.83),(166,-.86),(176,-.59),(190,-.63),(205,-.38),(219,-.24),(226,-.07),(241,.41),(248,.64),(255,.56),(264,.49))
facial('jaw',(1,.0),(16,0),(21,.11),(27,.17),(31,.61),(35,.52),(45,.26),(51,.0),(54,.0),(58,.19),(61,.27),(64,.04),(66,.0),(73,.0),(77,.0),(82,.14),(86,.23),(90,.14),(96,.0),(112,.0),(125,0),(133,.04),(138,.27),(145,.19),(153,.02),(162,0),(169,.27),(173,.19),(180,0),(222,0),(230,.0),(238,.0),(247,.0),(252,.0),(264,.0))
facial('round',(1,.12),(19,.23),(32,.82),(42,.72),(51,.23),(60,.61),(68,.0),(80,.06),(85,.26),(92,.05),(113,0),(137,.65),(148,.06),(164,.08),(170,.54),(187,0),(218,0),(264,.0))
facial('wide',(1,0),(56,0),(71,.07),(84,.094),(117,.0),(220,0),(248,.22),(264,.15))
facial('sneer',(1,.06),(36,0),(73,-.19),(113,-.07),(143,.05),(175,-.17),(218,.09),(232,.53),(248,.87),(264,.73))
facial('blush',(1,.12),(37,.14),(63,.51),(81,.67),(121,.47),(153,.26),(186,.16),(223,.31),(242,.58),(264,.63))
facial('shade',(1,.14),(23,.0),(119,.0),(148,.18),(181,.42),(204,.71),(217,.6),(236,.86),(264,.92))
# Pose vectors are [pitch-down, lean-right, turn-right] in the model's rest space
headT=cr((1,11,-4,-17),(11,12,-4.5,-18),(16,10,-4,-16),(20,6,-3,-8),(27,-4.5,4.8,24),(30,-5.4,5.5,27),(36,-2.6,3.1,22),(44,-3.6,2.8,21),(49,-.8,1,16),(57,-1.3,-4.6,-3),(62,-3.3,-6.5,-4),(68,2.1,-10,-2),(73,3.4,-11.7,-1),(80,-4,-6.8,2.1),(91,-2.7,-3,1.4),(102,.1,-2,1),(111,1.1,-1.5,.2),(121,.18,3,2.3),(128,.5,4.3,2.6),(135,1,3,1.6),(142,4,0,-4),(153,12.5,-5,-14),(157,13.2,-6,-15),(164,11.8,-5.5,-14.3),(173,14.1,-7,-11),(184,18.4,-6,-7),(195,19,-5.8,-7),(203,18.8,-5,-6.4),(210,17.2,-4.5,-6.8),(220,7.,-1,-1),(228,3.2,2.4,1.8),(235,4.8,3.2,1.1),(244,6.2,8.6,0),(251,5.5,10.5,-1.1),(264,5.8,9.4,-1))
chest=cr((1,2,-2,-7),(17,2.6,-2.3,-7.7),(24,1,-1,0),(34,-3.4,1,9),(43,-2.,.5,8),(53,-1.5,-.1,4),(64,-1.6,-1,0),(75,1,-2,-1),(87,2.,-1,-1.4),(103,6.5,-2.8,-7),(115,7,-3,-7.2),(128,6,-2.4,-7),(144,5.4,-2,-6),(152,3,-1,-3),(164,-.6,1,2),(173,1,1.7,2.3),(187,4.7,1.2,1),(204,4.9,1.3,1),(224,3.1,.5,-1),(240,4.,1.,-1.2),(254,4.4,1.8,-1.9),(264,4.1,1.6,-1.9))
ear=cr((1,-8,-10),(9,-8.9,-10.6),(13,5,19),(16,14,12),(21,6,6),(25,3,-1),(31,19,15),(37,10,6),(43,13,10),(55,7,5),(63,16,13),(69,8,4),(75,11,6),(83,19,14),(88,13,10),(96,15,12),(112,13,12),(121,9,15),(130,8,9),(139,4,.5),(154,-14,-18),(161,-13,-16),(182,-21,-23),(194,-19,-22),(205,-18,-22),(211,-16,-6),(219,-7,-4),(226,-5,-9),(235,-9,-8),(251,-3,-13),(264,-6,-12))
# Compact prop-free acting: R hand rises to call, opens in welcome, closes on nothing and returns.
handL=cr((1,.233,-.259,-.499),(14,.245,-.249,-.508),(29,.239,-.297,-.47),(44,.215,-.272,-.496),(65,.211,-.321,-.462),(82,.218,-.38,-.401),(99,.22,-.431,-.357),(110,.239,-.441,-.33),(142,.205,-.429,-.339),(161,.197,-.372,-.39),(188,.197,-.348,-.429),(207,.197,-.343,-.433),(245,.218,-.375,-.401),(264,.219,-.373,-.396))
# Right palm basis. Direction down fingers, inward palm vector, and curl.
palmR=cr((1,.83,.16,.61,0,1,0,.22),(25,.89,.12,.57,.1,1,.06,.2),(51,.75,.07,.73,.18,1,.12,.27),(72,.83,-.1,.7,.16,.79,.28,.12),(81,.84,-.4,.47,.12,.52,.61,.23),(91,.61,-.77,.03,.17,.15,.98,.08),(104,.22,-1,.04,.21,.0,1,-.03),(113,.08,-1,.21,.16,.0,1,.05),(125,.1,-1,.12,.18,.0,1,.07),(134,.14,-1,.08,.17,.0,1,.1),(141,.23,-.95,.21,.32,.07,.99,.45),(150,.31,-.86,.24,.34,.1,.94,.9),(161,.65,-.29,.51,.35,.51,.77,.81),(172,.87,.06,.51,.26,1,.11,.46),(193,.86,.11,.62,.18,1,.09,.57),(218,.87,.14,.57,.16,1,.1,.53),(246,.83,.19,.67,.13,1,.05,.75),(264,.85,.16,.6,.11,1,.08,.61))
shift=cr((1,-.014,0),(19,-.016,-.007),(38,.016,-.003),(56,.012,.0),(75,.004,-.007),(106,-.025,-.016),(133,-.021,-.012),(164,.009,-.001),(190,.014,-.011),(211,.013,-.012),(240,.002,-.007),(264,.003,-.006))


# Right wrist key poses in shoulder coordinates. The first half stays at the near side of her chest.
handR=cr((1,.071,-.302,-.166),(15,.076,-.304,-.161),(30,.048,-.31,-.143),(46,.057,-.298,-.135),(55,.032,-.301,-.112),(66,-.008,-.313,-.079),(77,-.06,-.34,-.083),(83,-.072,-.388,-.113),(93,-.02,-.519,-.114),(104,.062,-.61,-.072),(110,.076,-.623,-.065),(117,.081,-.62,-.067),(127,.083,-.613,-.073),(137,.094,-.625,-.061),(145,.09,-.602,-.079),(152,.064,-.50,-.133),(160,.043,-.345,-.152),(171,.039,-.294,-.126),(181,.074,-.30,-.107),(199,.068,-.294,-.105),(212,.069,-.295,-.107),(236,.083,-.291,-.103),(251,.086,-.289,-.106),(264,.081,-.291,-.106))
shoulder=cr((1,-1.,1.4,.0),(16,-1.2,1,.0),(29,2.5,-1.8,1.9),(42,1.9,-.4,1.2),(59,2.6,-.7,1.7),(70,4.,-.3,2.9),(80,-.4,.0,1.5),(94,5.6,9,2.1),(107,4.,12,1.8),(123,3.8,12,1.6),(133,4.7,13.6,2.1),(144,1.4,11,2.2),(157,-2.,3.6,-.5),(172,1.2,1.8,-.75),(191,2.8,3.6,1.3),(218,2.4,3.1,1.4),(246,1.1,2.8,1.1),(264,1.5,2.7,1.3))
# Dynamic tail action is intentional at the root. Secondary joints respond with delay and damping.
swish=cr((1,-.12),(13,-.15),(25,.04),(42,.8),(57,.46),(78,-.37),(95,-.48),(120,.47),(136,.56),(164,-.33),(190,-.19),(206,-.08),(227,.34),(247,.3),(264,.23))
flick=cr((1,.0),(11,.0),(27,.92),(43,.45),(53,.19),(65,.94),(92,.61),(106,.93),(119,.51),(140,.36),(164,-.34),(186,-.47),(203,-.27),(219,.63),(239,.86),(264,.55))
def smooth(t,pre,post):return ss((t-pre)/(post-pre))
def qt(v):return Euler(tuple(rad(z)for z in v),'XYZ').to_quaternion()
def basis(d,y):
 a=V(d).normalized();b=V(y)-a*V(y).dot(a);b.normalize();return Matrix((a,b,a.cross(b))).transposed().to_quaternion()
hist={}
def rot(n,q,f):
 b=pb[n];b.rotation_mode='QUATERNION';q=local_rot(n,q);q.normalize()
 if n in hist and q.dot(hist[n])<0:q.negate()
 hist[n]=q.copy();b.rotation_quaternion=q
 b.keyframe_insert(data_path='rotation_quaternion',frame=f,group=n)
def pos(n,delta,f):
 handle_loc(n,delta);pb[n].keyframe_insert(data_path='location',frame=f,group=n)
def go(n,angles,f):rot(n,qt(angles),f)
def arms(f):
 for side,s in [('R',-1),('L',1)]:
  h,j,ik,hint,hintpos=links['arm',side];names,a,b,c,po,_,_=joints['arm',side]
  lift,forward,droop=shoulder(f)
  if s==-1:
   go('clavicle_'+side,(0,lift,forward),f)
   v=V(handR(f))
   z=palmR(f)
   direct0=V(z[:3]);normal=V(z[3:6]);curl=z[6]
   rel=smooth(f,71,107)*(1-smooth(f,137,169))
   pole=V((-.438+.16*rel,-.114+.163*rel,-.621))
   direct0.y-=.20*(1.-rel)
   direct0.z+=.055*(1.-rel)
   if f>144:curl=curl*(1.-.55*smooth(f,150,176))
   v.y-=.008+.041*(1.-rel)+.024*smooth(f,220,248)
  else:
   go('clavicle_'+side,(0,-droop,-2.5),f)
   v=V(handL(f));v.x+=.025;v.y-=.036;v.z+=.016;normal=V((-.85,-.14,.05));curl=.15+.04*sin(.093*f)
   pole=V((.36,.115,-.46))
  pos(ik,a+v-c,f);pos(hint,a+pole-hintpos,f)
  # Construct a palm frame from finger landmarks on this hand. The twist helper distributes axial roll.
  m=first('finger_middle_0_'+side);index=first('finger_index_0_'+side);pinky=first('finger_pinky_0_'+side)
  fd=(m-c).normalized();pn=(pinky-index).cross(fd).normalized()*s
  if s>0:direct0=V((.15,-.61,-.81))
  ori=basis(direct0,normal)@basis(fd,pn).inverted()
  rot(ik,ori,f)
  axis=fd.cross(pn).normalized()
  for digit,amp,sp,delay in [('index',.75,-4,2.1),('middle',.93,-1,1.15),('ring',1.04,1,.62),('pinky',1.13,4,0.)]:
   bend=palmR(f-delay)[6] if s<0 else curl
   for idx,basebend in enumerate([43,57,28]):
    n='finger_'+digit+'_'+str(idx)+'_'+side
    q=Quaternion(axis,rad((2.+basebend*bend)*amp))
    if idx==0:q=Quaternion(pn,rad(sp*1.05*(1.-bend)))@q
    rot(n,q,f)
  for k,d in enumerate([8,19,11]):
   rot('finger_thumb_'+str(k)+'_'+side,Quaternion(axis,rad(2.+d*curl))@Quaternion(pn,rad((-7 if k==0 else 0)*(1.-.9*curl))),f)
# Critically bounded rotational spring model. Four solver substeps for every frame.
def spring(samples,w,z):
 x=np.array(samples[0],float);v=x*0;out=[]
 for i,a in enumerate(samples):
  target=np.array(a,float)
  for k in range(4):
   v+=(w*w*(target-x)-2*z*w*v)/(4*fps);x+=v/(4*fps)
  out.append(x.copy())
 return np.array(out)
tt=np.arange(-40,F+1,1)
def sample(func):return np.array([func(i)for i in tt])
headarr=sample(headT);torsarr=sample(chest)
response={}
for typ,w,z in [('Mane',12,.56),('Wisp',15,.46),('Fringe',25,.64),('Curl',19,.56)]:
 response[typ]=spring(headarr,w,z)-headarr
ears=sample(ear);earlag=spring(ears,17,.51)-ears
wave=sample(swish).ravel()
springTail=spring(wave,9,.63)
tailF=sample(flick).ravel();bounce=spring(tailF,12,.57)
def hair_tail(f):
 ii=f+40;hd=headarr[ii];body=torsarr[ii]
 for tag,(pts,names) in chains.items():
  tp=tag.split('.')[0];side=tag[-1];s=1 if side=='L'else -1 if side=='R'else 0
  for j,n in enumerate(names):
   i=ii-j
   if tp=='Tail':
    t=j/16
    wd=springTail[ii-int(.98*j)];rf=bounce[ii-int(.8*j)];wc=wave[ii-int(j*.66)]
    # A controlled, offset curl. No length scaling.
    x= (1.25*wd if j<4 else 0.)+( .7*wd if 7<=j<=10 else 0.)+ (3.6*rf if j>=12 else 0.)
    y= (2.4*wd if j<4 else -.68*wd if j<9 else .86*wc)+(1.4*rf if 10<=j<14 else 0.)
    az= (1.36*wc if j<3 else -.94*wd if j<8 else 1.57*wd if j<11 else 5.9*wd)
    go(n,(x,y,az),f)
   elif tp=='Ear':
    which=1 if s>0 else 0
    lift=ears[i,which]*[.68,.28,.17,.105][j]+earlag[i,which]*[.04,.16,.16,.09][j]
    lag=response['Curl'][i]
    go(n,(.095*lag[0]+.13*lift,-s*lift+.06*lag[1],.071*lag[2]+.12*s*lift),f)
   else:
    e=response[tp][i];d=(body-hd)
    rate={'Mane':.145,'Wisp':.12,'Fringe':.083,'Curl':.105}[tp]
    r=rate*([.86,1.08,1.13,.87][j]);bias=([.14,.19,.20,.15][j] if tp=='Mane' else .10 if tp=='Wisp' else 0)
    q=e*r+d*bias
    if tp in ('Mane','Wisp'):
     q[0]+=(.58 if tp=='Mane' else .18)+.08*abs(hd[2])
     q[1]-=s*.035*abs(hd[2])
    if tp=='Fringe':
     q[0]-=.14*abs(e[0]);q[1]*=.67;q[2]*=.65
    go(n,q,f)
def mainkeys():
 for f in list(range(1,F+1,3))+[F]:
  hd=headT(f);tor=chest(f);dx,dz=shift(f)
  breathe=sin(f*.072-.9)*.4+sin(f*.131)*.12
  tor=tor+[breathe,0,0];hd=hd+[.34*breathe,0,0]
  pos('pelvis',(dx,-.001,dz-.003+.0017*breathe),f)
  for j,q in enumerate([.21,.31,.30,.18]):go('spine_'+str(j),tor*q,f)
  neck=(headT(f-2)-tor)*.28
  go('neck_0',neck,f);go('head',hd-tor-neck,f)
  arms(f)
  hair_tail(f)
 for t,n in [(1,'等待'),(13,'门向 · 耳先动'),(23,'转头'),(32,'认出'),(70,'笑眼'),(109,'伸手'),(130,'落空'),(159,'撤手'),(189,'收声'),(209,'抬眼'),(245,'微笑')]:
  S.timeline_markers.new(n,frame=t)
 for o,title in [(rig,'身体  /  等待 · 伸手 · 撤回'),(ctrl,'五官  /  注视 · 笑眼 · 再确认')]:
  action=o.animation_data.action;action.name=title;action.use_fake_user=True
  for layer in action.layers:
   for strip in layer.strips:
    for bag in strip.channelbags:
     for c in bag.fcurves:
      for k in c.keyframe_points:k.interpolation='BEZIER';k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
      c.update()
 S.frame_set(1)
mainkeys()


