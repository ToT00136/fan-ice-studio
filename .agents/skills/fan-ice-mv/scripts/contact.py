"""A short-stance solver for mocap projected onto a 22-part chibi rig.

Use pose and foot speed to choose contacts. Preserve motor timing while
allowing a shorter stride. The floor is x,z. No artist-specific source data here.
"""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d as filt
from scipy.spatial.transform import Rotation
def damp(m,sigma):
 q=Rotation.from_matrix(m).as_quat()
 dots=np.sum(q[1:]*q[:-1],axis=1)
 q[1:]*=np.cumprod(np.where(dots<0.,-1.,1.))[:,None]
 sm=filt(q,sigma=sigma,axis=0,mode='nearest')
 return Rotation.from_quat(sm/np.linalg.norm(sm,axis=1)[:,None]).as_matrix()
def support(pos,hip,angle,low=9,high=32):
 # Minimizes stance slip, vertical error, abrupt switches and overextension.
 # Last axis of the lateral coordinates is z, not height.
 if len(pos)<low or len(pos)==0 or high<low:raise ValueError("Insufficient motion or invalid support-window range")
 n=len(pos);G=pos[:,:,[0,2]]
 h=np.clip(pos[:,:,1]-.128,.0,.75)
 speeds=np.linalg.norm(np.gradient(G,axis=0),axis=-1)
 hip=hip[:,:,[0,2]]
 residual=4.1*h+.46*speeds
 costs=np.full((n+1,2),1.e9);costs[0,:]=0.
 back=np.zeros((n+1,2),int)
 origins=np.zeros((n+1,2,2))
 for end in range(low,n+1):
  starts=np.arange(max(0,end-high),end-low+1)
  count=end-starts
  begin=starts[0]
  def acc(v):
   return v[::-1].cumsum(0)[::-1][:len(starts)]
  g=G[begin:end]
  r=hip[begin:end]
  mean=acc(g)/count[:,None,None]
  disp=np.sum(acc(g*g)-count[:,None,None]*mean*mean,axis=-1)
  offset=np.abs(angle[starts]-angle[end-1])
  ext=np.maximum(.0,np.maximum(np.linalg.norm(mean-hip[starts],axis=2),np.linalg.norm(mean-hip[end-1],axis=2))-.293)
  step=acc(residual[begin:end])+1.346*disp+.21*offset**2+15.*ext**2
  total=costs[starts,::-1]+step+.155+.061*((count[:,None]-17)/10.)**2
  for leg in range(2):
   ii=np.argmin(total[:,leg]);costs[end,leg]=total[ii,leg]
   back[end,leg]=starts[ii];origins[end,leg]=mean[ii,leg]
 if costs[n].min()>=1.e9:raise ValueError("No feasible stance sequence")
 steps=[];i=n;leg=np.argmin(costs[n])
 while i>0:
  start=back[i,leg]
  steps.append((start,i,leg,origins[i,leg].copy()))
  i=start;leg=1-leg
 steps.reverse()
 return steps
def plant(pos,hip,yaw):
 n=len(pos);contact=support(pos,hip,yaw)
 fixed=pos.copy();turn=yaw.copy();pitch=np.zeros((n,2))
 mask=np.zeros((n,2),bool)
 for foot in (0,1):
  last=0
  spans=[(start,end,center)for start,end,f,center in contact if foot==f]
  for start,end,center in spans:
   fixed[start:end,foot]=[center[0],.128,center[1]];mask[start:end,foot]=True
   mid=np.mean(yaw[start:end,foot])
   turn[start:end,foot]=mid+np.clip((yaw[start:end,foot]-mid)*.124,-.126,.126)
  for k in range(len(spans)+1):
   start=spans[k-1][1] if k>0 else 0;end=spans[k][0] if k<len(spans) else n
   if end<=start:continue
   j0=max(0,start-1);j1=min(n-1,end)
   alpha=np.arange(1,end-start+1)/(end-start+1.)
   ease=alpha*alpha*(3.-2.*alpha)
   p0,p1=fixed[j0,foot],fixed[j1,foot]
   linear=p0[None,:]+ease[:,None]*(p1-p0)
   peak=np.sin(alpha*np.pi)
   v0=np.linalg.norm(p1-p0)
   src=pos[start:end,foot]
   linear[:,1]=.128+np.maximum(peak**1.38*min(.13,.024+.229*v0),np.maximum(src[:,1]-.129,0.)*np.minimum(1,peak*2.03))
   linear[:,[0,2]]+=np.clip(src[:,[0,2]]-linear[:,[0,2]],-.147,.147)*peak[:,None]*.633
   fixed[start:end,foot]=linear
   turn[start:end,foot]=(1.-ease)*turn[j0,foot]+ease*turn[j1,foot]
   pitch[start:end,foot]=(np.sin(alpha*np.pi*2.)*.19+.056*peak)*min(1.,.195+v0*2.)
 return fixed,turn,pitch,mask

