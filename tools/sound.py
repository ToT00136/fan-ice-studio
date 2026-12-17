import subprocess as sp,numpy as np,imageio_ffmpeg as ff
from pathlib import Path
from scipy import signal
R=Path(__file__).resolve().parent;O=R.parents[1]/'outputs'
T=R.parent/'local/制作工程/剪辑'
PUB=R.parent/'local'
P=PUB/'制作工程'
A=T/'Call Out My Name.wav'
exe=ff.get_ffmpeg_exe()
if __name__=='__main__':
 x=np.frombuffer(sp.check_output([exe,'-v','error','-i',str(A),'-ac','1','-ar','16000','-f','f32le','pipe:1']),np.float32)
 print(len(x),len(x)/16000)
 f,t,X=signal.stft(x,16000,nperseg=1024,noverlap=944)
 y=np.abs(X);q=np.maximum(0,np.diff(np.log1p(y*246),axis=1)).sum(0);pp=signal.find_peaks(q,distance=24,prominence=8)[0]
 for a in range(0,230,20):
  p=[i for i in pp if a<=t[i]<a+20];p=sorted(p,key=lambda i:q[i],reverse=True)[:11];print(a,' '.join('%.2f:%d'%(t[i],q[i])for i in sorted(p)))
 p=pp[(t[pp]>51)&(t[pp]<184)&(q[pp]>60)];print('snare',np.round(t[p],3))
 np.savez(T/'beats.npz',t=t[:-1],transient=q,low=y[:7,:-1].sum(0),mid=y[8:116,:-1].sum(0),high=y[117:,:-1].sum(0))

