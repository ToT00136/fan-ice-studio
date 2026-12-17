# 节拍与音乐线索分析

## 调用

    python scripts/rhythm.py "D:/music/track.mp3" --out "work/analysis-run-01"

脚本使用 imageio_ffmpeg 随附的 FFmpeg 解码常见音频或带音轨的视频。运行环境需要 numpy、scipy、imageio_ffmpeg。输入只在本机读取，输出只记录源文件名，不写入绝对路径。

--out 指向一个尚不存在的新目录。脚本拒绝覆盖已有目录，便于保留旧分析和人工标注。

## 手动节拍

    python scripts/rhythm.py "track.mp4" --out "work/analysis-run-02" --bpm 123 --offset 0

--bpm 和 --offset 可单独或一起指定。

- --bpm 指定手工节奏速度。省略时自动估计。
- --offset 指定拍点网格原点相对于片段起点的秒数。0 表示第一拍落在片段起点。省略时自动估计相位。负值表示节拍网格原点位于片段之前。
- timing.json 会同时保留实际使用值和自动检测值。

## 输出内容

- timing.json 包含 bpm、detected_bpm、offset_sec、beats_sec、速度候选、半速/双速备选、置信估计、强重音、段落变化候选和停顿区间。
- env.npy 是 (N, 3) 的 float32 数组，每秒 200 帧，依次为低频 30–200 Hz、中频 200–2000 Hz、高频 2000–6000 Hz。各频带分别压缩并归一到 [0, 1]，可用于光线、发光强度和材质参数。
- cues.csv 使用 UTF-8 BOM。每拍一行，并附加强拍、段落变化和停顿事件。另有歌词、动作、文字位置、镜头和转场等空栏供人工填写。

## 接入图片工程

在 plan.json 中填 `"timing":"pulse/timing.json"` 可以直接复用已经核准的 bpm 和 offset_sec。先听开头、中段与结尾的几个锚点。若整个片段同向错位，改 offset_sec。越到结尾偏差越大，检查速度和版本。局部变速时改用校准后的 beat_times_sec，或给镜头标绝对秒。工具导出的强重音不是唱词首音，动作常需要在落点前几帧就起势。

confidence、section_candidates、major_accents 都是音频特征推得的候选，不含语义理解或人工听审结论。短音频、稀疏节奏、自由节奏和长静音可能降低自动估计稳定性，建议用 --bpm 与 --offset 校正。

