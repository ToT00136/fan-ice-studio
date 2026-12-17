# 在同一个镜头表上接入场景、表演和声音

把本地最终混音和镜头表放在项目里。调用 `mv.py direct plan.json --out prepared` 检查素材，读取动作，输出贴图三通道与斜光小样、绑定清单和 `pulse/env.npy`。工具不会执行镜头表里的外部命令。输出目录用本次工程的新目录。

```json
{
  "title": "窗边",
  "bpm": 96, "offset_sec": 0, "fps": 60, "duration_sec": 10,
  "audio": "mix.wav",
  "surfaces": [{"name":"oak","color":"oak.jpg","normal":"oak_nor_gl.jpg","arm":"oak_arm.jpg"}],
  "resources": ["body.bin", "mist.png"],
  "motion": {"idle": "idle.npz"},
  "events": [
    {"span":[3,6],"kind":"type","surface":"window","depth":"behind","phrase":"RAIN"},
    {"span":[7,11],"kind":"pose","clip":"idle","gesture":"手离开窗沿，低头"}
  ],
  "shots": [
    {"name":"窗沿","beat":0},
    {"name":"玻璃","beat":8,"transition":"反射","transition_beats":1.1,"note":"雨滴接到反光"}
  ],
  "look_sec":[1,5,8]
}
```

路径相对 JSON 所在目录。输入音乐为 PCM WAV，`duration_sec` 与剪辑后音轨误差至多一帧。事件的 `span` 和 `shots.beat` 都是拍，`look_sec` 是秒。准备阶段可暂时省略音频或其他分组，加载器只处理已登记项。镜头表是共享的制作资料，需要在渲染器中实现对应物体和表演。

将技能的 scripts 目录加入 Python 导入路径后，使用 `from studio import Studio, smooth_rig, motion_report`。创建 `plan=Studio('plan.json','prepared/pulse')`，以 `plan.energy(b)` 获取低中高频包络，`plan.active(b,'type')` 获取当前文字事件和进度，`plan.motion('idle')` 返回关节位置和采样率。`plan.arrays(ctx)` 向 ModernGL 上传颜色、切线空间法线、AO/粗糙度/金属度三组纹理数组，层号同 materials.jpg。只有颜色图按 sRGB 解码，法线用 OpenGL 方向。使用各零件局部坐标计算 UV，将贴图尺度和家具、织物或五金的实物尺寸对齐。几何动画的铰链编号与材质层号分开传递，同一扇门上的木板、玻璃、铰链可共用转轴。

## 由材质小样到成片

- 在正式机位取一帧，对照有无贴图的渲染，查看光泽是否随粗糙度和法线改变。角色转身时纹理要跟着头发与衣料。玻璃分开杯外壁、内壁、厚底、液面和弯月面。晶体主光条应随环境反射移动。
- 动捕转换后做骨架重定向，`smooth_rig(frames,sigmas)` 接收 帧×骨骼×4×4，按每个关节所需的帧宽滤波，固定接触目标放在滤波之后。用 `motion_report(poses,fps)` 定位最快关节，再回看该处的手指、袖口和视线。曲线平滑也可能存在穿模。
- 把歌词送进道具局部 UV，或把字网格放入人物后方再由深度测试遮挡。先完全读得出关键词，再允许字碎开、折叠、穿过人物或随景片移动。重复句改变载体、行数、景深或语义。用前后镜头中真实的形状和速度匹配，不让装饰替人物宣布决定。
- 现实与回忆各有自己的表演轨和灯光。回忆中的人物用独立摄影机渲染到活动画面，带透视和反光。开放结局从源头取消确认操作、结果台词、胜负章、单选亮灯及单方面的接触。核听尾句的最后一个音，实际输出视频检查混音尾部与画面尾部。
- 成片调用 `mv.py direct plan.json --movie movie.mp4 --out checked --index review.html` 串起解码、亮度分析和可循环浏览的转场索引。索引与 MP4 放在同一目录。详细动作、素材、拍点、灯光的单项操作仍见 SKILL.md。

## 看清贴图有没有进入画面

保存相同一帧、相同光照、相同曝光的两张 JPEG。用 `material_view.mean_maps(ctx, maps)` 临时替换材质三组 RGB8 数组，将每一层颜色和 ARM 改为层平均值，将法线归正，再重新绘制。归还原始纹理后再出片。不要修改源贴图。比较的是贴图细节的影响，程序蚀刻、物体轮廓和灯光会同时保留。

把 `[{"title":"吧台","full":"oak.jpg","mean":"oak-flat.jpg"}]` 写成 pairs.json，图片路径相对此文件。给上面的回看命令追加 `--compare pairs.json`，会将可拖动的材质对照嵌入转场页。对已经做好的干净索引也能直接调用 `material_view.augment(review, pairs)`。
