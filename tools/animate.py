from pathlib import Path
import sys,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from score import out
import drama
takes={x[0]:x for x in out}
name=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'greet'
if name not in takes:raise ValueError(list(takes))
drama.take_source()
drama.plan(*takes[name])
drama.S.frame_set(1)
drama.S.render.image_settings.color_mode='RGBA'
drama.S.render.film_transparent=True
bpy.ops.wm.save_as_mainfile(filepath=str(drama.DI/(name+'.blend')),compress=True,copy=True)
