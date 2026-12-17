"""Turn motion BVH into a small point track for retargeting. No mesh or rig required."""
from pathlib import Path
import argparse
import numpy as np
from scipy.spatial.transform import Rotation
LABELS='pelvis spine neck head shoulder_L elbow_L wrist_L shoulder_R elbow_R wrist_R hip_L knee_L ankle_L toe_L hip_R knee_R ankle_R toe_R'.split()
CMU='Hips Spine Neck1 Head LeftArm LeftForeArm LeftHand RightArm RightForeArm RightHand LeftUpLeg LeftLeg LeftFoot LeftToeBase RightUpLeg RightLeg RightFoot RightToeBase'.split()
def parse(path,joints=CMU,skip=1):
 raw=Path(path).read_text('utf-8-sig')
 rig,motion=raw.split('MOTION',1)
 lines=motion.strip().splitlines()
 fps=1./float(lines[1].split(':')[-1])
 n=int(lines[0].split(':')[-1])
 if not 0<=skip<n-2: raise ValueError('Insufficient motion samples')
 stack=[];names=[];parents=[];offsets=[];channels=[];idx=0;count=0
 for st in rig.splitlines():
  field=st.strip().split()
  if not field:continue
  if field[0] in ['ROOT','JOINT','End']:
   names.append(field[-1].split(':')[-1] if field[0]!='End' else 'EndSite_'+str(idx))
   parents.append(stack[-1]if stack else -1)
   offsets.append([0]*3);channels.append([])
   idx=len(names)-1
  elif field[0]=='{':stack.append(idx)
  elif field[0]=='}':stack.pop()
  elif field[0]=='OFFSET':offsets[stack[-1]]=list(map(float,field[1:4]))
  elif field[0]=='CHANNELS':
   for channel in field[2:]:
    channels[stack[-1]].append((count,channel[0].upper(),channel.lower().endswith('rotation')));count+=1
 mat=np.fromstring(' '.join(lines[2:]),sep=' ',dtype=np.float64).reshape(n,count)[skip:]
 if not np.isfinite(mat).all():raise ValueError("Invalid sample")
 rots=[];poses=[]
 for i,node in enumerate(names):
  trans=np.tile(np.array(offsets[i],float),(len(mat),1));order='';ids=[]
  for k,ax,rot in channels[i]:
   if rot:order+=ax;ids.append(k)
   else:trans[:,'XYZ'.index(ax)]+=mat[:,k]
  R=Rotation.from_euler(order,mat[:,ids],degrees=True).as_matrix() if ids else np.broadcast_to(np.eye(3),(len(mat),3,3))
  p=parents[i]
  if p>=0:
   trans=poses[p]+np.einsum('nij,nj->ni',rots[p],trans)
   R=rots[p]@R
  rots.append(R);poses.append(trans)
 ids=[names.index(j) for j in joints]
 coords=np.stack([poses[i]for i in ids],axis=1)
 # Target scale is one unit from hip to ankle.
 scale=np.mean(np.linalg.norm(coords[:,10]-coords[:,11],axis=1)+np.linalg.norm(coords[:,11]-coords[:,12],axis=1))
 if not scale>0:raise ValueError("Invalid leg hierarchy")
 origin=coords[0,0,[0,2]].copy()
 floor=float(np.percentile(coords[:,[13,17],1],2.))
 coords/=scale;coords[:,:,[0,2]]-=coords[0,0,[0,2]]
 coords[:,:,1]-=np.percentile(coords[:,[13,17],1],2.)
 return dict(origin_xz=origin,floor_y=floor,leg_unit=scale,positions=coords.astype('f4'),rotations=np.stack([rots[i]for i in ids],axis=1).astype('f4'),fps=np.array(round(fps,3)),joint_names=np.array(LABELS))
def run():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('bvh',type=Path);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--skip',type=int,default=1,help='number of rest frames to discard')
 p.add_argument('--joints',nargs=18,default=CMU)
 a=p.parse_args();out=parse(a.bvh,a.joints,a.skip)
 a.out.parent.mkdir(exist_ok=True,parents=True)
 with a.out.open('xb') as f:np.savez_compressed(f,**out)
 print(a.out, out['positions'].shape,out['fps'])
if __name__=='__main__':run()
