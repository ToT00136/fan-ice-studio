# 两路动态画面与按拍合成

## 本地视频

在工程中建立 JSON，按时间排列 shots。文件和音频路径相对于这份 JSON。使用恒帧率本地视频，照片先在三维场景中完成运镜。每路视频由中心裁切适配输出宽高比，再从 in_sec 开始按原速取帧。采用显式音轨 audio，不混入镜头本来的声音。省略 audio 时输出静音，音轨过短会提前结束。

~~~json
{
  "size": [1080, 1080], "fps": 60,
  "duration_sec": 4, "audio": "music.wav",
  "bpm": 120, "offset_sec": 0,
  "shots": [
    {"file": "a.mp4", "in_sec": 0, "focus": [0.54, 0.56]},
    {"file": "b.mp4", "in_sec": 0, "beat": 4, "transition": "eye", "transition_beats": 2, "focus": [0.5, 0.5]}
  ]
}
~~~

执行 `python scripts/mv.py edit score.json --out movie.mp4`。GPU 需要 OpenGL 4.3。首镜从第 0 秒起。后续镜头的 beat 是转场中心，transition_beats 是整个重叠长度，0 即硬切，缺省为 1 拍。上例的第 4 拍在第 2 秒，转场区间为 1.5 至 2.5 秒。两段各需 2.5 秒源画面。in_sec 指源片进入重叠区时的秒数。过渡区不能相互重叠，源片不够会给出缺失区间。手工校准动作可调 in_sec。输出宽高取正偶数，默认 1080 方形、60 fps。

focus 是镜头的归一化匹配点，左下为 [0,0]，右上为 [1,1]。它适用于眼睛、门缝、雨滴等。中间镜头的 focus 同时参与进出两次转场。需要不同进出位置时直接调用渲染接口。

## 转场选择

| 可用名称 | 用法 |
|---|---|
| dissolve | 轻柔叠化。适合句尾或同构图 |
| clock、carousel、dial | 圆形刻度、旋转灯、反向收回圆心。检查两边圆心和转向 |
| window、carriage | 相反方向掠过的车窗，适合水平动线 |
| eye、drop、reflection | 眼部高光推入、水波折射、带旋转的镜面水波 |
| canopy、steam | 伞骨展开、雾气上移。优先有道具或烟雾的场景 |
| jamb、gate、rail | 门框合拢、光缝打开、沿斜向轨道扫过 |
| twins | 双色双人物的回转分界。先在两段素材中对齐脸和视线 |
| prism、shard | 扇形镜片、细分碎面。适合重拍和音色改变 |

## 直接用于三维渲染

`cine.Blend(ctx)` 只初始化一次。把两侧镜头在同一时间各渲一帧，保存在 sRGB 纹理，向不同的目标帧缓冲写入。切换前处理好镜头内的景深与文字。最后一层统一做编码。混合器更改当前帧缓冲和纹理单元 0、1 的绑定，并关闭深度测试与混合，下一次场景渲染要显式恢复状态。

~~~python
from cine import Blend, choice
blend = Blend(ctx)
cuts = [(4, .8, "eye"), (8, 1., "gate")]
i, k, p, mode = choice(beat, cuts)
if i == k:
    render(i, beat, target)
else:
    render(i, beat, outgoing_fbo)
    render(k, beat, incoming_fbo)
    blend.draw(outgoing_tex, incoming_tex, target, p, mode,
               focusA=(.53,.52), focusB=(.48,.51))
~~~

`choice` 接收按时间排序的三元组。第二个值是半宽，与 JSON 的全宽区别开，中心和半宽可以同用拍或同用秒。入口与出口之间使用三次平滑进度。过渡时别把尾帧定住，人物和景物都要继续动。连续检查开始、中点、结束和恢复首帧，再给镜头定长。


## 本地循环回看

执行 `python scripts/mv.py index movie.mp4 --score score.json --out review.html`。把 HTML 与 MP4 放在同一目录。页面内有转场缩略图、前后动作、原速、半速和四分之一速回看。打开时如果视频改了名字，点“选择本地视频”。HTML 只内嵌缩略图和注释，不上传文件。

可以沿用剪辑 JSON，额外给镜头写入 `name`、`note` 和可选的 `poster_sec`。也可以仅提供给索引使用的拍点表，示例在 [cue-example.json](../assets/cue-example.json)，不包含视频和音乐。该表记录《末班车》的拍点、动作意图和 16 个接点，不含各镜头的源素材路径。直接重新剪辑还需补齐 file、in_sec 和音轨。手工改变过视频时长后，要同步修订页面的拍点表。

