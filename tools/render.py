"""Render a Blender scene without modifying the input. Optional stepped colour for opaque Principled materials."""
import argparse,sys,bpy
from pathlib import Path
from mathutils import Vector
p=argparse.ArgumentParser()
p.add_argument('--frame',type=int)
p.add_argument('--width',type=int,default=960)
p.add_argument('--samples',type=int,default=8)
p.add_argument('--cel',action='store_true')
p.add_argument('--output',default='local/preview.png')
p.add_argument('--save-copy')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
s=bpy.context.scene
s.frame_set(s.frame_current if args.frame is None else args.frame)
if not s.camera:
    raise RuntimeError('Assign an active camera before rendering')
if args.cel:
    for m in bpy.data.materials:
        if not m.node_tree:continue
        t=m.node_tree
        out=next((n for n in t.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None)
        if not out or not out.inputs[0].links:continue
        shader=out.inputs[0].links[0].from_node
        if shader.type!='BSDF_PRINCIPLED' or shader.inputs['Alpha'].is_linked or shader.inputs['Alpha'].default_value<.999 or shader.inputs['Transmission Weight'].default_value>.01:continue
        def node(kind,x,y):
            n=t.nodes.new('ShaderNode'+kind)
            n.location=(out.location.x+x,out.location.y+y)
            return n
        g=node('NewGeometry',-1120,-640)
        light=node('VectorMath',-900,-640)
        light.operation='DOT_PRODUCT'
        light.inputs[1].default_value=Vector((-.48,-.62,.66)).normalized()
        t.links.new(g.outputs['Normal'],light.inputs[0])
        ramp=node('ValToRGB',-680,-640)
        ramp.color_ramp.interpolation='CONSTANT'
        marks=ramp.color_ramp.elements
        marks[0].color=(.32,.25,.48,1)
        marks[1].position=.62
        marks[1].color=(1.,.94,.89,1.)
        marks.new(.12).color=(.69,.62,.81,1.)
        t.links.new(light.outputs['Value'],ramp.inputs[0])
        dye=node('MixRGB',-390,-640)
        dye.blend_type='MULTIPLY'
        dye.inputs[0].default_value=1.
        base=shader.inputs['Base Color']
        if base.is_linked:t.links.new(base.links[0].from_socket,dye.inputs[1])
        else:dye.inputs[1].default_value=base.default_value
        t.links.new(ramp.outputs[0],dye.inputs[2])
        emit=node('Emission',-175,-640)
        t.links.new(dye.outputs[0],emit.inputs[0])
        t.links.new(emit.outputs[0],out.inputs[0])
    s.view_settings.view_transform='Standard'
    s.view_settings.look='None'
s.render.engine='CYCLES'
s.cycles.device='CPU'
s.cycles.samples=args.samples
s.cycles.use_denoising=True
s.render.resolution_percentage=100
s.render.resolution_x=args.width
s.render.resolution_y=round(args.width*9/16)
s.render.image_settings.media_type='IMAGE'
s.render.image_settings.file_format='PNG'
dest=Path(args.output).resolve()
dest.parent.mkdir(parents=True,exist_ok=True)
s.render.filepath=str(dest)
if args.save_copy:
    target=Path(args.save_copy).resolve()
    if target.exists():raise FileExistsError(str(target))
    target.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,copy=True)
bpy.ops.render.render(write_still=True)
