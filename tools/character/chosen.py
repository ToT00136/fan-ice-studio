from outlines import *
class G:
 def __init__(self,m):
  self.m=m;self.tree=m.node_tree;self.nodes=self.tree.nodes;self.link=self.tree.links.new;self.created=[];self.old=[n for n in self.nodes]
  self.ch=None;self.screen=None;self._norm=None
 def n(self,kind,label=''):
  n=self.nodes.new('ShaderNode'+kind);self.created.append(n)
  if label:n.label=label
  return n
 def input(self,node,k,arg):
  if isinstance(arg,str):node.inputs[k].default_value=col(arg)
  elif isinstance(arg,(float,int,tuple)):node.inputs[k].default_value=arg
  else:self.link(arg,node.inputs[k])
 def op(self,mode,a,b=0.,c=None,tag=''):
  n=self.n('Math',tag);n.operation=mode;self.input(n,0,a);self.input(n,1,b)
  if c is not None:self.input(n,2,c)
  return n.outputs[0]
 def add(self,a,b):return self.op('ADD',a,b)
 def sub(self,a,b):return self.op('SUBTRACT',a,b)
 def mul(self,a,b):return self.op('MULTIPLY',a,b)
 def mad(self,a,b,c):return self.op('MULTIPLY_ADD',a,b,c)
 def low(self,a,b):return self.op('MINIMUM',a,b)
 def high(self,a,b):return self.op('MAXIMUM',a,b)
 def abs(self,a):return self.op('ABSOLUTE',a)
 def sq(self,a):return self.mul(a,a)
 def greater(self,a,b):return self.op('GREATER_THAN',a,b)
 def under(self,a,b):return self.op('LESS_THAN',a,b)
 def sin(self,a):return self.op('SINE',a)
 def mix(self,k,a,b,tag='',mode='MIX'):
  n=self.n('MixRGB',tag);n.blend_type=mode
  self.input(n,0,k);self.input(n,1,a);self.input(n,2,b)
  return n.outputs[0]
 def tint(self,a,tint,k=1.,label=''):return self.mix(k,a,tint,label,'MULTIPLY')
 def step(self,value,lo,hi,tag=''):
  n=self.n('MapRange',tag);n.clamp=True;n.interpolation_type='SMOOTHSTEP'
  for i,v in enumerate([value,lo,hi,0.,1.]):self.input(n,i,v)
  return n.outputs[0]
 def split(self,x):
  n=self.n('SeparateXYZ');self.input(n,0,x);return list(n.outputs[:3])
 def attr(self):
  if not self.ch:
   n=self.n('Attribute','随骨骼移动的原画坐标');n.attribute_name='RestPaint';self.ch=self.split(n.outputs['Vector'])
  return self.ch
 def tex(self):
  n=read(self.m,'BSDF_PRINCIPLED')
  return n.inputs['Base Color'].links[0].from_socket
 def dot(self,a,b,tag=''):
  n=self.n('VectorMath',tag);n.operation='DOT_PRODUCT';self.input(n,0,a);self.input(n,1,b)
  return n.outputs['Value']
 def geo(self):
  if self._norm is None:self._norm=self.n('NewGeometry')
  return self._norm
 def light(self,vec):
  return self.dot(self.geo().outputs['Normal'],tuple(V(vec).normalized()),'主光方向')
 def edge(self):
  return self.abs(self.dot(self.geo().outputs['Normal'],self.geo().outputs['Incoming'],'轮廓角'))
 def dots(self,amount=1.49):
  return 0.
 def ramp(self,s,pairs,tag=''):
  n=self.n('ValToRGB',tag);r=n.color_ramp;r.interpolation='LINEAR'
  r.elements[0].position=pairs[0][0];r.elements[0].color=col(pairs[0][1]);r.elements[1].position=pairs[-1][0];r.elements[1].color=col(pairs[-1][1])
  for p,c in pairs[1:-1]:r.elements.new(p).color=col(c)
  self.input(n,0,s);return n.outputs[0]
 def finish(self,c):
  out=read(self.m,'OUTPUT_MATERIAL');existing=out.inputs['Surface'].links[0].from_socket
  em=self.n('Emission','原画固有色');self.input(em,0,c);em.inputs[1].default_value=1
  mx=self.n('MixShader','摄像机与间接光分开');self.input(mx,0,self.n('LightPath').outputs['Is Camera Ray']);self.input(mx,1,existing);self.input(mx,2,em.outputs[0])
  self.link(em.outputs[0],out.inputs['Surface']);self.nodes.remove(mx);self.layout(em)
 def layout(self,last):
  # Arrange color construction to the right of original shaders; preserve source nodes and drivers.
  depth={}
  def walk(n,k):
   if n in depth and depth[n]>=k or n not in self.created:return
   depth[n]=k
   for socket in n.inputs:
    if socket.is_linked:walk(socket.links[0].from_node,k+1)
  walk(last,0);groups=defaultdict(list)
  for nd,k in depth.items():groups[k].append(nd)
  for k,ns in groups.items():
   top=sum(195 if n.type in ('MATH','MIX_RGB') else 320 for n in ns)/2
   for n in ns:
    n.location=(1560+(max(groups)-k)*238,top);n.width=194
    top-=210 if n.type in ('MATH','MIX_RGB') else 375
  read(self.m,'OUTPUT_MATERIAL').location=(last.location.x+312,0)
def head():
 g=G(mats[3]);nx=g.nodes
 # Keep the original skin detail plus blush drivers, but take facial shadow out of the physical light calculation.
 blush=next(n for n in nx if n.label=='脸颊').outputs[0]
 shade=next(n for n in nx if n.type=='VALUE'and n.label.startswith('19')).outputs[0]
 val=next(n for n in nx if n.type=='VALUE'and n.label.startswith('18')).outputs[0]
 u,v,_=g.split(g.n('TexCoord').outputs['UV']);x=g.sub(u,.5);a=g.abs(x)
 # Graphic planes across the temples. The nose bridge never casts a muddy wedge.
 base=g.tint(blush,'fdbfc1',.77,'瓷粉肤色')
 side=g.step(g.add(a,g.add(g.mul(x,.12),g.mul(g.abs(g.sub(v,.445)),.18))),.365,.375)
 edge=g.step(g.add(a,g.mul(g.abs(g.sub(v,.44)),.21)),.408,.416)
 base=g.tint(base,'eb899b',g.mul(side,.85),'颧骨边缘')
 base=g.tint(base,'aa4b77',g.mul(edge,.52))
 rim=g.step(g.add(v,g.mad(a,.3,0.)),.773,.781)
 base=g.tint(base,'d57487',rim,'刘海硬边投影')
 # localized warm pen marks sit within blush
 h=g.mad(g.sub(a,.265),9.8,0);k=g.mad(g.sub(v,.391),28.,0)
 h=g.add(h,g.mul(k,-.21))
 hatch=g.step(g.sin(g.mul(h,19.)),.72,.88)
 bound=g.step(g.add(g.sq(h),g.sq(k)),1.14,.64)
 base=g.mix(g.mul(g.mul(bound,hatch),g.mad(val,.37,.095)),base,'d54763','颊线')
 # color screen beneath the fringe, stronger only for the final held gaze
 xy=g.add(v,g.mad(g.sq(a),.24,-.018))
 # Small cast marks at the bottom of the fringe, driven by the same brow shadow.
 notch=g.step(g.abs(g.sub(x,.092)),.087,.007)
 xy=g.add(xy,g.mul(notch,.031));xy=g.add(xy,g.mul(.015,g.sin(g.mul(x,18.))))
 horizon=g.mad(shade,-.193,.753)
 delta=g.sub(xy,horizon)
 shadow=g.mul(g.step(delta,-.009,.011),g.mad(shade,.25,.165))
 base=g.mix(shadow,base,'582249','压眼线')
 veil=g.mul(shade,g.step(delta,-.087,.25))
 base=g.tint(base,'612545',g.mul(veil,.61),'克制压暗')
 screen=g.mul(g.step(delta,-.095,.036),g.mad(shade,.48,.089))
 base=g.mix(g.mul(screen,g.dots(1.27)),base,'451637','局部网点')
 cheek=g.step(g.add(g.sq(g.mul(g.sub(a,.287),7.55)),g.sq(g.mul(g.sub(v,.407),18.9))),1.2,.44)
 base=g.mix(g.mul(cheek,g.mul(g.dots(1.53),g.mad(val,.224,.021))),base,'a72241','红晕网')
 # reflected rim on the lower cheek, clipped to the jaw line
 jawedge=g.mul(g.step(v,.349,.222),g.step(g.edge(),.41,.318))
 base=g.mix(g.mul(jawedge,.0),base,'ffe8de','下颌留白')
 g.finish(base)
 from approved_eyes import newiris
 newiris(G)
 for m in bpy.data.materials:
  for key,p in [('睫毛 ·','140b1b'),('眉与唇线','361026'),('眼睑褶','7e3952')]:
   if m.name.startswith(key):
    n=read(m,'EMISSION');n.inputs[0].default_value=col(p);n.inputs[1].default_value=1.

def hair(m):
 g=G(m);orig=g.tex();r,v,b=g.split(orig)
 x,y,z=g.attr();a=g.abs(x)
 # Shape the lighting over groups of locks, not over the tiny facets.
 L=g.light((-.46,-.745,.49));facing=g.edge()
 front=g.step(y,.17,.005)
 L=g.add(g.mul(L,.685),g.mad(front,.25,.025))
 L=g.mad(g.sub(v,.53),.60,L)
 # three pigments on hair, two silk edge values
 shadow=g.step(L,.30,.26)
 lit=g.step(L,.709,.748)
 base=g.tint(orig,'ff9eaa',.89,'曙红底色')
 base=g.mix(.32,base,'d76488')
 base=g.mix(shadow,base,g.tint(base,'b25a86',.95),'背光玫瑰')
 base=g.mix(lit,base,g.mix(.40,base,'ffdfda'),'大亮面')
 occl=g.step(L,-.125,-.174)
 base=g.tint(base,'9c608d',g.mul(occl,.86),'下层发影')
 # Maintain the white lock, the black ear patch and the rose-painted undersides.
 base=g.mix(g.step(v,.744,.825),base,g.tint(orig,'ffe7f3',g.mad(shadow,.49,.32)))
 base=g.mix(g.step(r,.385,.082),base,'231022')
 rose=g.step(v,.362,.244)
 base=g.mix(g.mul(rose,g.step(r,.24,.7)),base,g.tint(orig,'dc90ce',.86))
 # drawn crescent: staggered fins and pinpricks in the rest coordinates of the head
 wiggle=g.add(g.mul(g.sin(g.mul(x,244.)),.002),g.mul(g.sin(g.mul(x,123.)),.0024))
 arc=g.add(g.add(z,g.mul(g.sq(x),2.6)),g.add(wiggle,g.mul(x,-.057)))
 shape=g.step(g.abs(g.sub(arc,2.493)),.0132,.011)
 bits=g.add(g.sin(g.mul(x,181.)),g.mad(g.sin(g.mul(x,379.)),.55,0.))
 edge=g.mul(g.step(bits,-.86,-.57),g.step(L,.413,.44))
 edge=g.mul(edge,g.step(y,.032,-.005))
 edge=g.mul(edge,g.step(a,.182,.138))
 high=g.mul(edge,shape)
 skirt=g.mul(g.step(g.abs(g.sub(arc,2.469)),.003,.0012),g.step(bits,.42,.75))
 high=g.high(high,g.mul(edge,skirt))
 # Thin broken nib catches and engraved tips in the white band
 fine=g.mul(g.step(g.abs(g.sub(arc,2.522)),.0028,.00135),g.step(bits,-.05,.58))
 high=g.high(high,g.mul(fine,edge))
 base=g.mix(g.mul(high,.88),base,'fff1df','碎月留白')
 back=g.mul(g.mul(g.step(z,2.13,1.93),g.step(y,.04,.105)),g.step(L,.048,.086))
 base=g.mix(g.mul(g.mul(back,g.step(v,.48,.6)),.84),base,'ffd0d9','后发留白')
 # a narrow ink-screen gradient in the shade
 hatch=g.mul(g.mul(g.dots(1.39),g.step(L,.51,.17)),.36)
 base=g.mix(hatch,base,'631b47','发尾网点')
 # warm reflected red on the opposite cheek, pale icy reflected edge on the left
 side=g.light((.94,-.1,.32))
 c=g.mix(g.step(side,-.2,.4),'e1cafa','ff6b89')
 rim=g.mul(g.step(facing,.195,.09),g.step(g.abs(side),.60,.68))
 rim=g.mul(rim,g.step(y,-.135,.001))
 base=g.mix(g.mul(rim,.77),base,c,'一线轮廓光')
 # tapered nib strokes through the inside of shadow masses, locked to original hair coordinates
 line=g.step(g.sin(g.mad(x,500.,g.add(g.mul(z,253.),g.mul(y,213.)))),.84,.965)
 field=g.mul(g.step(z,2.40,2.27),g.step(L,.33,.025))
 field=g.mul(field,g.step(y,-.019,.105))
 base=g.mix(g.mul(g.mul(field,line),.38),base,'641839','细排线')
 # Ink wash darkens more on the shadow side as she withdraws her hand.
 fade=g.n('Value','取自表情控制 · 眉眼压暗')
 dr=fade.outputs[0].driver_add('default_value').driver;dr.type='SCRIPTED';var=dr.variables.new();var.name='keyshade';var.type='SINGLE_PROP'
 var.targets[0].id=face;var.targets[0].data_path='["'+next(k for k in face.keys()if k.startswith('19'))+'"]';dr.expression='keyshade'
 split=g.step(g.add(g.mul(y,1.12),g.mul(x,.506)),-.149,.173)
 base=g.tint(base,'b1579c',g.mul(.41,g.mul(fade.outputs[0],split)),'背光墨色')
 g.finish(base)
def fabric(m):
 g=G(m);r=g.tex();cr,cg,cb=g.split(r)
 nl=g.light((-.52,-.68,.51));edge=g.edge()
 x,y,z=g.attr()
 # Separate pale blouse, neck and dark skirt with the original painted weave.
 day=g.step(nl,.34,.394);half=g.step(nl,-.171,-.090)
 white=g.step(cg,.219,.446)
 base=g.tint(r,'817094',.88)
 base=g.tint(base,'562062',g.mul(.875,g.sub(1.,half)))
 base=g.tint(base,'753979',g.mul(g.sub(1.,day),.76))
 base=g.mix(g.mul(g.step(nl,.868,.896),.245),base,'524677','绸缎折光')
 pale=g.tint(r,'fff2ed')
 pale=g.tint(pale,'b594b6',g.sub(1.,day),'米白与丁香灰')
 pale=g.tint(pale,'93597d',g.sub(1.,half))
 pale=g.mix(g.mul(.22,day),pale,'fff1e1')
 # pre-painted shadow under the fringe and chin
 neck=g.mul(g.step(z,2.153,2.179),g.step(z,2.29,2.23))
 neck=g.mul(neck,g.step(g.abs(x),.081,.046))
 pale=g.mix(neck,pale,'bf6979','下颌投影')
 base=g.mix(white,base,pale)
 # avoid erasing the crosses, cuffs or embroidered details
 top=g.step(cg,.74,.85)
 base=g.mix(g.mul(top,.64),base,r)
 side=g.light((1.,-.11,.13));edgeCol=g.mix(g.step(side,-.04,.2),'9e91d1','d64f70')
 rim=g.mul(g.step(edge,.163,.102),g.step(g.abs(side),.7,.78))
 base=g.mix(g.mul(rim,.77),base,edgeCol,'酒红反光')
 base=g.mix(g.mul(g.mul(g.dots(1.30),g.sub(1.,day)),.425),base,'24132f','阴面印刷')
 g.finish(base)
def hands(m):
 g=G(m);r=g.tex();a,b,c=g.split(r)
 lit=g.light((-.55,-.62,.545));daily=g.step(lit,.257,.315)
 base=g.mix(daily,'afa0bb','ede3eb','掌心与指背')
 base=g.mix(g.step(lit,-.24,-.32),base,'836383')
 base=g.mix(g.step(lit,.84,.882),base,'fff3ee')
 base=g.mix(g.step(g.sub(a,b),.097,.24),base,'ba1748','红指甲')
 base=g.mix(g.step(a,.28,.047),base,'22101e')
 base=g.mix(g.mul(g.mul(g.dots(1.41),g.sub(1.,daily)),.36),base,'3c1a3a')
 g.finish(base)
def bell(m):
 g=G(m);a=g.light((-.53,-.623,.13));k=g.edge()
 base=g.ramp(g.mad(a,.5,.5),[(0.,'6d334e'),(.405,'8c525b'),(.413,'cd8053'),(.731,'d18a62'),(.744,'ffdb8c'),(.850,'ffeaa6'),(.858,'b96c48'),(.937,'c07555'),(.951,'ffd8aa'),(1.,'fff2ca')],'金属窄反射')
 base=g.mix(g.step(k,.21,.185),base,'ffe1aa')
 g.finish(base)
