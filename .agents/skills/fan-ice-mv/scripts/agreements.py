"""Read-only checks for a project library and shot plan. No creative scoring."""
from pathlib import Path
import argparse,json,wave,sys,math
def read(f):return json.loads(f.read_text('utf-8-sig'))
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--library',type=Path);ap.add_argument('--plan',type=Path)
 args=ap.parse_args()
 if args.library is None and args.plan is None:ap.error('specify --plan or --library')
 issues=[];report={}
 if args.library:
  root=args.library
  idx=read(root/'素材路径.json')
  import numpy as np
  from PIL import Image
  for s in idx['surfaces']:
   sizes=[]
   for slot in ['color','normal','arm']:
    try:
     with Image.open(root/s[slot])as im:sizes.append(im.size);im.verify()
    except Exception as e:issues.append([s['name'],slot,str(e)])
   if len(set(sizes))>1:issues.append([s['name'],'check resolutions',sizes])
  clips=idx['motion']
  for k,file in clips.items():
   try:
    with np.load(root/file,allow_pickle=False) as z:
     q=z['positions'];r=float(z['fps'])
     if q.ndim!=3 or q.shape[-1]!=3 or not q.size or not np.isfinite(q).all() or r<=0:issues.append([k,'invalid motion data'])
   except Exception as e:issues.append([k,str(e)])
  report['surface_sets']=len(idx['surfaces']);report['motion_clips']=len(clips)
 if args.plan:
  p=read(args.plan); fps=float(p['fps']);dur=float(p['duration_sec']);shots=p['shots'];bpm=float(p.get('bpm',120))
  if fps<=0 or dur<=0 or bpm<=0 or not shots:raise ValueError('invalid fps, duration, BPM or shots')
  ts=[float(q['time']) if 'time'in q else float(q['beat'])*60/bpm+float(p.get('offset_sec',0)) for q in shots]
  if abs(ts[0])>1/fps:issues.append('check opening handle or offset')
  for i,(a,b) in enumerate(zip(ts,ts[1:]+[dur])):
   if not (0<=a<b<=dur) or round(a*fps)==round(b*fps):issues.append(['check cut',i+1,a,b])
  if p.get('audio'):
   music=args.plan.parent/p['audio']
   if not music.is_file():issues.append(['missing score',p['audio']])
   elif music.suffix.lower()=='.wav':
    with wave.open(str(music)) as src:delta=src.getnframes()/src.getframerate()-dur
    report['audio_minus_timeline_sec']=round(delta,6)
    if abs(delta)>1/fps:issues.append('check audio length and planned handles')
  report['shots']=len(shots);report['duration_sec']=dur
  report['review']=p.get('returning_motifs',[])
  report['picture_check']=[{'shot':j+1,'time':round(t,3),'handoff':q['handoff']}for j,(t,q)in enumerate(zip(ts,shots))if q.get('handoff')]
  report['direction']=p.get('direction','请对照用户本轮曲风、角色和篇幅复核。')
 report['issues']=issues;print(json.dumps(report,ensure_ascii=False,indent=1))
 return int(bool(issues))
if __name__=='__main__':sys.exit(main())

