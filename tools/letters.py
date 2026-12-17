from math import sin,cos,pi,exp,radians
from PIL import ImageFont
import numpy as np,moderngl as gl
from pathlib import Path
# time in/out, copy, x y in percent, type size on a 1080-line film, face, inks, angle, arrangement, tracking
typeplan=[]
def x(s,e,txt,X,Y,pt=66,face='song',col='w',a=0,m='flow',tr=.12):
 typeplan.append((s,e,txt,X*.01,Y*.01,pt,face,col,a,m,tr))
for begin,num in [(0,'10001'),(225.36,'10002')]:
 x(begin+.08,begin+3.88,'第',22.85,69.5,90,'thin','gold',-4,'foil')
 x(begin+.17,begin+3.88,num,41.45,67,194,'bod','cream',-3,'foil',.01)
 x(begin+.39,begin+3.88,'次约会',68.3,66.8,123,'song','w',-5,'foil',.095)
 x(begin+.71,begin+3.79,'C A L L    O U T    M Y    N A M E',50,80.1,41,'gar','cream',0,'foil',.03)
 x(begin+.85,begin+3.69,'THE  WEEKND',49.9,85.5,27,'gar','gold',0,'foil',.14)
x(4.31,6.55,'万魔殿',77,50,54,'thin','cream',0,'vertical',.21)
x(6.9,9.37,'仅留一席',50,69.5,74,'song','cream',0,'foil',.49)
x(10.17,13.68,'回来了',18.4,40.5,96,'kai','w',-5,'vertical')
x(11.43,14.39,'啊',12.9,64.1,71,'kai','gold',-6,'vertical')
x(15.45,18.72,'老样子',83.66,32.3,89,'thin','w',4,'vertical')
x(16.52,19.66,'？',79.4,57.,122,'kai','ruby',8,'flow')
x(20.06,21.56,'FOR    YOU',24.2,53,46,'italic','gold',-12,'foil')
x(22.24,25.05,'我记得',84,37,80,'kai','w',4,'vertical')
x(22.98,25.33,'你的口味。',74.,56.,50,'thin','cream',4,'vertical')
x(26.03,28.26,'干杯',50,37.,79,'thin','cream',-4,'arc',.36)
x(29.00,31.00,'那以后',50,48,79,'kai','cream',0,'arc',.22)
x(31.39,33.66,'每一天',49,75.5,83,'song','w',-6,'arc',.26)
x(34.04,37.25,'我都在',81.4,38.8,94,'kai','w',5,'vertical')
x(35.06,37.52,'等你。',75,59,70,'thin','cream',6,'vertical')
x(37.99,39.91,'梵·醺儿',28.3,75,77,'song','cream',-6,'foil',.095)
x(40.71,43.98,'你说',17.2,36.,79,'thin','w',-8,'vertical')
x(41.81,44.97,'明天见',81.7,57.,107,'kai','cream',6,'vertical')
x(47.43,49.75,'月海来信',25.1,72.7,82,'song','ice',-4,'game',.09)
x(47.61,49.73,'开始新游戏',83,80,47,'thin','w',0,'game')
x(50.61,53.83,'你在看',17.5,33.,70,'thin','w',-5,'vertical')
x(51.97,53.86,'谁',14.9,65,156,'kai','ruby',-11,'snap')
x(54.10,57.86,'叫',14.7,29.8,180,'song','cream',-9,'snap')
x(54.66,57.85,'我的',18.4,57.2,85,'thin','w',-7,'vertical')
x(55.42,57.96,'名字',83.8,54.4,151,'kai','pink',7,'vertical')
x(55.66,57.81,'NAME',92.3,49.5,31,'gar','cream',90,'flow',.22)
x(58.26,61.34,'轻一点',13.1,53,71,'thin','w',-4,'vertical')
x(62.59,65.43,'继续约会',28.16,72.1,58,'song','cream',0,'ui')
x(62.59,65.43,'月海来信',71.84,72.1,58,'song','ice',0,'ui')
x(65.76,68.22,'初次见面。',24,79,72,'thin','ice',-3,'game')
x(69.01,72.61,'再陪我',80.3,32,84,'kai','w',4,'vertical')
x(70.94,73.96,'一会儿。',73.75,57,65,'thin','ice',3,'vertical')
x(74.36,76.84,'就一会儿',50,77.5,75,'thin','cream',0,'arc',.31)
x(77.05,79.78,'一会儿',77,48,68,'thin','ice',0,'vertical')
x(80.28,82.74,'等等',78,31,103,'song','w',9,'flow')
x(81.11,84.86,'我',84,58,171,'kai','pink',7,'snap')
x(85.21,87.63,'下次吧。',51.4,73.9,68,'thin','ice',0,'ui')
x(88.,90.03,'继续游戏',71.5,78.33,63,'song','ice',0,'game')
x(93.46,95.96,'我先走了。',48.4,57.4,67,'thin','ice',0,'flow',.24)
x(97.35,99.39,'好啊。',51.6,50,80,'thin','w',0,'hush',.37)
x(100.05,103.77,'没',15.4,31.7,114,'song','cream',-7,'snap')
x(101.24,103.8,'关',82.6,46,132,'song','pink',6,'snap')
x(102.37,103.82,'系',79.4,66,164,'song','ruby',-5,'snap')
x(104.08,105.89,'骗你的',47.72,55.3,167,'kai','ruby',-9,'tear',.17)
x(106.33,108.99,'这颗心',83.,46.,85,'kai','wine',6,'vertical')
x(123.14,126.08,'这一次',79.,48.,101,'kai','w',4,'vertical')
x(126.52,128.16,'我来选',73,63,97,'song','cream',-9,'flow',.14)
x(128.93,132.92,'给我',84.5,35,106,'kai','w',7,'vertical')
x(130.75,133.04,'过来。',13.1,57,95,'song','pink',-5,'vertical')
x(133.85,137.11,'只看',15.3,42,82,'thin','cream',-6,'vertical')
x(135.18,138.29,'我',87.8,55.4,205,'kai','cream',7,'snap')
x(138.69,140.2,'别看她',51.,57.6,164,'song','w',-9,'tear')
x(140.52,143.91,'叫',14.7,36,172,'song','w',-12,'snap')
x(141.67,144.19,'我的',17.9,62.1,87,'thin','cream',-9,'vertical')
x(142.30,144.23,'名字',83.7,51.4,152,'song','cream',7,'vertical')
x(144.74,146.94,'再说',16,26,107,'kai','cream',-8,'snap')
x(145.27,146.94,'一遍',81,70,124,'kai','cream',11,'snap')
x(147.35,150.18,'再',8.1,27.6,120,'song','cream',-8,'snap')
x(148.16,150.14,'一遍',90.9,61,95,'kai','pink',5,'vertical')
for pos in [28.16,71.84]:
 x(150.61,153.04,'留下',pos,73.9,75,'song','cream' if pos<50 else 'pink',0,'ui',.29)
x(153.43,156.93,'这次',81,30.4,82,'thin','w',9,'flow')
x(154.88,157.69,'你选。',81,59,121,'kai','ruby',8,'vertical')
x(156.11,157.58,'选',16,40,144,'song','cream',-7,'tear')
x(158.01,159.31,'离线',50,50,77,'thin','ice',0,'game',.27)
x(161.65,163.08,'你看。',14,57.3,89,'kai','w',-7,'flow')
x(163.59,165.92,'你还在',83,43.,78,'thin','w',4,'vertical')
x(166.11,168.54,'怎么',54,47,75,'thin','ice',0,'flow')
x(166.87,168.45,'不说话？',67.1,66.,87,'song','w',0,'flow',.11)
x(169.30,171.23,'……',16.,52.,61,'thin','ice',0,'hush')
x(172.15,175.41,'钥匙',15.8,40,94,'kai','cream',-7,'vertical')
x(173.62,176.57,'还给你。',21.4,64,56,'thin','w',-5,'vertical')
x(181.,183.31,'走吧。',50,54,78,'thin','w',0,'hush',.27)
x(184.17,187.71,'明天',16,38.1,81,'kai','w',-6,'vertical')
x(185.87,188.61,'见。',14.6,65.4,79,'kai','ice',-3,'vertical')
x(194.,197.29,'一位',50.,52.8,71,'thin','ice',0,'foil',.53)
x(200.05,203.94,'还是',18,41.3,69,'thin','w',-4,'vertical')
x(201.43,203.94,'老样子。',12.81,61,58,'thin','ice',-4,'vertical')
x(206.94,209.12,'明天',76.4,41.,77,'kai','wine',7,'paper')
x(207.42,209.2,'他会来的。',77.8,55.41,54,'kai','wine',7,'paper')
x(210.26,213.08,'对吧。',84,57,76,'kai','wine',2,'vertical')
x(214.17,216.91,'C A L L',79.66,36.,51,'gar','cream',-3,'flow')
x(214.78,217.06,'OUT  MY',78.96,49.,48,'gar','cream',-3,'flow')
x(215.23,217.27,'NAME',78.7,61.7,95,'italic','w',-3,'flow')
x(218.02,220.97,'明天见',50,71.1,75,'kai','cream',0,'arc',.27)
x(221.68,225.08,'仅留一席',50,69.5,74,'song','cream',0,'foil',.49)

VS="""#version 430
uniform vec2 where,dim;
uniform float angle, skew;
out vec2 at;
void main(){
 at=vec2(gl_VertexID&1,gl_VertexID>>1);
 vec2 p=(at-.5)*dim;
 p.x+=p.y*skew;
 vec2 v=vec2(p.x*cos(angle)-p.y*sin(angle),p.y*cos(angle)+p.x*sin(angle));
 gl_Position=vec4((where+v/vec2(1920.,1080.))*2.-1.,0.,1.);
}
"""
FS="""#version 430
in vec2 at;out vec4 frag;
uniform sampler2D tex;
uniform vec3 paint;
uniform float alpha,glint,press,shadow;
void main(){
 vec2 p=vec2(1.)/textureSize(tex,0);
 float a=texture(tex,at).r;
 float s=texture(tex,at-vec2(3.,4.)*p).r;
 float q=texture(tex,at-vec2(6.,9.)*p).r;
 float ed=max(max(texture(tex,at-p*3.).r,texture(tex,at+p*3.).r),max(texture(tex,at+vec2(3.,-3.)*p).r,texture(tex,at+vec2(-3.,3.)*p).r));
 vec3 color=paint*(1.019-.12*at.y);
 color+=press*(.242*exp(-18.*abs(glint-at.x-.25*at.y))+.087*max(.0,a-s));
 vec3 bg=mix(vec3(.044,.008,.057),vec3(.55,.041,.132),press*q*.894);
 frag=vec4(mix(bg,color,smoothstep(.020,.64,a)),alpha*max(smoothstep(.025,.73,a),shadow*max(ed*.957,max(.72*q,.92*s))));
}"""
fonts={'thin':'STZHONGS.TTF','song':'Source Han Serif SC Heavy (TrueType).ttf','gar':'GARA.TTF','bod':'BOD_I.TTF','italic':'BOD_BI.TTF','kai':'STXINGKA.TTF'}
inks={'cream':'ffe2ad','w':'fff0e7','ruby':'ff3659','pink':'ff99a5','wine':'701837','ice':'abe7ff','gold':'eeb174'}
def clamp(x):return min(1,max(0,x))
def cubic(x):return x*x*(3.-2.*x)
class Type:
 def __init__(self,ctx):
  self.c=ctx;self.p=ctx.program(vertex_shader=VS,fragment_shader=FS);self.p['tex']=4;self.v=ctx.vertex_array(self.p,[])
  self.f={k:ImageFont.truetype('C:/Windows/Fonts/'+v,202) for k,v in fonts.items()}
  self.pool={}
 def glyph(self,ch,ff):
  if (ch,ff) in self.pool:return self.pool[ch,ff]
  if ch in '？。·' and ff=='song':ff='thin'
  font=self.f[ff];box=font.getbbox(ch);w=font.getlength(ch)
  if ch in (' ','　'):return (None,w/202.,0.,0.,0.)
  a=font.getmask(ch,mode='L')
  b=np.pad(np.asarray(a,dtype=np.uint8).reshape(a.size[::-1]),14)
  tx=self.c.texture(b.shape[::-1],1,b.tobytes());tx.build_mipmaps();tx.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR)
  self.pool[ch,ff]=o=(tx,w/202.,b.shape[1]/202.,b.shape[0]/202.,(box[0]+box[2]-w)/404.)
  return o
 def paint(self,t):
  self.c.enable(gl.BLEND);self.c.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
  for a,b,txt,x,y,size,face,col,ang,m,tr in typeplan:
   if t<a or t>b:continue
   if m not in ['foil','ui','tear','snap','paper']:size*=1.14
   p=self.p;glyph=[self.glyph(ch,face) for ch in txt]
   vert=m=='vertical';L=len(glyph);width=sum(g[1] for g in glyph)+(L-1)*tr if not vert else L+(L-1)*tr
   off=-width*.5;age=t-a;ending=cubic(clamp((b-t)/.236));time=age/(b-a)
   p['press']=1. if m in ['snap','tear','foil','arc'] or face=='song' else .25
   p['shadow']=.23 if col=='wine' else .992
   p['paint']=tuple(int(v)/255 for v in bytes.fromhex(inks[col]))
   p['skew']=-.18 if m=='foil' else .016
   for j,(tx,w,ww,hh,orig)in enumerate(glyph):
    adv=1. if vert else w
    center=(off+adv*.5);off+=adv+tr
    if tx is None:continue
    tx.use(4)
    wait=.0 if m in ('ui','hush','tear') else j*min(.102,(b-a)*.189/L)
    u=clamp((age-wait)/(.259 if m in ('snap','tear','game','ui') else .451));alpha=ending*cubic(clamp(1.77*u))
    if alpha<=0:continue
    d=(1-u)**3;bounce=exp(-6.15*u)*cos(7.5*u) if u<1 else 0.
    angle=radians(ang)
    sc=1.;dy=0.;dx=0.;tilt=0.
    if m in ('flow','vertical','arc','snap'):
     dy=size*(.66*bounce-.105*time);dx=size*(d*.19-.12*(1-ending));tilt=radians(-16*bounce);sc=1.+.098*bounce
     if m=='snap':sc=1.+1.47*bounce;dy*=.38;dx+=.12*size*bounce
    if m=='ui':sc=1.-.123*d
    if m=='foil':dy=21.*d-7*time;sc=1.-.099*d+.025*time
    if m=='arc':dy-=.074*size*center**2;tilt-=.147*center;dx+=11.*sin(time*4.)
    if m=='game':dx=33.*d+(.7*sin(37.*age+j))
    if m=='tear':dy=(1 if j%2 else -1)*(123*d+81*(1.-ending));sc=1.+.25*bounce
    if m=='paper':dx=94.*time;dy-=6.*time;sc=1.+.044*time
    if m=='hush':alpha*=cubic(clamp(age/.435))
    width=(center+orig)*size*(1.+(.045*(1.-time) if m=='flow' else 0.))
    X=(0 if vert else width)+dx;Y=(width if vert else 0)+dy
    p['where']=(x+(X*cos(angle)-Y*sin(angle))/1920,y+(X*sin(angle)+Y*cos(angle))/1080)
    p['dim']=(ww*size*sc,hh*size*sc*(.894 if m=='foil' else 1.))
    p['angle']=angle+tilt;p['alpha']=float(alpha);p['glint']=age*1.14-j*.12
    self.v.render(mode=gl.TRIANGLE_STRIP,vertices=4)
  self.c.disable(gl.BLEND)

