import bpy,numpy as np,sys,os,math
from mathutils import Vector as V,Matrix
from pathlib import Path
R=Path(__file__).resolve().parent
orig=R.parents[1]/'local/rig/acting.blend'
sys.path.insert(0,str(R.parent/'performance'))
from cuda import cuda
bpy.ops.wm.open_mainfile(filepath=str(orig));bpy.context.preferences.filepaths.save_version=0
S=bpy.context.scene
rig=next(x for x in S.objects if x.type=='ARMATURE'and x.name.startswith('01 梵'))
actor=next(x for x in S.objects if x.type=='MESH'and x.name.startswith('梵 · Femme'))
face=next(x for x in S.objects if x.name.startswith('00   表情'))
main=actor.data
mats=list(main.materials)
read=lambda m,ty:next(nd for nd in m.node_tree.nodes if nd.type==ty)
def say(*a):print(*a,flush=True)
