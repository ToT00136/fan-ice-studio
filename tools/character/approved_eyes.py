from init import *
from outlines import col
from math import pi
def prop(g,idx):
 node=g.n('Value')
 nm=next(k for k in face.keys() if k.startswith('%02d'%idx));node.label=nm
 dr=node.outputs[0].driver_add('default_value').driver;dr.type='SCRIPTED'
 v=dr.variables.new();v.name='p';v.targets[0].id=face;v.targets[0].data_path='["'+nm+'"]';dr.expression='p'
 return node.outputs[0]
def newiris(G):
 for m in bpy.data.materials:
  if not m.name.startswith('原画虹膜'):continue
  g=G(m);red='玫红' in m.name;s=1. if red else -1.
  tex=next(n for n in m.node_tree.nodes if n.type=='TEX_IMAGE'and n.label.startswith('原图虹膜'))
  x,_,z=g.split(next(n for n in m.node_tree.nodes if n.type=='TEX_COORD').outputs['Object'])
  # Work in head coordinates so the two source eyes retain their identity in every camera.
  px=g.sub(g.mul(x,1/.0001524),437.*s)
  py=g.mad(g.sub(2.47659,z),1/.0001524,-886.)
  lookx=prop(g,1);looky=prop(g,2);small=prop(g,3);near=prop(g,4);soft=prop(g,7);smile=prop(g,8);dark=prop(g,19)
  dx=g.sub(px,g.mad(lookx,74.,g.mul(near,-12.*s)))
  dy=g.add(g.add(py,g.mul(looky,63.)),g.add(g.mul(soft,-70.),g.mul(smile,40.)))
  mag=g.mad(small,.091,.959)
  u=g.mul(dx,mag);v=g.mul(dy,mag)
  a=g.mul(u,1/193.);b=g.mul(v,1/234.)
  d=g.add(g.sq(a),g.sq(b))
  full=g.step(d,1.115,1.080)
  inner=g.step(d,.941,.912)
  vec=g.n('CombineXYZ','原画眼神 · 保持画册的十字和高光')
  g.input(vec,0,g.mad(u,1/2048,(1446 if red else 602)/2048))
  g.input(vec,1,g.mad(v,-1/2048,1168/2048))
  im=g.n('TexImage','原画虹膜重新取样');im.image=tex.image;im.interpolation='Linear';g.input(im,0,vec.outputs[0])
  painted=im.outputs[0]
  rr,gg,bb=g.split(painted)
  high=g.step(gg,.853,.92)
  shade=g.step(b,.075,-.43)
  if red:
   iris=g.mix(.73,painted,'fe5d80')
   iris=g.mix(g.mul(shade,.31),iris,'b01851')
   eyeDark=g.step(rr,.35,.043)
   iris=g.mix(eyeDark,iris,'320f26')
   iris=g.mix(g.step(gg,.24,.51),iris,'ffd7e2')
   iris=g.mix(high,iris,'fff7f7')
   iris=g.mix(g.mul(g.step(d,.936,.951),g.step(gg,.81,.62)),iris,'2d1425')
   # gentle multiply for the dark beat, preserving the broad reflected cap
   iris=g.tint(iris,'f33676',g.mul(g.mul(.46,dark),g.sub(1,high)))
  else:
   cross=g.mul(g.step(gg,.235,.71),g.step(d,.67,.57))
   iris=g.mix(cross,'2c222a','fff5ed')
   iris=g.tint(iris,'645062',g.mul(.18,shade))
  paper=g.mix(g.step(py,186.,-205.),'d3c4c5','c3b2b6')
  paper=g.tint(paper,'866275',g.mul(dark,.143))
  iris=g.mix(inner,'140e19',iris)
  c=g.mix(full,paper,iris,'墨色虹膜边缘')
  g.finish(c)
