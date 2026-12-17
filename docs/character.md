# 角色接入与渲染

## 准备输入

本项目使用 [xxxlan 的 Femme Soule over Lady Geist](https://gamebanana.com/mods/756994) 的本地导入工程。原条目标注 [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)。请自行准备有权使用的本地文件。仓库不提供游戏包、移植模型或改编角色下载。

将已导入的 Blender 底模放在 local/source.blend。使用绑定前版本，角色为首个网格，保留原骨架、蒙皮、活动 UV、8 个材质槽、原始顶点顺序和比例。移除无关装备。不要把模组压缩包直接改名，也不要使用已经执行过绑定的成品。其他 VRM 或 PMX 角色需要先改写拓扑分区、骨骼名和材质映射。

## 制作流程

在仓库根目录依次执行。中间工程保存在被 Git 忽略的 local 目录。重复执行会更新生成物，编辑过的工程请另存。

~~~sh
blender -b --factory-startup --python-exit-code 1 -P tools/rig.py
blender -b --factory-startup --python-exit-code 1 -P tools/character/build.py
blender -b --factory-startup --python-exit-code 1 -P tools/animate.py -- greet
blender -b "local/制作工程/梵/greet.blend" --python-exit-code 1 -P tools/render.py -- --frame 45 --width 1280 --output local/greet.png
~~~

1. 绑定阶段生成 local/rig/acting.blend。处理面部形态键、视线、眼睑、手腕 IK、手指、耳发尾动作和肩袖衔接。
2. 角色着色阶段生成 local/rig/cel.blend。使用独立的皮肤、虹膜、头发、布料和金属分色，关闭暗部网点和排线。保留底模脸部几何，不附项目私用的脸型雕刻数据。
3. 动作阶段读取 [表演曲线](../tools/score.py) 和 [轨迹映射](../tools/library.py)。按角色左右肩建立局部坐标系，分别混合腕部与肘部提示，手指、表情和耳发尾独立控制。摄影机按动作调整。
4. 输出阶段默认保留现有角色材质。按 F12 看单帧，按 Ctrl+F12 输出动画前先设好图像序列的目标目录。建议检查肩袖、交叠手指、脸侧轮廓和眨眼的中间帧。

可将 greet 替换为以下表演名，同时修改最后一行的文件名。

| 段落 | 表演 |
|---|---|
| 相识 | hello、greet、gesture、offer、promise |
| 迟疑 | glance、plead、breath、sidewait、reach、denial |
| 控制 | takeback、tether、shadow、lock、closecall、insist |
| 告别 | echo、letgo、last、empty |

## 调整

动作表以 0 到 100 表示镜头内的相对时间，实际动画以 24 fps 建立。先调 library.py 的取样范围、左右腕权重及镜像，再改 score.py 中的视线、表情、手势和相机曲线。运动曲线以三次插值和阻尼跟随计算。大幅改动角色比例后需要重新检查接触。

通用场景渲染脚本与专用角色绑定相互独立。已有角色和相机的普通 Blender 场景可以直接使用 tools/render.py 的 --cel 选项试渲。原生动画工具以 Blender 自带 Python 运行。外部合成脚本可用 python -m pip install -r requirements.txt 准备基础依赖。
