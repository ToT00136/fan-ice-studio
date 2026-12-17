# 一份表完成作画、试剪、出片和回看

## 直接试包内示例

以下命令以技能目录为起点。实际工作中将 `scripts/mv.py`、示例 JSON、项目输入和输出换成相应路径即可。路径有空格时加双引号。用已有兼容的 Python 3.10+。如需安装，使用工程虚拟环境和[依赖清单](../scripts/requirements.txt)，不需要 GPU、三维软件、付费服务或外部模型。

~~~sh
python -B -X utf8 scripts/mv.py doctor
python -B -X utf8 scripts/mv.py pencil assets/letter/plan.json --out work/acting --width 640
python -B -X utf8 scripts/mv.py direct assets/letter/plan.json --out work/sample --render
~~~

打开 `work/sample/review.html`，将它和同目录的 `movie.mp4` 一起保留。点击镜名，从入口略早处循环。前后帧按钮会暂停并近似定位。需要精确核对画稿时以 `frame` 命令和解码帧为准。[手书实例](../assets/letter/plan.json)依赖整个 letter 目录。要改时复制整目录到新项目。作画单的第一列对应文件编号，逐帧稿还可直接查看 [B 镜曝光表](../assets/letter/B-timing.csv)。[作画过程](acting.md)说明怎样把角色单独试映和成片对照。

一枚绘歌词 PV 可换用 [demo/plan.json](../assets/demo/plan.json)。它的主人公始终是同一张图。对这张表运行 pencil 时，纸面会提示各段缺少人物换画。

另有[竖版《等风来》](../assets/demo/vertical.json)。把命令中的文件改成 `assets/demo/vertical.json`，输出改为 `work/vertical`，会得到三秒静音草剪。同一张图分别取人物与灯塔，第 24 帧切换，跨镜的三个字按第 17、25、33 帧出现。这个例子适合核对换景时文字有无被清空。

- `direct --paper` 仅用标准库。图片尚未画完也能导出表格。图片清单 `assets` 用 Pillow。
- 合成与分镜板使用 Pillow、NumPy、OpenCV 和 imageio-ffmpeg。已装可用 cv2 时无需另装第二种 OpenCV。只有 `beats` 另用 SciPy。各工具可单独执行 `--help`。
- 文字层优先采用指定的字体文件，未指定时尝试本机常见中文字体。找不到时填写本地字体路径。同一工程换机时检查字体、字宽和字形。包内不分发字体。

## 静态插画与合成格式示例

在项目目录新建 `plan.json`。下面的最小例子只需要同目录的 `main.png`，输出四秒静音画面。单张成图可用 `frame`，无需先导出视频。

~~~json
{
  "size":[1280,720], "fps":24, "duration_sec":4,
  "assets":{"A":"main.png"},
  "shots":[{"name":"窗边","src":"A"}]
}
~~~

在同一目录放好最终混音后，顶层加入 `"audio":"mix.wav"`，并把时长改到音画一致。音频会解码核对，长度差超过一帧时停止编码，避免把错版歌曲自动截短。要用一段音乐时，先在项目副本里剪好目标段，再分析拍点。无音轨时不要写 audio。不会自动加示例配乐。

图片、字体、音频、timing 路径相对 **plan.json**。输出路径相对当前命令目录。示例命令中的 `mv.py` 代表技能目录下的 `scripts/mv.py`。各次运行给新路径，保留人工改过的表和旧成片。

~~~sh
python -B -X utf8 mv.py direct plan.json --out paper --paper
python -B -X utf8 mv.py direct plan.json --out board
python -B -X utf8 mv.py direct plan.json --out rough --width 640 --render
python -B -X utf8 mv.py frame plan.json --at 1.25 --out cover.png --clean
python -B -X utf8 mv.py edit plan.json --out final.mp4
python -B -X utf8 mv.py index final.mp4 --score plan.json --out review.html
~~~

| 产物 | 要看什么 |
|---|---|
| art.csv | 画号、文件存在性、使用镜头、作画说明、参考和署名。文件存在不等于画面合格 |
| shots.csv | 每个镜头的声音、焦点、切点帧和秒、入转和出转、画号、文字和备注 |
| exposure.csv | 每层各次换画或增字的全片起止帧、持帧数。只记图和词，不推断它们是否被遮挡 |
| board_001.jpg 等 | 每镜选一张代表画，附绝对帧和秒。默认取不含前后过渡的中间帧 |
| movie.mp4、review.html | 加 `--render` 后另出 H.264 视频与本地索引，指定混音时音轨为 AAC。小宽度试剪不改变帧数 |

CSV 用于查看、分工和交流。要影响合成，需把改动写回 JSON。脚本按数据读表，不执行备注里的命令。

## 时间坐标

所有帧号和拍号从 **0** 起。区间均含首帧、不含止帧。`[6,10]` 恰好占 6、7、8、9 四帧。

| 字段 | 基准及规则 |
|---|---|
| `size`、`fps`、`duration_sec` | 宽高均为正偶数，默认 1280×720。帧率为正整数，默认 24。时长必填，总帧数为 round(时长×fps) |
| `bpm`、`offset_sec` | 恒速时，第 b 拍的绝对帧为 round((offset_sec + 60×b/bpm)×fps)。对每个点单独取整，避免累积漂移 |
| `timing` | 可填 `"pulse/timing.json"` 读取 beats 输出的速度与偏移。手填 bpm、offset_sec 各自优先。自动分析只供候选 |
| `beat_times_sec` | 变速时手填逐拍绝对秒数组，如 `[0.15,0.64,1.19,1.73]`。它优先于恒速网格，首项是第 0 拍，分数拍线性插值，禁止越界 |
| 镜头的 `beat`、`sec`、`frame` | 切点中心，三选一。首镜可省，固定从全片第 0 帧开始。弱起可以单独成为首镜 |
| 层的 `frames` | 相对本镜可见首帧，含入转。顶层 overlays 相对全片第 0 帧 |
| 层的 `span_sec`、`span_beats` | 两者都从全片计算。与 frames 三选一。省略表示占满本镜或全片。跨镜的层放 overlays |
| `keys`、`words` | 都从图层自身开始计帧。镜头 camera 从本镜可见首帧计帧。poster_frame 使用全片绝对帧 |

## 画号、镜头和图层

**画稿**　顶层 `assets` 把画号映射到文件名或对象，例如 `"E2":{"file":"eyes/closed.png","brief":"完全闭眼，保留上睫毛","ref":"E0 眼角坐标","source":"自绘"}`。用静态、已导出的普通图片。动画 GIF 或 WebP 先导出独立画稿。PSD、CLIP、KRA 保留为源工程，另导同画布透明 PNG。用 `assets` 子命令找图后，把选中的图片登记到此处。

**镜头**　`shots` 按时间排列，`name` 最好各不相同。`section` 标段落，`cue` 记声音，`lead` 记先看哪里，`note` 写表演意图。可选 `background` 使用十六进制色。只放一张整图可用 `src` 简写。要调整构图、添加差分或文字，把简写换为从后向前的 `layers` 数组。顶层 `overlays` 同格式，所有转场完成后再叠加。

**人物试映标记**　镜头内的整幅人物稿、身体与眼口差分都能加 `"role":"actor"`。独立的摄影效果、字效与背景不加。更多细节见[角色试映](pencil.md)。已有画稿文件夹可用 [sequence](sequence.md) 直接生成计划。

**每层选一个内容字段**。下面各行都是单独的图层例子。

| 用途 | JSON | 时间行为 |
|---|---|---|
| 单幅 | `{"src":"A","fit":"cover"}` | 整层显示同一文件 |
| 替换画 | `{"cels":[["E0",6],["E1",2],["E2",3],["E1",2],["E0",5]]}` | 每项为画号和持帧数。非循环时最后一张停到层结束，合计不能超长。加 `"loop":true` 按整组重复并在层尾截断 |
| 整行字 | `{"text":"等风","px":64,"color":"#fff5dc","at":[0.3,0.4]}` | 一层一行或一列。随镜内前景遮挡 |
| 按词显现 | `{"words":[[0,"等"],[8,"风"]],"spacing":6}` | 按整行预留位置，第 8 帧补第二词。更多见[歌词编排](lyrics.md) |

文字可设 `font`、`px`、`spacing`、`vertical`、`stroke`、`stroke_color`。字体路径可以在顶层统一设置。字号、描边、字距均按原计划像素。直排为逐字正立。复杂字形与特殊字效用独立字稿。`--clean` 隐藏 text 与 words 层，不会从图片像素中消字。

**摆放**　左上为 [0,0]，右下为 [1,1]。`anchor` 是源图上的定位点，`at` 是此点落在画面上的位置，默认都居中。图片 `fit` 默认 cover 铺满，可选 contain 完整容纳或 native 按源像素。`scale` 乘在适配倍率上。`angle` 顺时针度数。`opacity` 为 0 到 1。`fade:[入帧数,出帧数]` 在层两端渐变。平移和旋转不自动补边。

**运动**　用 `keys` 替代 at、scale、angle、opacity 四个静态字段。每项为 `[局部帧,x,y,缩放,顺时针角度,不透明度]`，后两项可依次省略，默认 0 度、完全不透明。首末关键帧外保持对应值。`ease` 默认 linear，可选 smooth 缓入缓出、hold 直接跳位。镜头的 `camera` 与 keys 同格式，围绕场景中心对所有镜内层一起变换，默认平滑。眼口与身体需要一起移时优先用 camera。

**露边检查**　cover 先适配画布，再做位移。比如横画裁竖版时，高度常已用满，单改纵向 at 就会露出底色。只需左右取景时让 anchor 和 at 的 y 相同，或补底、适当增加 scale。命令末尾的 warnings 提示已绘制帧中的字框出画和底层 cover 未铺满四角，不检测透明破洞、脸或手被裁切。仅出分镜板时只检查代表帧。

~~~json
{
  "name":"看向门口","sec":2,"transition":"dissolve","transition_frames":8,
  "camera":[[0,0.5,0.5,1],[35,0.51,0.49,1.06]],
  "layers":[
    {"src":"room"},
    {"src":"body"},
    {"cels":[["E0",10],["E1",2],["E2",3],["E1",2],["E3",8]]},
    {"src":"curtain","keys":[[0,0.5,0.5,1.2],[30,0.45,0.5,1.2]],"ease":"smooth"}
  ]
}
~~~

上例是一条插入已有 shots 的镜头。预留足够时长并先登记全部画号。若在 24 fps 下接入，第 48 帧是切点，44–51 帧两镜同时存在，局部第 10 帧落在绝对第 54 帧。

**接镜**　入镜的 `transition` 默认为 cut。dissolve 叠化，wipe 从左向右，iris 从屏幕 `focus` 向外打开，matte 由该镜的 `matte` 画号指定黑先白后的灰度图，按成片比例准备不透明蒙版。非硬切需 `transition_frames` 至少 2 帧。区间起点为中心帧减去过渡长度的一半向下取整，终点为起点加长度。相邻过渡间留独立画面。换画处不要用叠化掩盖人物定位错误。

## 看成片

导出后用 [inspect](inspection.md) 核对实际帧数、关键动作和末帧，听成片而非仅听原曲。索引的时间来自工程。若外部软件重新改过时间线，先修正表格再建索引。需要调色时先对照[试色](lighting.md)，以人物肤色、阴影分界与线稿为准。工具不会判断人设一致、字幕错字、口型语义、接触关系或结尾情绪，仍需按真实画面回看。
