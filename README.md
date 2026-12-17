# Fan ICE Studio

用 Blender 制作二次元赛璐璐角色动画和音乐短片。仓库收录《第10001次约会》制作中使用的场景、动作重定向、表情控制、分色着色、摄影、转场与动态排字工具。

[场景模型](models/)　 /　 [角色接入](docs/character.md)　 /　 [素材库](assets/)　 /　 [制作技能](.agents/skills/)　 /　 [渲染脚本](tools/render.py)

![万魔殿正面全景](docs/bar.png)

## 角色渲染

<img src="docs/portrait-a.png" width="49%" alt="吧台侧光"> <img src="docs/portrait-b.png" width="49%" alt="对侧近景">

<img src="docs/front.png" width="49%" alt="正面造型"> <img src="docs/profile.png" width="49%" alt="斜侧造型">

![玩家坐席看向吧台](docs/seat.png)

角色展示采用 [xxxlan 的 Femme Soule over Lady Geist](https://gamebanana.com/mods/756994) 导入版的独立造型渲染，原模型标注 [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)。这里只展示模型外观，仓库不提供角色模型下载。

## 场景与材质

<img src="docs/arches.png" width="49%" alt="拱柜和吧台"> <img src="docs/player.png" width="49%" alt="铜制留声机">

<img src="docs/watch.png" width="49%" alt="黄铜镂空怀表"> <img src="docs/keys.png" width="49%" alt="金银钥匙">

<img src="docs/tray.png" width="49%" alt="酒瓶、杯与托盘"> <img src="docs/glass.png" width="49%" alt="玻璃和酒液近摄">

以上为模型审阅阶段的独立静帧。展示用的酒标等贴图与公开工程内的占位材质有差异。

## 先渲染一张图

以下命令在仓库根目录执行。已测试 Blender 5.3.1。把 blender 换成你的 Blender 可执行文件路径即可。基础渲染走 Cycles CPU。

~~~sh
blender -b --factory-startup models/tavern.blend --python-exit-code 1 -P tools/render.py -- --cel --width 960 --samples 5 --output local/tavern.png
~~~

| 工程 | 内容 |
|---|---|
| [tavern](models/tavern.blend) | 贯通吧台、单人座位、拱柜、隔间与留声机 |
| [lock](models/lock.blend) | 交叉锁链和门口摄影机 |
| [keepsakes](models/keepsakes.blend) | 怀表、钥匙、相册等纪念物 |
| [glassware](models/glassware.blend) | 酒瓶、玻璃杯、酒液与展示机位 |
| [glove](models/glove.blend) | 第一人称白手套和袖口动画 |

公开工程中的画框、相片和酒标使用占位材质，可用自己的贴图替换。用 --frame 指定动画帧，用 --save-copy local/styled.blend 保存着色副本。--cel 对直接连接到输出的不透明 Principled 材质做三阶明暗分色，保留已有底色。透明、折射和自定义混合材质需要单独处理。

## 角色表演

[角色接入与渲染指南](docs/character.md) 介绍如何在本机生成角色绑定、赛璐璐材质与 21 种表演。仓库不含梵的模型、改编角色工程、游戏原画或歌曲录音。角色工具依赖特定模型的骨骼、材质槽和顶点顺序。场景试渲和材质浏览无需角色文件。

## 技能与素材

- [fan-ice-mv](.agents/skills/fan-ice-mv/SKILL.md) 包含音乐分析、运镜、转场、动态排版和成片检查。可使用 python .agents/skills/fan-ice-mv/scripts/mv.py --help 查看入口。
- [anime-character-director](.agents/skills/anime-character-director/SKILL.md) 用于角色设计与造型一致性。保留上游 [MIT 许可](.agents/skills/anime-character-director/LICENSE)。
- [anime-mv-director](.agents/skills/anime-mv-director/SKILL.md) 用于二维手书、分层合成和音乐影像。技能只收录说明与工具，部分配套演示图片与音频未附。
- [素材接入](assets/接入说明.md) 包含 14 套 [CC0 材质](assets/材质/manifest.json) 与 18 条[骨骼轨迹](assets/动作/来源与许可.md)。下载后在浏览器打开 assets/素材浏览.html。材质包含底色、OpenGL 法线和 ARM。R 为遮蔽，G 为粗糙度，B 为金属度。
- [镜头表](tools/story.py)、[排字](tools/letters.py) 和 [转场着色器](tools/add.frag) 为项目实例。整片合成依赖本地镜头、字体、音频和 NVIDIA 编码环境。公共仓库无法直接重建原片。

## 来源

动作来自 Quaternius、CMU 和 100STYLE。The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217. The 100STYLE Dataset - Ian Mason，详见[归属及处理说明](assets/动作/来源与许可.md)。白手套由 pixiv Inc. 的 VRM 手部网格改造，© 2022 pixiv Inc.，使用 [VRM 1.0](https://vrm.dev/licenses/1.0/) 的原素材许可。模型、技能和素材分别保留其适用条款。仓库公开可读，未统一授予第三方内容的商业使用权。
