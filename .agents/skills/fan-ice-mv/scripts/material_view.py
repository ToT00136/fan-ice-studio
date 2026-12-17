"""Compare the same angle and pose with real maps or their per-layer mean."""
import base64, html, json
from pathlib import Path
import numpy as np
def mean_maps(c,maps):
    """Build inexpensive RGB proxies for color, normal and ARM texture arrays.
    Preserve per-layer color and average packed response, use a flat tangent normal.
    Keep the originals alive and restore them before production rendering.
    """
    if len(maps)!=3:raise ValueError('Expected color, tangent normal and ARM')
    result=[]
    for i,t in enumerate(maps):
        w,h,d=t.size
        if t.components!=3 or t.dtype!='f1':raise ValueError('Expected RGB8 arrays')
        if i==1:
            mean=np.tile(np.array([128,128,255],np.uint8),(d,1))
        else:
            pixels=np.frombuffer(t.read(alignment=1),np.uint8).reshape(d,h,w,3)
            mean=np.rint(pixels.mean(axis=(1,2))).astype(np.uint8)
        data=np.broadcast_to(mean[:,None,None,:],(d,4,4,3)).copy()
        m=c.texture_array((4,4,d),3,data)
        m.repeat_x=True;m.repeat_y=True;m.build_mipmaps()
        result.append(m)
    return result
def augment(review,config):
    """Embed same-camera JPEG pairs directly into the normal transition index."""
    target=Path(review)
    spec=Path(config)
    pairs=json.loads(spec.read_text('utf-8-sig'))
    content=target.read_text('utf8')
    if 'id="material-review"' in content:raise ValueError('Use an unmodified index')
    def img(n):
        b=(spec.parent/n).read_bytes()
        if b[:2]!=bytes([255,216]):raise ValueError('Use .jpg for each pair')
        return 'data:image/jpeg;base64,'+base64.b64encode(b).decode()
    slides=[]
    for p in pairs:
        title=html.escape(str(p['title']))
        slides.append(f"""<article class="materials"><h3>{title}</h3>
<div class="scrub" style="--pos:48%">
<img alt="使用原始贴图" src="{img(p['full'])}"><img class="mean" alt="按层平均" src="{img(p['mean'])}">
<i></i><input aria-label="{title}的分界位置" type="range" min="0" max="100" value="48" oninput="this.parentElement.style.setProperty('--pos',this.value+'%')"></div></article>""")
    piece="""<section id="material-review"><style>
#material-review{margin:34px 0 13px;border-top:1px solid var(--line);padding:21px 0 11px}
#material-review p{font-size:14px;margin:6px 0 9px;color:var(--mute)}
#swatches{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(290px,100%),1fr));gap:19px}
.materials h3{margin:.6em 0;font:600 15px/1.55 "Microsoft YaHei UI",sans-serif;color:var(--brass)}
.scrub{position:relative;overflow:hidden;isolation:isolate}
.scrub img{display:block;width:100%;height:auto}
.scrub .mean{position:absolute;inset:0;clip-path:inset(0 calc(100% - var(--pos)) 0 0)}
.scrub input{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:ew-resize;touch-action:pan-y;margin:0}
.scrub i{position:absolute;left:var(--pos);top:0;bottom:0;width:1px;box-shadow:0 0 2px #111;background:#ffe1b5}
.scrub i:after{content:"↔";position:absolute;top:50%;left:-15px;border-radius:50%;height:31px;width:31px;background:#ffe1b5;color:#251529;line-height:30px;text-align:center;font-style:normal}
.scrub:focus-within{outline:2px solid var(--brass)}
</style><h2>同机位材质对照</h2><p>拖动分界线，左侧用各材质的平均色和平面法线，右侧用原始贴图。两侧的模型、灯光、表演和镜头相同。</p>
<div id="swatches">""" + ''.join(slides) + '</div></section>'
    if '</main>' not in content:raise ValueError('Expected an index made by mv.py')
    target.write_text(content.replace('</main>',piece+'</main>',1),'utf8')

