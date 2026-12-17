本地光影比较与输出
==================

scripts/lighting.py 用轻量的胶片曲线、高光扩散和细颗粒，为短片预览四种克制的调色方向。它生成原片与各 look 的关键帧对照、亮度分布图和量化报告。可选 H.264 输出会保留原始视频帧率及原音轨时间线。

先比较原画、转场和片尾同一角色的眼白、发色、肤色暗面和轮廓线。检查两级赛璐珞阴影有没有糊成一团，浅色手写字有没有被光晕吃掉，平涂区域的颗粒会不会让停格看起来抖动。原稿已有完整色彩设计时可以保留原色。纸白插页、剪影、黑屏换气分开比较，避免让极端帧影响整段判断。

依赖
----

- Python 3.10 或更新版本
- NumPy
- OpenCV（cv2）
- imageio-ffmpeg

用法
----

    python scripts/lighting.py "D:/clips/source.mp4" --out "D:/clips/lighting-review"
    python scripts/lighting.py "D:/素材/海边段落.mp4" --out review --times 0.4 2.1 4.8 --look amber --strength 0.55
    python scripts/lighting.py source.mp4 --out review --times 0.4 2.1 4.8 --reference palette.mp4 --reference-times 1.3 2.7 5.4
    python scripts/lighting.py source.mp4 --out graded --look rain --strength 0.6 --render

使用新的空输出目录。Windows 中支持中文和空格路径。默认强度为 0.6。可用 look 为 neutral-film、rain、amber 和 print。预览图总会展示原图和四种 look，--look 只选择实际成片使用的 look。--render 未开启时只写预览、分布图和报告，不生成处理后的视频。

对照方式
--------

有 --times 时逐个取最近的可解码视频帧，省略时按视频时长选择四个有代表性的时间。参考片帧数由 --reference-times 指定，数量需与 clip 采样时间一致。若省略 --reference-times，工具会沿用 clip 的时间并按参考片时长取最近帧。每页最多四个时间点，原图、四种调色、参考帧横向并列，短片长径和帧内容不裁切。

输出文件
--------

- comparison_001.jpg 等关键帧联系图，每行是一组时间码与六幅对照图，没有参考片时为五幅。
- tone-distribution.jpg，聚合采样画面的亮度分布曲线。
- tone-report.json，记录实际帧尺寸、帧率、采样帧、亮度百分位、高光比例、阴影比例、可见区域饱和度、Lab 中位数和 32 桶亮度分布。提供参考片时，同时列出与参考的亮度中位数及饱和度差。
- 开启 --render 后生成 graded_clip.mp4，采用 H.264、yuv420p，使用原片的时间线上音轨并以 AAC 写入。视频逐帧顺序解码，输出帧率与解码器报告的源帧率一致。

四种色调
--------

- neutral-film 用柔和肩部保留亮部过渡，色彩接近中性。
- rain 在较暗部分轻微增加蓝绿倾向，保留肤色和灯光的中性层次。
- amber 只在中高亮范围增加暖意，暗部不整体染黄。
- print 轻微抬黑位、压亮部，保持中间调有层次。

高光光晕由阈值筛出的亮部产生，颗粒强度很低，并随亮度变化。四种方向都没有全屏紫色罩层或硬裁切。工具以整体亮度估算调色，不能识别人物皮肤或头发遮罩。预览和报告因此是统一的影调参考。颜色分位描述采样帧的测量结果，不是该工具强制复制的参考值。建议先看联系图与参考影片一起对照，再用 --render 输出完整结果。

边界
----

- --times 与 --reference-times 使用秒，必须为有限的非负值，参考时间数量须与 clip 时间数一致。
- 色调图只汇总选定时间点。它适合比较总体影调，不证明每个镜头的局部颜色一致。
- 有音轨时使用原视频的第一个音频流。音频用 AAC 写入，若声音比视频短，会补静音到画面结束。无音轨的草剪保持静音。工具不会裁切画面、调整构图或移动镜头。
- 音画同步依赖输入文件自身时间线。对可变帧率源，输出按 imageio-ffmpeg 报告的帧率重新定速，运行后请在最终编辑环境中核对时长和同步。
