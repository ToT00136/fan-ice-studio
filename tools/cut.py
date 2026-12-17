from sound import *
from story import *
from score import out
import math,moderngl as gl,cv2,sys,os,time,shutil,bisect
from letters import Type
cv2.setNumThreads(1)
src=P/'剪辑';bins=src/'段落';bins.mkdir(exist_ok=True,parents=True)
live={k:math.ceil(round(secs*24)*.5) for k,secs,*rest in out}
V="""#version 430 core
out vec2 UV;
void main(){UV=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(2.*UV-1.,0.,1.);}"""
reads=lambda f:(R/f).read_text(encoding='utf-8-sig')
F=reads('base.frag').replace(' }else alpha=t;',reads('add.frag')+' }else alpha=t;').replace('vec3(.023,.072,.076)','vec3(.088,.027,.053)')
fx='none invitation rain seat sun glint dial monitor lapse fracture dead screen choose red intense noanswer both prison slash hush mirror curtain out dust missing black ripple bridge blue chain page name'.split()
trans='cut clock window eye drop fold inksteam jamb gate rail twins prism carousel reflection shard carriage clasp arch ellipse pillar frame portrait signal blink twin ink scar cross paper petal iris'.split()
styles='warm lit cool cold blue rose red paper void natural'.split()
files={}
for sub in ['万魔殿/镜头素材','万魔殿/锁链','玩家','相册转场','道具','道具/成片','交接','剪辑/道具']:
 for p in (P/sub).glob('*.mp4'):files[p.stem]=p
if (src/'bridge_cel.mp4').exists():files['bridge']=src/'bridge_cel.mp4'
b=np.load(T/'beats.npz' if (T/'beats.npz').exists()else src/'beats.npz')
from scipy.ndimage import gaussian_filter1d as gauss
low=gauss(b['low'].astype('f'),6)/.38
mid=gauss(b['mid'].astype('f'),11)/.93
pulse=gauss(b['transient'].astype('f'),2)
hits=np.array([3.91,6.61,9.49,14.72,20.53,25.76,31.13,33.85,36.43,41.84,44.49,47.17,52.47,54.08,*np.arange(55.44,93.29,2.69663),97.27,99.48,*np.arange(103.97,136.4,2.69663),140.43,*np.arange(141.72,182.22,2.69663),183.64,185,194.,204.,214.,224.85])
def eased(v):return max(0,min(1,v))
def ss(q):return q*q*(3-2*q)
class Source:
 def __init__(self,i,cx):
  self.i=i;self.c=cuts[i];self.ctx=cx;self.tex=None;self.idx=-1;self.cap=None;self.arr=[]
  k=self.k=self.c['k']
  self.dir=None
  if k in live or k=='repaired':
   self.n=live.get(k,264)
   self.dir=src/'动画'/k
  elif k in ['moon','star']:self.n=9 if k=='moon' else (8 if self.c['fx'] in ['dead','fracture']else 6)
  else:
   if k not in files:raise ValueError(k)
   self.cap=cv2.VideoCapture(str(files[k]));self.n=int(self.cap.get(7));assert self.n>0,files[k]
   if self.c['io'][0]>self.c['io'][1]:
    for j in range(self.n):self.arr.append(self.cap.read()[1])
  self.video_last=-1
 def upload(self,u):
  a,z=self.c['io']
  v=a+(z-a)*u
  j=max(0,min(self.n-1,int(v*self.n)))
  if j!=self.idx:
   if self.dir:
    cell=j+1 if self.k=='repaired' else 2*j+1
    path=self.dir/f'{cell:04d}.png'
    if not path.is_file():raise FileNotFoundError(str(path))
    f=cv2.imdecode(np.fromfile(path,dtype=np.uint8),1)
   elif self.k in ('moon','star'):
    path=src/'月海来信'/(('c01_' if self.k=='moon' else 'c25_')+f'{j+1:02d}.jpg')
    f=cv2.imdecode(np.fromfile(path,dtype=np.uint8),1)
   elif self.arr:f=self.arr[j]
   else:
    if j<self.video_last or j>self.video_last+14:self.cap.set(1,j);self.video_last=j-1
    while self.video_last<j:ok=self.cap.grab();self.video_last+=1
    ok,f=self.cap.retrieve()
   if f is None:raise RuntimeError((self.k,j))
   if not self.tex:
    self.tex=self.ctx.texture((f.shape[1],f.shape[0]),3);self.tex.repeat_x=self.tex.repeat_y=False
   self.tex.write(f,alignment=1)
   self.idx=j
  self.tex.use(0)
 def free(self):
  if self.cap:self.cap.release()
  if self.tex:self.tex.release()
  self.arr=[]
class Film:
 def __init__(self,w=1920,h=1080,raw=False):
  self.w=w;self.h=h;self.raw=raw;self.cx=cx=gl.create_standalone_context(require=430)
  self.pages={};self.ty=Type(cx)
  from PIL import ImageFont
  self.mural={}
  for idx,line,fam in [(1,'NAME','BOD_B.TTF'),(2,'TOMORROW   ','BOD_I.TTF'),(3,'NAME','BOD_B.TTF'),(4,'STAY    ','BOD_CB.TTF'),(5,'FAREWELL','BOD_I.TTF')]:
   g=ImageFont.truetype('C:/Windows/Fonts/'+fam,432).getmask(line,mode='L')
   a=np.pad(np.asarray(g,dtype=np.uint8).reshape(g.size[::-1]),10)
   tx=cx.texture(a.shape[::-1],1,a.tobytes());tx.build_mipmaps();tx.repeat_x=tx.repeat_y=False
   self.mural[idx]=tx
  def shader(code):
   p=cx.program(vertex_shader=V,fragment_shader=code)
   return p,cx.vertex_array(p,[])
  self.pr,self.vr=shader(reads('press.frag').replace('void main(){',reads('toon.glsl')+'\nvoid main(){'));self.pr['raw']=0;self.pr['ghost']=5
  self.tr,self.vt=shader(F);self.tr['departing']=1;self.tr['arriving']=2;self.tr['aspect']=w/h
  self.last,self.vl=shader(reads('finish.frag'));self.last['plate']=3;self.last['format']=int(raw)
  self.planes=[]
  for i in range(3):
   tex=cx.texture((w,h),4);tex.repeat_x=tex.repeat_y=False
   buf=cx.framebuffer(color_attachments=[tex]);self.planes.append((tex,buf))
  self.dst=cx.framebuffer(color_attachments=[cx.texture((w,h*3//2 if raw else h),1 if raw else 4)])
 def select(self,t):
  i=bisect.bisect_right([a['t'] for a in cuts],t)-1
  for j in (i,i+1):
   if j<=0 or j>=len(cuts):continue
   c=cuts[j];d=c['d'];at=c['t']
   if d>0 and at-d*.5<=t<at+d*.5:
    z=eased(.50+(t-at)/d);return j-1,j,ss(z)*.71+z*.29
  return i,i,0.
 def render(self,t):
  a,z,k=self.select(t)
  for j in list(self.pages):
   if j not in (a,z):self.pages.pop(j).free()
  pulse_i=min(len(low)-1,int(round(t*200)))
  d=t-hits;hit=math.exp(-float(np.min(np.where(d>0,d*13.,-d*45.))))
  hit=min(1.,hit+.17*max(.0,float(pulse[pulse_i]-14)/29))
  bass=float(min(1,low[pulse_i]));energy=float(min(1,mid[pulse_i]))
  for idx,j in enumerate([a] if a==z else [a,z]):
   if j not in self.pages:self.pages[j]=Source(j,self.cx)
   src=self.pages[j];c=cuts[j]
   start,end=c['t'],c['end']
   u=eased((t-start)/(end-start))
   # Extend through each wipe on both sides. Preserve the approved album bridge timing.
   if c['k']!='bridge':
    l=.41*c['d'];r=.41*(cuts[j+1]['d'] if j<len(cuts)-1 else 0)
    u=eased((t-start+l)/(end-start+l+r))
   if c['fx']=='invitation':
    u=eased((t-start)/(end-start))
    if start>220:
     u=ss(eased(u/.61))*.782 if u<.61 else .782*(1.-ss(eased((u-.648)/.346)))
   if c['k'] in ['seal','unlock','wine_ripple','mirror_reveal','door_wipe','bottle_label','seat_push','entry_slide','gramophone_spin','watch_slow']:u=.63*u+.37*ss(u)
   src.upload(u);p=self.pr
   midtag={'plead':1,'gallery_drift':2,'lock':3,'insist':4,'last':5}.get(src.k,0)
   if start>160 and midtag==3:midtag=0
   if midtag:self.mural[midtag].use(5)
   p['mural']=float(midtag)
   p['fx']=fx.index('lapse' if c['fx']=='monitor' and c['k']=='star'else c['fx'])
   p['t']=t;p['u']=u;p['beat']=hit;p['energy']=energy;p['bass']=bass;p['zoom']=c['z']
   p['style']=styles.index(c['look']);p['focus']=c['f'];p['ink']=(.56+.39*ss(eased((t-110.82)/.63))) if c['k']=='bridge' and 110.75<=t<117.43 else (.136 if c['k'] in live or c['k']in ['repaired','moon','star','bridge']else (.415 if c['k']in ['touch','hesitate','select']else .908))
   self.planes[idx][1].use();self.vr.render(vertices=3)
   if any(a0<=t<=b0 for a0,b0,*_ in __import__('letters').typeplan):
    if a==z or (idx==0)==(t<cuts[z]['t']):self.ty.paint(t)
  if a!=z:
   p=self.tr;p['focusA']=cuts[a]['f'];p['focusB']=cuts[z]['f'];p['mode']=trans.index(cuts[z]['tr']);p['progress']=k
   self.planes[0][0].use(1);self.planes[1][0].use(2);self.planes[2][1].use();self.vt.render(vertices=3)
  self.planes[0 if a==z else 2][0].use(3);self.dst.use()
  self.last['hit']=hit;self.last['t']=t;self.last['bass']=bass;self.last['drama']=1. if 103.9<t<168.69 else .28
  self.vl.render(vertices=3)
  return self.dst.read(components=1 if self.raw else 3,alignment=1)
def sample(times,name='sheet',w=512,cols=3):
 h=int(w*9/16);movie=Film(w,h);frames=[]
 for t in times:
  try:f=np.frombuffer(movie.render(t),np.uint8).reshape(h,w,3)
  except FileNotFoundError as e:print(e,flush=True);continue
  bgr=f[:,:,::-1].copy()
  cv2.putText(bgr,str(round(t,2)),(4,h-5),cv2.FONT_HERSHEY_SIMPLEX,.42,(30,225,243),1,cv2.LINE_AA)
  frames.append(bgr)
 if not frames:return
 while len(frames)%cols:frames.append(np.zeros_like(frames[0]))
 page=np.vstack([np.hstack(frames[i:i+cols])for i in range(0,len(frames),cols)])
 cv2.imwrite(str(T/(name+'.jpg')),page,[1,96])
if __name__=='__main__'and sys.argv[1]=='test':sample([float(s) for s in sys.argv[3:]],sys.argv[2])