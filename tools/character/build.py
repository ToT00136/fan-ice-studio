from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from chosen import *
atlas()
skip_loose_marks()
contour()
head()
for i in [4,5]:hair(mats[i])
for i in [0,1]:fabric(mats[i])
hands(mats[6])
bell(mats[7])
for mat in mats:
 for node in mat.node_tree.nodes:
  if node.label in ('细排线','颊线','局部网点','阴面印刷','发尾网点','红晕网') and node.type=='MIX_RGB':
   for link in list(node.inputs[0].links):mat.node_tree.links.remove(link)
   node.inputs[0].default_value=0.
cam=bpy.data.objects.new('Portrait',bpy.data.cameras.new('Portrait'))
S.collection.objects.link(cam)
S.camera=cam
cam.location=(0,-3.3,2.25)
cam.rotation_euler=(V((0,0,2.13))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=58
S.view_settings.view_transform='Standard'
S.view_settings.look='None'
S.render.film_transparent=True
S.render.image_settings.color_mode='RGBA'
S.frame_set(72)
S.render.filepath='//output/'
bpy.ops.wm.save_as_mainfile(filepath=str(orig.with_name('cel.blend')),compress=True,copy=True)
