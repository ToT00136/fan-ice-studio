from pathlib import Path
import numpy as np
lib=Path(__file__).resolve().parents[1]/'assets/动作'
def raw(name):
 a=np.load(lib/(name+'.npz'))
 return a['positions'].astype(float)
if __name__=='__main__':
 for name in ['q_idle_loop','q_idle_talking_loop','q_pickup_table','q_interact','cmu_141_16','cmu_79_43','cmu_80_69']:
  v=raw(name)
  print(name,v.shape,'base',v[0,[0,2,3,4,7,13]].round(2).tolist())
  print('wrist L,R', np.stack([v[:,6]-v[:,4],v[:,9]-v[:,7]],axis=1)[::len(v)//4].round(2).tolist())
# Positive X follows the left clavicle. The body frame is sampled before transferring a limb.
# start/end as indices to preserve the preparation and deceleration phases.
mapshots={
 'hello':('q_idle_talking_loop',0,70,.33,.23,0),
 'offer':('q_interact',3,27,.72,.12,1),
 'promise':('q_idle_talking_loop',3,69,.42,.40,1),
 'glance':('q_idle_loop',0,60,.25,.41,0),
 'plead':('q_idle_talking_loop',0,66,.24,.45,0),
 'reach':('q_interact',0,32,.61,.06,1),
 'breath':('q_idle_talking_loop',2,62,.145,.19,0),
 'sidewait':('q_interact',21,47,.10,.67,0),
 'denial':('q_idle_loop',0,60,.125,.52,0),
 'tether':('q_pickup_table',6,20,.195,.175,1),
 'lock':('q_interact',0,41,.06,.36,0),
 'closecall':('q_idle_loop',1,58,.21,.33,0),
 'greet':('cmu_141_16',0,59,.84,.44,0),
 'gesture':('cmu_79_43',12,174,.82,.31,0),
 'takeback':('q_pickup_table',0,20,.20,.61,0),
 'letgo':('q_interact',2,47,.25,.86,0),
 'empty':('q_idle_loop',0,60,.55,.45,1),
 'last':('cmu_141_16',2,58,.78,.18,1),
 'shadow':('q_idle_talking_loop',5,70,.34,.47,0),
 'insist':('cmu_79_43',27,131,.53,.22,0),
 'echo':('q_idle_loop',2,59,.17,.34,0)
}
def unit(x):return x/np.maximum(1e-6,np.linalg.norm(x,axis=-1,keepdims=True))
class Stage:
 def __init__(self,label,n):
  k,a,b,mr,ml,flip=mapshots[label];self.key=k;self.m=(mr,ml);self.label=label
  p=raw(k)[a:b+1];self.N=n;self.n=len(p)
  side=unit((p[:,4]-p[:,7])*[1,0,1]);Y=np.zeros_like(side);Y[:,1]=1;F=np.cross(side,Y)
  base=np.stack([side,-F,Y],axis=2)
  def vec(x):
   v=(x[:,None,:]@base)[:,0]
   if flip:v[:,0]*=-1
   return v
  h=vec(p[:,2]-p[:,0]);w=vec(p[:,4]-p[:,7]);y=np.unwrap(np.arctan2(-side[:,2],side[:,0]))*(-1 if flip else 1)
  turn=np.degrees(np.stack([np.arctan2(-h[:,1],h[:,2]),np.arctan2(h[:,0],h[:,2]),y],1))
  turn-=turn.mean(axis=0)
  self.t=np.tanh(turn/[11,6,12])*[6.5,4.5,7.5]
  self.move=vec(p[:,0]-p[:1,0]);self.move-=self.move.mean(axis=0)
  self.a={}
  for side,j in zip('RL',[4,7] if flip else [7,4]):
   up=unit(vec(p[:,j+1]-p[:,j]));lo=unit(vec(p[:,j+2]-p[:,j+1]))
   wrist=.31*up+.352*lo
   wrist[:,1]=np.minimum(-.245,wrist[:,1]-.047)
   if side=='L':wrist[:,0]+=.063
   wrist[:,2]=np.maximum(wrist[:,2],-.465)
   self.a[side]=np.hstack([wrist,up])
 def get(self,x,f):
  u=np.clip((f-1)/(self.N-1),0,1)
  if self.label=='reach':u=np.interp(u,[0,.27,.6,.83,1],[0,.13,.62,.79,.95])
  if self.label=='offer':u=np.interp(u,[0,.22,.61,1],[0,.08,.55,1])
  if self.label in ('greet','last'):u=np.interp(u,[0,.22,.70,1],[0,.16,.76,1])
  z=(self.n-1)*u;i=min(int(z),self.n-2)
  return x[i]+(z-i)*(x[i+1]-x[i])
 def wrist(self,f,s,v):
  w=self.get(self.a[s],f);m=self.m[int(s=='L')]
  # direction of addressed hand is protected for face contacts
  goal=np.array(v)*(1-m)+m*w[:3]
  if self.label=='reach':goal[0]+=(-.105 if s=='R'else .138)*np.clip((f-20)/40,0,1)
  if self.label in ('lock','tether'):goal[0]+=(-.046 if s=='R'else .07)
  return goal,w[3:],m
