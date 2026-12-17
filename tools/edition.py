from cut import *
from concurrent.futures import ThreadPoolExecutor
import queue,csv,subprocess
def dest(i):return bins/f'{i+1:02d}_{chapters[i][1]}.mp4'
def rangeof(i):return round(seq[i][0]*60),round(seq[i+1][0]*60)
def valid(p,n):
 c=cv2.VideoCapture(str(p));good=c.isOpened() and int(c.get(7))==n and abs(c.get(5)-60)<.01 and int(c.get(3))==1920;c.release();return good
def render(i,movie=None,probe=0):
 tick=time.perf_counter()
 start,end=rangeof(i)
 if probe:end=start+probe
 if movie is None:movie=Film(1920,1080,True)
 n=end-start
 file=dest(i) if not probe else T/'trial.mp4'
 tmp=file.with_suffix('.render.mp4')
 print('BEGIN',file.stem,n,flush=True)
 enc=[exe,'-v','error','-hide_banner','-y','-f','rawvideo','-pix_fmt','nv12','-s','1920x1080','-framerate','60','-i','pipe:0','-an','-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq','15','-b:v','0','-g','120','-bf','2','-profile:v','high','-forced-idr','1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-video_track_timescale','60000','-movflags','+faststart']
 kf=[str((round(c['t']*60)-start)/60)for c in cuts if start<round(c['t']*60)<end]
 if kf:enc+=['-force_key_frames',','.join(kf)]
 sub=sp.Popen(enc+[str(tmp)],stdin=sp.PIPE,bufsize=8*1024*1024)
 try:
  with ThreadPoolExecutor(1)as pool:
   future=None
   for f in range(start,end):
    frame=movie.render(f/60)
    if future:future.result()
    future=pool.submit(sub.stdin.write,frame)
    if (f+1-start)%480==0:print('FRAME',f+1-start,n,'fps',round((f+1-start)/(time.perf_counter()-tick),1),flush=True)
   future.result()
 finally:
  sub.stdin.close();rc=sub.wait()
 if rc!=0 or not valid(tmp,n):raise RuntimeError(('encode failed',rc,n))
 os.replace(tmp,file)
 print('DONE',file.name,'fps',round(n/(time.perf_counter()-tick),1),'MB',round(file.stat().st_size/1e6,2),flush=True)
def mux():
 for i in range(len(chapters)):
  a,z=rangeof(i);assert valid(dest(i),z-a),dest(i)
 cat=bins/'join.txt';cat.write_text(''.join("file '"+dest(i).name+"'\nduration "+str((rangeof(i)[1]-rangeof(i)[0])/60.)+"\n"for i in range(len(chapters))),encoding='utf8')
 meta=bins/'分章.txt';meta.write_text(';FFMETADATA1\ntitle=梵 · 第10001次约会\nartist=Call Out My Name · The Weeknd\n'+''.join(f'[CHAPTER]\nTIMEBASE=1/60\nSTART={rangeof(i)[0]}\nEND={rangeof(i)[1]}\ntitle={c}\n'for i,(t,c)in enumerate(chapters)),encoding='utf8')
 p=PUB/'梵_第10001次约会_赛璐璐.mp4'
 sp.run([exe,'-v','warning','-y','-f','concat','-safe','0','-i',str(cat),'-i',str(src/'Call Out My Name.wav'),'-i',str(meta),'-map','0:v:0','-map','1:a:0','-map_metadata','2','-map_chapters','2','-c:v','copy','-c:a','aac','-b:a','320k','-ar','48000','-video_track_timescale','60000','-movflags','+faststart',str(p)],check=True)
 print('MASTER',p,p.stat().st_size,valid(p,13758),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='mux':mux()
 elif sys.argv[1]=='trial':render(0,probe=int(sys.argv[2]))
 else:
  mv=Film(1920,1080,True)
  for num in sys.argv[1:]:render(int(num),mv)

