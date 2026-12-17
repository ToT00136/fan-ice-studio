"""A common beat score for material sampling, motion, measured audio and type placement."""
import os, sys, json, wave, argparse, subprocess
from pathlib import Path
import numpy as np
import cv2
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
from contact import damp
HERE=Path(__file__).resolve().parent
def progress(b,a,z):
    u=np.clip((b-a)/(z-a),0.,1.)
    return u*u*(3-2*u)
def read(path,mode=cv2.IMREAD_COLOR):
    im=cv2.imdecode(np.fromfile(path,np.uint8),mode)
    if im is None:raise ValueError(f'Cannot read {path}')
    return im
def smooth_rig(frames,sigmas):
    """Filter each joint on SO(3), not by averaging Euler angles."""
    a=np.asarray(frames,dtype=float).copy()
    if a.ndim!=4 or a.shape[2:]!=(4,4) or not np.isfinite(a).all():raise ValueError('Expected finite T x J x 4 x 4 bone matrices')
    for j in range(a.shape[1]):
        s=sigmas if np.isscalar(sigmas) else sigmas[j]
        if s>0:
            a[:,j,:3,:3]=damp(a[:,j,:3,:3],float(s))
            a[:,j,:3,3]=gaussian_filter1d(a[:,j,:3,3],s,axis=0,mode='nearest')
    return a
def motion_report(poses,fps):
    r=poses[:,:,:3,:3]
    angle=np.rad2deg(np.arccos(np.clip(((r[1:]*r[:-1]).sum((-2,-1))-1.)*.5,-1,1)))
    i,j=np.unravel_index(np.argmax(angle),angle.shape)
    return dict(frame_count=len(poses),joint_count=poses.shape[1],max_degrees_per_frame=round(float(angle[i,j]),3),joint=int(j),at_sec=round(i/fps,4))
class Studio:
    def __init__(self,plan,timing=None):
        p=Path(plan).resolve()
        self.root=p.parent
        self.cfg=json.loads(p.read_text('utf-8-sig'))
        self.bpm=float(self.cfg['bpm'])
        self.fps=float(self.cfg['fps'])
        self.offset=float(self.cfg.get('offset_sec',0))
        self.duration=float(self.cfg['duration_sec'])
        if min(self.bpm,self.fps,self.duration)<=0:raise ValueError('tempo, fps, duration must be positive')
        self.channels=self.cfg.get('surfaces',[])
        self.events=self.cfg.get('events',[])
        self.clips=self.cfg.get('motion',{})
        self.env=np.load(Path(timing)/'env.npy',allow_pickle=False) if timing else None
    def seconds(self,beat):return beat*60./self.bpm+self.offset
    def beat(self,t):return (t-self.offset)*self.bpm/60.
    def energy(self,b):
        i=round(self.seconds(b)*200)
        if self.env is None:raise RuntimeError('Pass the folder made by mv.py beats')
        return self.env[min(len(self.env)-1,max(0,i))]
    def active(self,b,kind=None):
        return [(e,float(progress(b,*e['span']))) for e in self.events if (kind is None or kind==e.get('kind')) and e['span'][0]<=b<=e['span'][1]]
    def file(self,value):
        p=(self.root/value).resolve()
        if not p.is_file():raise FileNotFoundError(p)
        return p
    def motion(self,name):
        with np.load(self.file(self.clips[name]),allow_pickle=False) as q:
            x=q['positions'].astype(float);fps=float(q['fps'])
        if x.ndim!=3 or x.shape[-1]!=3 or not np.isfinite(x).all() or fps<=0:raise ValueError(f'invalid track {name}')
        return x,fps
    def pages(self,channel,side):
        for layer in self.channels:
            arr=read(self.file(layer[channel]))[:,:,::-1]
            if arr.shape[:2]!=(side,side):arr=cv2.resize(arr,(side,side),interpolation=cv2.INTER_AREA)
            yield arr[::-1].copy()
    def arrays(self,ctx,side=1024):
        import moderngl as gl
        maps=[]
        for channel in ('color','normal','arm'):
            layers=np.stack(list(self.pages(channel,side)))
            t=ctx.texture_array((side,side,len(layers)),3,layers)
            t.repeat_x=t.repeat_y=True;t.build_mipmaps();t.anisotropy=min(8.,ctx.max_anisotropy)
            t.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR);maps.append(t)
        return maps
    def scan(self,dest):
        dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
        audit={'motion':{},'surfaces':[],'events':self.events}
        for key in self.clips:
            pos,fps=self.motion(key)
            audit['motion'][key]=dict(frames=len(pos),fps=fps,seconds=round((len(pos)-1)/fps,3))
        for item in self.cfg.get('resources',[]):self.file(item)
        for ev in self.events:
            a,z=ev['span']
            if z<=a or self.seconds(z)>self.duration+1/self.fps:raise ValueError(ev)
        if self.channels:
            sw=[]
            maps=[list(self.pages(key,148)) for key in ('color','normal','arm')]
            for i,layer in enumerate(self.channels):
                col,nrm,arm=[t[i] for t in maps]
                audit['surfaces'].append(dict(name=layer['name'],slot=i,variation=float(col.std()),roughness=float(np.mean(arm[:,:,1])/255)))
                n=nrm/127.5-1
                ndl=np.clip(n@np.array([.82,.22,.53]),0.,1.)[...,None]
                lit=np.clip(col*(.34+ndl*1.24)+np.power(ndl,8)*56*(1.-arm[:,:,1:2]/255.),0,255).astype(np.uint8)
                row=np.hstack((col,nrm,arm,lit))[::-1,:,::-1].copy()
                cv2.putText(row,f"{i}  {layer['name']}",(6,22),0,.54,(0,0,0),3,cv2.LINE_AA)
                cv2.putText(row,f"{i}  {layer['name']}",(6,22),0,.54,(255,255,255),1,cv2.LINE_AA)
                sw.append(row)
            cv2.imencode('.jpg',np.vstack(sw))[1].tofile(dest/'materials.jpg')
        if 'audio'in self.cfg:
            with wave.open(str(self.file(self.cfg['audio'])),'rb')as f:
                audit['audio_duration']=f.getnframes()/f.getframerate()
                if abs(audit['audio_duration']-self.duration)>1/self.fps:raise ValueError('Score duration differs from locked mix')
        (dest/'bindings.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False),'utf8')
        return audit
def main():
    p=argparse.ArgumentParser(description='Prepare a common shot and material score, or decode the rendered master.')
    p.add_argument('plan',type=Path);p.add_argument('--out',required=True,type=Path)
    p.add_argument('--movie',type=Path);p.add_argument('--index',type=Path)
    p.add_argument('--compare',type=Path,help='Embed mean/full JPEG pairs in the review page')
    p.add_argument('--interval',type=float,default=.65)
    a=p.parse_args();u=Studio(a.plan)
    def run(cmd,*v):subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'mv.py'),cmd,*map(str,v)],check=True)
    if a.compare and not (a.movie and a.index):p.error('--compare needs --movie and --index')
    if a.movie:
        times=u.cfg.get('look_sec') or [u.duration*x for x in (.125,.5,.88)]
        run('inspect',a.movie,'--out',a.out/'decode','--interval',a.interval,'--times',*times)
        run('light',a.movie,'--out',a.out/'light','--times',*times)
        if a.index:run('index',a.movie,'--score',a.plan,'--out',a.index)
        if a.compare:
            from material_view import augment
            augment(a.index,a.compare)
    else:
        report=u.scan(a.out)
        if 'audio'in u.cfg:run('beats',u.file(u.cfg['audio']),'--out',a.out/'pulse','--bpm',u.bpm,'--offset',u.offset)
        print(f"{len(u.channels)} materials, {len(u.clips)} motion tracks, {len(u.events)} timed events")
if __name__=='__main__':main()
