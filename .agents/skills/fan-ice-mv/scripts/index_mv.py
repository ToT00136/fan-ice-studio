"""Build a movable local HTML review page next to a rendered MP4."""
from pathlib import Path
import argparse,json,html,math,base64,subprocess,urllib.parse
import imageio_ffmpeg
def build(video,spec,out):
    video=video.resolve();out=out.resolve()
    if not video.is_file():raise FileNotFoundError(video)
    if out.exists():raise FileExistsError(out)
    if out.parent!=video.parent:raise ValueError("Write the HTML next to its video. It uses a relative URL.")
    cfg=json.loads(spec.read_text('utf-8-sig'))
    duration=float(cfg['duration_sec']);bpm=float(cfg['bpm']);offset=float(cfg.get('offset_sec',0.))
    if not(0<bpm<1000 and math.isfinite(duration) and duration>0 and math.isfinite(offset)):raise ValueError('Invalid duration or tempo')
    title=html.escape(str(cfg.get('title',video.stem)))
    cues=[]
    for i,item in enumerate(cfg['shots'][1:],1):
        t=offset+float(item['beat'])*60/bpm
        half=30./bpm*float(item.get('transition_beats',1.))
        if not 0<=t<duration or not 0<=half<=duration:raise ValueError(f'Invalid cut {i}')
        lo=max(0,t-half-.84);hi=min(duration,t+half+.96)
        frame=float(item.get('poster_sec',max(0,t-half*.89-.135)))
        if not 0<=frame<duration:raise ValueError('Invalid preview time')
        img=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-ss',str(frame),'-i',str(video),'-frames:v','1','-vf','scale=204:-2','-q:v','4','-f','image2pipe','-vcodec','mjpeg','-'],capture_output=True,check=True).stdout
        if not img:raise ValueError('No display frame at '+str(frame))
        cues.append({'id':i,'start':lo,'center':t,'end':hi,'name':str(item.get('name',item.get('transition','Cut '+str(i)))),'mode':str(item.get('transition','cut')),'note':str(item.get('note','')),'beat':float(item['beat']),'image':base64.b64encode(img).decode()})
    if not cues:raise ValueError("The score must contain at least two shots")
    tpl=(Path(__file__).resolve().parents[1]/'assets'/'review.html').read_text('utf-8-sig')
    page=tpl.replace('@@TRACK@@',urllib.parse.quote(video.name)).replace('@@TITLE@@',title).replace('@@TEMPO@@',f'{bpm:g}').replace('@@DURATION@@',str(round(duration,2))).replace('@@SHOTS@@',json.dumps(cues,ensure_ascii=False).replace('<',r'\u003c'))
    out.write_text(page,'utf8')
    print('Saved',out.name,len(cues),'cuts')
if __name__=='__main__':
    p=argparse.ArgumentParser(description='Write a standalone cut index beside a video using its beat score.')
    p.add_argument('movie',type=Path);p.add_argument('--score',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();build(a.movie,a.score,a.out)

