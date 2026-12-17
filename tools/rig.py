import bpy,sys
from pathlib import Path
R=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'performance'))
import acting, seam
out=R.parent/'local/rig/acting.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,copy=True)
