from rig_d import *
# Face controls are native data paths. No python handlers or external modules on file open.
def collection(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
fc=collection('02   表情  |  眼睑 · 眉 · 嘴')
hc=collection('03   面部投射参考  |  保留隐藏')
def empty(c,n):
 o=bpy.data.objects.new(n,None);c.objects.link(o);o.empty_display_type='PLAIN_AXES';o.empty_display_size=.036
 return o
ctrl=empty(fc,'00   表情控制  |  在自定义属性调节')
ctrl.empty_display_type='CIRCLE';ctrl.location=(.575,-.04,2.29);ctrl.rotation_euler.x=rad(90);ctrl.empty_display_size=.1
props={}
def prop(code,label,lo=0,hi=1,default=0):
 props[code]=label
 ctrl[label]=float(default)
 ctrl.id_properties_ui(label).update(min=float(lo),max=float(hi),default=float(default),description=label,precision=3)
prop('gx','01  视线  ·  左右',-1);prop('gy','02  视线  ·  上下',-1)
prop('shrink','03  瞳孔  ·  收缩',-.15);prop('near','04  聚焦  ·  近处',-.5)
for i,side,title in [(0,'R','十字眼'),(1,'L','玫红眼')]:
 prop('blink'+side,'0%d  闭眼  ·  '%(5+i)+title)
prop('soft','07  上睑  ·  半垂',-.26)
prop('cheer','08  下睑  ·  提起')
prop('slant','09  眼尾  ·  角度',-1)
prop('highR','10  提眉  ·  十字眼',-1)
prop('highL','11  提眉  ·  玫红眼',-1)
prop('worry','12  眉心  ·  紧蹙至委屈',-1)
prop('jaw','13  张口  ·  下颌')
prop('smile','14  嘴角  ·  失落至微笑',-1)
prop('sneer','15  嘴角  ·  左右偏移',-1)
prop('round','16  唇形  ·  收圆')
prop('wide','17  唇形  ·  拉宽')
prop('blush','18  脸颊  ·  红晕')
prop('shade','19  眉眼  ·  压暗')
def drive(dest,propname,expr,targets,ix=-1):
 f=dest.driver_add(propname,ix)if ix>=0 else dest.driver_add(propname)
 d=f.driver;d.type='SCRIPTED'
 for name,code in targets.items():
  v=d.variables.new();v.name=name;v.type='SINGLE_PROP';v.targets[0].id=ctrl;v.targets[0].data_path='["'+props[code]+'"]'
 d.expression=expr
 return d
def direct(dest,attr,code,expr='a',ix=-1):return drive(dest,attr,expr,{'a':code},ix)
def shape(o,n,arr,formula,variables):
 kb=o.shape_key_add(name=n,from_mix=False);kb.slider_min=-2;kb.slider_max=2
 kb.data.foreach_set('co',np.array(arr,dtype=np.float32).ravel())
 drive(kb,'value',formula,variables)
 return kb
# Original curved face as a non-rendering projection receiver. The bound character remains intact.
ids=islands[927];mp={i:j for j,i in enumerate(ids)}
tris=[tuple(mp[i] for i in p.vertices)for p in me.polygons if p.material_index==3]
def mesh(c,n,co,fs):
 m=bpy.data.meshes.new(n);m.from_pydata(co,[],fs);m.update()
 o=bpy.data.objects.new(n,m);c.objects.link(o)
 for p in m.polygons:p.use_smooth=True
 return o
tar=mesh(hc,'面部曲率 · 原网格采样',verts[ids].tolist(),tris)
tar.hide_render=True;tar.hide_set(True);tar.display_type='WIRE';tar.parent=rig
# Contraposed to the head, coordinates of the rest face travel with the character.
origin=empty(hc,'眼球坐标系 · 头部局部')
origin.parent=rig;origin.parent_type='BONE';origin.parent_bone='head'
bpy.context.view_layer.update()
origin.matrix_world=Matrix.Identity(4);origin.hide_set(True)
bpy.context.view_layer.update()
# original surface deformations (jaw, cheek muscles and eyelid tissue)
basis=ob.shape_key_add(name='Basis',from_mix=False)
mask=np.zeros(len(verts));mask[ids+islands[458]]=1
xx,yy,zz=verts.T
jawf=mask*np.clip((2.294-zz)/.069,0,1)**1.45*np.clip((-yy-.025)/.098,0,1)
jaw=verts.copy();jaw[:,2]-=.0128*jawf;jaw[:,1]+=.0048*jawf
shape(ob,'下颌    Jaw',jaw,'a',{'a':'jaw'})
cheek=verts.copy()
puff=mask*np.exp(-((abs(xx)-.084)/.044)**2-((zz-2.298)/.035)**2)*np.clip((-yy-.045)/.05,0,1)
cheek[:,1]-=.004*puff;cheek[:,2]+=.0027*puff
shape(ob,'颊肌    Smile',cheek,'0.48*max(0,a)+0.52*b',{'a':'smile','b':'cheer'})
# Receiver follows the identical jaw and cheek deformation before armature evaluation
tar.shape_key_add(name='Basis',from_mix=False)
shape(tar,'Jaw',jaw[ids],'a',{'a':'jaw'})
shape(tar,'Cheek',cheek[ids],'0.48*max(0,a)+0.52*b',{'a':'smile','b':'cheer'})
# shader utilities
def create_mat(name):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes.clear()
 return m
def shader(m):
 nt=m.node_tree;nodes=nt.nodes;link=nt.links.new
 def nd(typ,x,y,label=''):
  n=nodes.new('ShaderNode'+typ);n.location=(x,y);n.label=label;return n
 def inp(n,i,s):
  if type(s)in(int,float,tuple):n.inputs[i].default_value=s
  else:link(s,n.inputs[i])
 def mathn(mode,u,v,x,y):
  n=nd('Math',x,y);n.operation=mode;inp(n,0,u);inp(n,1,v);return n.outputs[0]
 def mix(f,a,b,x,y,label=''):
  n=nd('MixRGB',x,y,label);inp(n,0,f);inp(n,1,a);inp(n,2,b);return n.outputs[0]
 def value(code,x,y):
  n=nd('Value',x,y,props[code]);direct(n.outputs[0],'default_value',code);return n.outputs[0]
 return nd,link,inp,mathn,mix,value
def colorhex(x):
 return tuple(((int(x[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
def flat(n,c,f=1.0):
 m=create_mat(n);nd,li,*_=shader(m)
 col=colorhex(c);m.diffuse_color=col
 e=nd('Emission',0,0);e.inputs[0].default_value=col;e.inputs[1].default_value=f
 li(e.outputs[0],nd('OutputMaterial',260,0).inputs[0])
 return m
ink=flat('睫毛 · 墨梅','1a1221',.88);softInk=flat('眉与唇线 · 紫棕','36202e',.9)
crease=flat('眼睑褶线','633745',.88)
inner=flat('口腔 · 绛色','651c37',.84);tongue=flat('舌尖 · 胭脂','ec8192',.96)
teeth=flat('牙缘 · 暖白','fff2e8',.84)
fm=ob.data.materials[3]
tex=next(n for n in fm.node_tree.nodes if n.type=='TEX_IMAGE'and n.image.name.startswith('fs_face_png'))
atlas=tex.image
# Use the intact source map for skin, mole, blush and nose; only cover baked features inside their UV bounds.
def skin_nodes():
 nd,li,ip,fn,mix,val=shader(fm)
 targets=[l.to_socket for l in tex.outputs[0].links]
 coords=nd('TexCoord',-2770,-1350)
 sp=nd('SeparateXYZ',-2580,-1320);li(coords.outputs['UV'],sp.inputs[0])
 x,y=sp.outputs[:2]
 xc=fn('SUBTRACT',x,.5,-2380,-1210)
 u=fn('ABSOLUTE',xc,0.,-2170,-1210)
 up=fn('GREATER_THAN',y,1-1190/2048,-2150,-1440)
 nost=fn('GREATER_THAN',u,.047,-1960,-1260)
 fore=fn('GREATER_THAN',y,1-1090/2048,-2160,-1580)
 eye=fn('MINIMUM',up,fn('MAXIMUM',nost,fore,-1740,-1340),-1560,-1280)
 mo=fn('LESS_THAN',u,.109,-1960,-1780)
 my=fn('LESS_THAN',y,1-1330/2048,-1960,-1930)
 mask=fn('MAXIMUM',eye,fn('MULTIPLY',mo,my,-1740,-1860),-1310,-1490)
 tint=mix(y,colorhex('ffefeb'),colorhex('ffdbd9'),-1330,-1060)
 # Feather pigment around the original nose and cheek marks, leaving a clean skin field.
 def ellipse(z0,z1,r0,r1,yy):
  def sq(d,c,r,y):
   d=fn('SUBTRACT',d,c,-2190,y);d=fn('MULTIPLY',d,1./r,-2000,y)
   return fn('MULTIPLY',d,d,-1810,y)
  p=fn('ADD',sq(u,z0,r0,yy),sq(y,z1,r1,yy-170),-1620,yy)
  p=fn('SUBTRACT',1.,p,-1420,yy)
  return fn('MAXIMUM',fn('MINIMUM',fn('MULTIPLY',p,2.,-1230,yy),1.,-1040,yy),0.,-850,yy)
 nose=ellipse(.0,1-1156/2048,.061,.050,-3030)
 cheekmark=ellipse(.29,1-1240/2048,.066,.032,-3460)
 retain=fn('MAXIMUM',nose,cheekmark,-641,-3100)
 baseC=mix(retain,tint,tex.outputs[0],-445,-1100,'原图鼻尖和颊斑 · 无缝边界')
 def fade(a,c,w,x,y):
  d=fn('SUBTRACT',a,c,x,y);d=fn('MULTIPLY',d,1.0/w,x+182,y);return fn('MULTIPLY',d,d,x+354,y)
 dx=fade(u,.274,.145,-2280,-2280);dy=fade(y,.394,.072,-2280,-2500)
 z=fn('ADD',dx,dy,-1680,-2310);fall=fn('MAXIMUM',fn('SUBTRACT',1.,z,-1490,-2310),0.,-1300,-2310)
 bl=fn('MULTIPLY',fall,val('blush',-1260,-2490),-1100,-2260)
 blush=mix(fn('MULTIPLY',bl,.59,-925,-2210),baseC,colorhex('ff7887'),-738,-1680,'脸颊')
 w=fn('MINIMUM',fn('MAXIMUM',fn('MULTIPLY',fn('SUBTRACT',y,.385,-1200,-2760),3.1,-990,-2760),0.,-794,-2760),1.,-604,-2760)
 w=fn('MULTIPLY',val('shade',-591,-2580),w,-403,-2580)
 out=mix(fn('MULTIPLY',w,.85,-220,-2480),blush,colorhex('422343'),-10,-1840,'眉眼投影')
 for sock in targets:li(out,sock)
skin_nodes()
def eye_mat(side):
 name='十字眼' if side=='R' else '玫红眼'
 m=create_mat('原画虹膜  ·  '+name);m.diffuse_color=colorhex('fbeeea');nd,li,ip,f,mix,val=shader(m)
 co=nd('TexCoord',-2680,90,'头骨空间');co.object=origin
 sp=nd('SeparateXYZ',-2470,92);li(co.outputs['Object'],sp.inputs[0])
 s=-1 if side=='R'else 1;cx=602 if side=='R'else 1446
 scale=0.0001524;cz=2.47659
 # x and z coordinates in texels, preserving original iris shape while eyelids slide over them.
 px=f('ADD',f('MULTIPLY',sp.outputs['X'],1/scale,-2260,300),1024-cx,-2070,300)
 py=f('ADD',f('MULTIPLY',sp.outputs['Z'],-1/scale,-2250,-480),cz/scale-880,-2050,-480)
 gx=f('MULTIPLY',val('gx',-2440,600),113.,-2250,555)
 gy=f('MULTIPLY',val('gy',-2450,-730),94.,-2250,-740)
 nx=f('MULTIPLY',val('near',-2450,808),-31.*s,-2250,814)
 shift=f('ADD',gx,nx,-2050,622)
 k=f('ADD',f('MULTIPLY',val('shrink',-2020,-95),.54,-1810,-114),1.,-1620,-114)
 dx=f('MULTIPLY',f('SUBTRACT',px,shift,-1820,337),k,-1410,314)
 dy=f('MULTIPLY',f('ADD',py,gy,-1820,-462),k,-1410,-482)
 def sq(a,v,x,y):
  n=f('MULTIPLY',a,1./v,x,y);return f('MULTIPLY',n,n,x+184,y)
 dist=f('ADD',sq(dx,207.,-1190,96),sq(dy,248.,-1190,-118),-790,0)
 matte=f('LESS_THAN',dist,1.,-608,14)
 u=f('MULTIPLY',f('ADD',dx,float(cx),-1170,414),1/2048,-973,414)
 v=f('MULTIPLY',f('SUBTRACT',1168.,dy,-1170,-485),1/2048,-973,-485)
 vec=nd('CombineXYZ',-772,404);li(u,vec.inputs[0]);li(v,vec.inputs[1])
 im=nd('TexImage',-527,406,'原图虹膜 · '+name);im.image=atlas;im.interpolation='Linear';li(vec.outputs[0],im.inputs[0])
 iris=mix(matte,colorhex('f6f1f4'),im.outputs[0],-89,280)
 # Cool gradation under the lashes
 sh=f('MAXIMUM',f('MULTIPLY',py,-.0031,-801,-758),0.,-600,-753)
 k=f('ADD',.11,f('MULTIPLY',val('shade',-816,-943),.30,-600,-930),-397,-800)
 c=mix(f('MULTIPLY',sh,k,-169,-570),iris,colorhex('342136'),162,244)
 e=nd('Emission',404,260);li(c,e.inputs[0]);e.inputs[1].default_value=1.02
 li(e.outputs[0],nd('OutputMaterial',609,256).inputs[0])
 return m

# All boundaries are actual mesh contours. Reshape in the face's local XZ plane,
# project every vertex onto the original topology, then deform with the source head.
def patch(n,mat,h,v,eval2d,offset,keys):
 t,q=np.meshgrid(np.linspace(0,1,h+1),np.linspace(0,1,v+1))
 t=t.ravel();q=q.ravel()
 def solve(args):
  u,y=eval2d(t,q,args)
  return np.stack(((u-1024)*.0001524,np.zeros(len(t))-.34,2.47659-y*.0001524),1)
 co=solve({})
 faces=[]
 for i in range(v):
  for j in range(h):
   a=i*(h+1)+j;faces.append((a,a+h+1,a+h+2,a+1))
 b=mesh(fc,n,co.tolist(),faces);b.parent=rig
 b.data.materials.append(mat);b.shape_key_add(name='Basis',from_mix=False)
 for name,args,expr,variables in keys:
  cs=solve(args)
  if np.max(abs(cs-co))>1e-9:shape(b,name,cs,expr,variables)
 g=b.vertex_groups.new(name='head');g.add(list(range(len(co))),1.,'REPLACE')
 m=b.modifiers.new('贴合原脸曲面','SHRINKWRAP')
 m.wrap_method='PROJECT';m.use_project_y=True;m.use_positive_direction=True;m.use_negative_direction=False;m.target=tar;m.offset=offset
 m=b.modifiers.new('跟随头骨','ARMATURE');m.object=rig
 b.visible_shadow=False
 return b
def bez(t,a,b,c,d):
 z=1-t;return z**3*a+3*z*z*t*b+3*z*t*t*c+t**3*d
def bs2(t,*p):
 h=t*2;return np.where(h<1,bez(h,*p[:4]),bez(h-1,*p[3:]))
def xy(side,u,y):return (u if side=='R'else 2048-u),y
def eyelid(t,a):
 b=a.get('b',0);m=a.get('m',0);l=a.get('l',0);r=a.get('r',0)
 x1=bs2(t,248,242,418,607,768,856,856)
 y1=bs2(t,909,728,605,603,602,680,833)
 x2=bs2(t,248,250,377,550,773,855,856)
 y2=bs2(t,909,1114,1169,1169,1169,1103,833)
 f=np.sin(np.pi*t)
 tilt=r*(1.9*t-.91)*82
 shutx=bez(t,221,391,659,850)
 shuty=bez(t,950,1032,1017,934)
 xo=x1+(x2-x1)*m*.52
 yo=y1+(y2-y1)*m*.71+tilt
 yb=y2-l*(142*f+18)-l*12*f+tilt
 yo+=l*(-18-8*f)
 lift=-l*174*f
 return (xo*(1-b)+shutx*b,yo*(1-b)+(shuty+lift+tilt)*b,x2*(1-b)+shutx*b,yb*(1-b)+(shuty+lift+tilt)*b)
def shapevar(code,label,par,expr='a'):return (label,{par:1},expr,{'a':code})
for side in ['R','L']:
 bn='blink'+side
 name='十字' if side=='R'else '玫红'
 # Corrections at the fully closed shape keep both edges together at any smile amount.
 def lid_expr(kind):
  def evaluate(t,q,a):
   x,y,lx,ly=eyelid(t,a)
   b=a.get('b',0);sm=a.get('l',0)
   if kind=='eye':return xy(side,x+(lx-x)*q,y+(ly-y)*q)
   if kind=='corner':
    xx,yy,x2,y2=eyelid(t*.334,a)
    _,_,ax,ay=eyelid(t*.334-.0001,a);_,_,bx,by=eyelid(t*.334+.0001,a)
    dx=bx-ax;dy=by-ay
    length=np.hypot(dx,dy)+1e-9
    width=(1-t**1.55)**1.26*50*(q-.084)*(1-b)
    return xy(side,x2-dy/length*width,y2+dx/length*width)
   if kind in ['upper','lower','crease']:
    x0,y0,xb0,yb0=eyelid(t-.0001,a);x1,y1,xb1,yb1=eyelid(t+.0001,a)
    if kind=='upper':
     dx=x1-x0;dy=y1-y0
     r=np.hypot(dx,dy)+1e-9
     width=(np.sin(t*np.pi)**.51*34+47*(1-t)**3+3)*(1-np.clip((t-.77)/.23,0,1))*(1-.78*np.clip((t-.80)/.19,0,1))
     width=width*(1-b)+b*(np.sin(t*np.pi)**.52*31+8*(1-t)+1)
     disp=width*(q-.085-b*.31)
     return xy(side,x+dy/r*disp,y-dx/r*disp)
    if kind=='lower':
     strength=np.sin(np.clip(t*1.71-.32,0,1)*np.pi)**.62
     return xy(side,lx,ly+(q-.19)*(7+9*t)*strength*(1-b))
   raise ValueError()
  return evaluate
 def glint(t,q,a):
  b=a.get('b',0);r=a.get('r',0)
  tt=.405+.30*t;x,y,x2,y2=eyelid(tt,a)
  f=np.sin(np.pi*t)**.7
  return xy(side,x+b*28,y-(1-b)*(65+10*f)-b*(46+18*f)-q*f*(10-5*b))
 def brow(t,q,a):
  h=a.get('h',0);w=a.get('w',0);x=230+553*t
  y=bez(t,393,250,163,214)-124*h+116+w*(126-300*t)-24*w*np.sin(t*np.pi)
  width=np.sin(np.pi*t)**.47*(11+11*t)
  return xy(side,x,y+(q-.5)*width)
 def lashes(i):
  def fn(t,q,a):
   tt=.06+i*.112;b=a.get('b',0)
   x,y,_,_=eyelid(tt,a)
   x=x-(101-i*26)*t-15*(1-t)+b*8*t
   y=y+(q-.46)*56*(1-t)**1.29-(56+i*10)*t*t-14*b
   return xy(side,x,y)
  return fn
 keys=[shapevar(bn,'合眼','b'),('半垂',{'m':1},'a*(1-b)',{'a':'soft','b':bn}),shapevar('slant','眼尾','r'),('提下睑',{'l':1},'a*(1-b)',{'a':'cheer','b':bn})]
 # A corrective SmileClosed key relative to closed only.
 def addkeys(ev):
  def f(t,q,a):
   if 'correct'not in a:return ev(t,q,a)
   x,y=ev(t,q,{});xx,yy=ev(t,q,{'l':1,'b':1});xb,yb=ev(t,q,{'b':1})
   return x+xx-xb,y+yy-yb
  return f
 keys.append(('笑眼修正',{'correct':1},'a*b',{'a':'cheer','b':bn}))
 patch(name+'  •  眼裂与虹膜',eye_mat(side),64,28,addkeys(lid_expr('eye')),.00088,keys)
 patch(name+'  •  上睑',ink,74,5,addkeys(lid_expr('upper')),.00139,keys)
 patch(name+'  •  外眼角',ink,30,5,addkeys(lid_expr('corner')),.00132,keys)
 patch(name+'  •  下睑',softInk,66,3,addkeys(lid_expr('lower')),.00119,keys)
 patch(name+'  •  眼皮褶线',crease,40,2,addkeys(glint),.00120,keys)
 for j in range(2):patch(name+'  •  外睫 '+str(j+1),ink,18,3,addkeys(lashes(j)),.00146+j*.00009,keys)
 patch(name+'  •  眉',softInk,46,3,brow,.00113,[shapevar('high'+side,'抬眉','h'),shapevar('worry','眉心','w')])
 # Expose rotation on the preexisting orbital joints as well as anchored iris coordinates.
 globe=rig.pose.bones['eye_0_'+side];globe.rotation_mode='XYZ'
 direct(globe,'rotation_euler','gy','a*0.27',0)
 drive(globe,'rotation_euler','a*0.35'+(' + 'if side=='R'else ' - ')+'0.086*b',{'a':'gx','b':'near'},2)
# A graphic mouth following the original Cheers A and Standby palette.
# The upper line flattens as the lower lip releases. No teeth or tongue stripe.
def mouth(kind):
 def ev(t,q,a):
  j=a.get('j',0);s=a.get('s',0);r=a.get('r',0);u=a.get('u',0);w=a.get('w',0)
  tx=2*t-1;arch=tx*tx
  x=1024+tx*(137-63*r+26*w+14*s)+u*7
  ht=np.maximum(1-arch,0.)**.66
  mid=1411.-23*arch+s*(2-39*arch)-u*tx*16+9*r*arch
  up=mid-48*j*ht
  low=mid+j*(75*ht+20*ht**2)
  if kind=='open':return x,up+(low-up)*q
  width=(4.2+10*np.abs(tx)**1.5+3.2*s*(1.-arch))*np.clip((1-np.abs(tx))/.12,0,1)**.5
  if kind=='upper':return x,up+(.16-q)*(width+j*3.1*ht)
  return x,low+(q-.16)*(width*.48+j*3.4*ht)
 return ev
mouthkeys=[shapevar('jaw','张口','j'),shapevar('smile','嘴角','s'),shapevar('sneer','单侧笑','u'),shapevar('round','收圆','r'),shapevar('wide','展唇','w')]
for k,m,n,z in [('open',softInk,'口腔',.00099),('upper',softInk,'上唇',.00175),('lower',softInk,'下唇',.00159)]:
 patch('唇  •  '+n,m,60,12 if k=='open' else 4,mouth(k),z,mouthkeys)
def adjust(**kwargs):
 for key,val in kwargs.items():ctrl[props[key]]=float(val)
 ctrl.update_tag()
 bpy.context.view_layer.update()
adjust()

