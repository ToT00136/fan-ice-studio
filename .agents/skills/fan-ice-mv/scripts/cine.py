"""Beat-timed, dual-source video compositor. Runtime input is data, never code."""
import argparse,json,math,subprocess as sp,sys
from pathlib import Path
import cv2 as cv
import imageio_ffmpeg
import moderngl as gl
import numpy as np
ASSETS=Path(__file__).resolve().parents[1]/'assets'
NAMES=('dissolve','clock','window','eye','drop','canopy','steam','jamb','gate','rail','twins','prism','carousel','reflection','shard','carriage','dial')
VERTEX="""#version 430 core
out vec2 UV;
void main(){UV=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(2.*UV-1.,0.,1.);}"""
def mode_index(name):
    if isinstance(name,int) and 0<=name<len(NAMES):return name
    if name not in NAMES:raise ValueError(f'Unknown transition {name}. Available: {", ".join(NAMES)}')
    return NAMES.index(name)
def point(uv):
    if len(uv)!=2 or not all(0<=float(x)<=1 for x in uv):raise ValueError('Focus must be two values from 0 to 1')
    return float(uv[0]),float(uv[1])
def choice(x,cuts):
    """The current and next shot index, eased progress, shader mode."""
    for i,(center,radius,kind) in enumerate(cuts):
        if x<center-radius:return i,i,0.,0
        if x<center+radius:
            p=(x-center+radius)/(2*radius)
            return i,i+1,p*p*(3.-2.*p),mode_index(kind)
    return len(cuts),len(cuts),0.,0
class Blend:
    def __init__(self,ctx):
        self.ctx=ctx
        self.p=ctx.program(vertex_shader=VERTEX,fragment_shader=(ASSETS/'transition.frag').read_text('utf-8-sig'))
        self.v=ctx.vertex_array(self.p,[])
    def draw(self,a,b,target,progress,mode,focusA=(.5,.5),focusB=(.5,.5)):
        """Top at UV y=1. No temporal hold: both inputs should be animated."""
        p=self.p
        self.ctx.disable(gl.DEPTH_TEST);self.ctx.disable(gl.BLEND)
        target.use()
        a.use(0);b.use(1)
        p['departing'].value=0;p['arriving'].value=1
        p['aspect'].value=target.size[0]/target.size[1]
        p['progress'].value=float(progress);p['mode'].value=mode_index(mode)
        p['focusA'].value=point(focusA);p['focusB'].value=point(focusB)
        self.v.render(vertices=3)
class Movie:
    def __init__(self,path,w,h,ctx):
        self.reader=cv.VideoCapture(str(path));self.source=path
        if not self.reader.isOpened():raise OSError(f'Cannot decode {path}')
        self.fps=self.reader.get(cv.CAP_PROP_FPS)
        self.frames=int(self.reader.get(cv.CAP_PROP_FRAME_COUNT));self.last=-1
        if self.fps<=0 or not self.frames:raise ValueError(f'No fixed-rate frames: {path}')
        self.tex=ctx.texture((w,h),3,dtype='f1');self.size=(w,h)
        self.tex.repeat_x=self.tex.repeat_y=False
    def at(self,t):
        f=int(math.floor(t*self.fps+1e-6))
        if not 0<=f<self.frames:raise ValueError(f'{self.source.name} is missing a handle at {t:.3f}s')
        if f!=self.last:
            if f<self.last or f-self.last>6:self.reader.set(cv.CAP_PROP_POS_FRAMES,f)
            else:
                for _ in range(self.last+1,f):self.reader.grab()
            ok,im=self.reader.read()
            if not ok:raise OSError(f'Decode error at frame {f}: {self.source}')
            w,h=self.size
            # Center crop to the project aspect ratio. Never distort the actors.
            ih,iw=im.shape[:2];cw=min(iw,round(w*ih/h));ch=min(ih,round(h*iw/w))
            top=(ih-ch)//2;left=(iw-cw)//2
            im=cv.resize(im[top:top+ch,left:left+cw],self.size,interpolation=cv.INTER_AREA if cw>w else cv.INTER_LINEAR)
            self.tex.write(np.ascontiguousarray(im[::-1,:,::-1]));self.last=f
        return self.tex
    def close(self):self.reader.release();self.tex.release()
def timeline(cfg):
    bpm=float(cfg['bpm']);start=float(cfg.get('offset_sec',0.));clips=cfg['shots']
    total=float(cfg['duration_sec'])
    if not (bpm>0 and math.isfinite(bpm) and total>0 and math.isfinite(total) and clips):raise ValueError('Invalid bpm, duration or shots')
    rows=[];cuts=[];prev=0.
    for i,z in enumerate(clips):
        if 'file' not in z:raise ValueError(f"Shot {i} needs a file. Index-only scores belong to the index command.")
        pos=0 if i==0 else start+float(z['beat'])*60./bpm
        # Transition length in beats -> seconds -> half-width on either side of the downbeat.
        width=0 if i==0 else .5 * float(z.get('transition_beats',1.)) * (60./bpm)
        if not(math.isfinite(pos) and math.isfinite(width) and width>=0 and pos-width>=prev-1.e-7 and pos+width<=total):
            raise ValueError(f'Shot {i}: overlapping or out of order transition')
        if i and pos<=rows[-1][0]:raise ValueError('Cut beats must increase')
        if i:cuts.append((pos,width,mode_index(z.get('transition','dissolve'))))
        prev=pos+width
        rows.append((pos,pos-width,point(z.get('focus',[.5,.5]))))
    return rows,cuts
def local(root,name):
    p=(root/str(name)).resolve()
    if not p.is_file():raise FileNotFoundError(p)
    return p
def assemble(spec,out):
    cfg=json.loads(spec.read_text('utf-8-sig'));root=spec.resolve().parent
    rows,cuts=timeline(cfg);clips=cfg['shots'];w,h=[int(x) for x in cfg.get('size',[1080,1080])]
    fps=float(cfg.get('fps',60));total=float(cfg['duration_sec']);count=round(fps*total)
    if min(w,h)<16 or w%2 or h%2 or not 0<fps<=240 or count<1:raise ValueError('Invalid frame rate or even frame size')
    if out.exists():raise FileExistsError(out)
    ctx=gl.create_standalone_context(require=430);blend=Blend(ctx);target=ctx.simple_framebuffer((w,h),components=3)
    srcs=[];ff=None;tmp=out.with_name(out.stem+'.part.mp4')
    if tmp.exists():raise FileExistsError(tmp)
    out.parent.mkdir(exist_ok=True,parents=True)
    try:
        for i,z in enumerate(clips):
            mv=Movie(local(root,z['file']),w,h,ctx);srcs.append(mv)
            head=float(z.get('in_sec',0.))
            end=cuts[i][0]+cuts[i][1] if i<len(cuts) else total
            need=head+(end-rows[i][1])
            if not math.isfinite(head) or head<0 or need>mv.frames/mv.fps+.00001:
                raise ValueError(f'{mv.source.name}: need source interval [{head:.4f}, {need:.4f}]s including handles. Source lasts {mv.frames/mv.fps:.4f}s')
        cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-hide_banner','-loglevel','error','-n','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-framerate',str(fps),'-i','-']
        if cfg.get('audio'):
            cmd+=['-i',str(local(root,cfg['audio'])),'-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','256k','-ar','48000']
        cmd+=['-t',str(count/fps),'-vf','vflip,scale=out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-c:v','libx264','-preset','fast','-crf','16','-movflags','+faststart',str(tmp)]
        ff=sp.Popen(cmd,stdin=sp.PIPE)
        for j in range(count):
            sec=j/fps;i,k,t,mode=choice(sec,cuts)
            def at(index):return srcs[index].at(float(clips[index].get('in_sec',0.))+sec-rows[index][1])
            a=at(i);b=at(k) if i!=k else a
            blend.draw(a,b,target,t,mode,rows[i][2],rows[k][2])
            ff.stdin.write(target.read(components=3,alignment=1))
        ff.stdin.close()
        if ff.wait():raise RuntimeError("FFmpeg encode failed")
        if out.exists():raise FileExistsError(out)
        tmp.rename(out)
        print(json.dumps({'path':str(out),'overlap_windows_sec':[[round(t-w,6),round(t+w,6)] for t,w,_ in cuts],'frames':count,'fps':fps,'duration':count/fps,'shots':len(rows)},ensure_ascii=False))
    finally:
        if ff is not None and ff.poll() is None:ff.kill();ff.wait()
        for mv in srcs:mv.close()
        ctx.release()
if __name__=='__main__':
    ag=argparse.ArgumentParser(description='Join overlapping local clips on musical beats. CLI output is silent unless the score contains audio.')
    ag.add_argument('score',type=Path,nargs='?');ag.add_argument('--out',type=Path);ag.add_argument('--list',action='store_true')
    ns=ag.parse_args()
    if ns.list:print('\n'.join(f'{i:2d} {name}'for i,name in enumerate(NAMES)))
    elif ns.score and ns.out:assemble(ns.score,ns.out)
    else:ag.error('Use --list or supply score.json --out movie.mp4')


