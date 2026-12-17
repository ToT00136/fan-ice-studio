# 建模前的素材检索与接入

## 先列镜头里的需求

按主体、近景道具、重复背景、地面、衣料和环境光列出缺口。为每个缺口写一句可见问题，例如“门灯打在湿砖上，应在砖缝处断开”。先找已经有的工程、模型、材质目录和来源清单。需要联网时优先用通用词在 GitHub 找可复用的开源实现、资产库或导入器，再回到作者站点确认具体文件、适用许可、单位与版本。不要把私有角色名、用户路径和未发布截图带入公开检索。

| 选择 | 判断方法 |
|---|---|
| 直接复用 | 近景道具外形合适，许可证、比例与导入格式清楚。例如成套茶具里的杯碟可以独立取出 |
| 改造现有素材 | 模型轮廓正确但太写实。先试减面、简化小件、按项目色板调色，保留握把、杯口、转轴等关键结构 |
| 复用材质与环境光 | 主角造型须保留或空间结构独特。材质跟随模型局部坐标运动，用真实表面与环境光建立共同的明暗层次 |
| 自建 | 找不到合用的素材，或动画、轮廓和授权要求需要自建。只做缺失部分，保留角色辨识度 |

不联网时只用已有素材和 --offline 缓存。搜索不到和访问失败要分开记录。没有授权时不付费、不登录、不上传、不执行外来脚本。

## 用 Poly Haven 获取素材

[公开 API](https://github.com/Poly-Haven/Public-API) 提供元数据及文件索引，[官方 Blender 集成](https://github.com/Poly-Haven/polyhavenassets) 适合已有资产浏览器的工作流。先核对 [素材许可](https://polyhaven.com/license) 及 [API 服务条款](https://github.com/Poly-Haven/Public-API/blob/master/ToS.md)。本工具显示素材来源 Poly Haven，使用独立 User-Agent。其他来源的许可需要逐项判断。

以下命令从技能目录调用。`search` 在本地过滤官方目录，仅发送类型，搜索词留在本机。指定 --cache 首次保存目录，普通搜索复用它，--refresh 更新目录。--offline 在目录不存在时直接报错，不转为在线访问。

~~~powershell
python scripts/mv.py assets search "pavement" --type textures --cache "D:/assets/catalog" --limit 5
python scripts/mv.py assets search "tea set" --type models --cache "D:/assets/catalog" --limit 3
python scripts/mv.py assets search "night" --type hdris --cache "D:/assets/catalog" --offline
python scripts/mv.py assets fetch --type textures --id pavement_04 --maps diff nor_gl arm --res 1k --out "D:/assets/paving" --plan
python scripts/mv.py assets fetch --type textures --id pavement_04 --maps diff nor_gl arm --res 1k --out "D:/assets/paving"
python scripts/mv.py assets fetch --type models --id tea_set_01 --format gltf --out "D:/assets/tea"
python scripts/mv.py assets fetch --type hdris --id metro_noord --res 2k --format hdr --out "D:/assets/station-sky"
~~~

`fetch` 每次只取明确指定的一个素材。先检查本地 provenance.json，已有可用资产直接复用。--plan 仅读取元数据，显示清单和预计大小。默认 1K，整组上限 128 MiB，可以用 --max-mb 调整。选择一个尚不存在的目标目录。脚本保持 glTF、FBX、Blend 或 USD 的相对依赖路径，在写出前核对官方大小与 MD5。下载成功后保留作者、来源、尺寸、通道、文件名和许可记录。如果平台暂时不可用或具体资产缺少所选格式，换一个已验证的来源或使用本地素材。不要用缺图的模型继续正式渲染。

## 缓存与再次使用

`fetch --cache catalog` 可复用 search 写出的目录和已经缓存的清单。每个素材的文件索引是 `catalog/<id>.json`。此前下载过的资源优先直接用。如果要为另一个工程创建一份可验证的副本，用 --reuse 指向旧资源根目录，保留原始文件名和相对路径。--offline 模式下缺文件时停止并报告，不发起网络请求。示例中先在联网时准备索引，再以离线方式核对并复用。

~~~powershell
python scripts/mv.py assets search "tea set" --type models --cache catalog
python scripts/mv.py assets fetch --type models --id tea_set_01 --format blend --cache catalog --out local/tea
python scripts/mv.py assets fetch --type models --id tea_set_01 --format blend --cache catalog --reuse local/tea --offline --out another-project/tea
~~~

## 映射、试光、验收

- 常见通道为 diff 底色、nor_gl 切线空间法线、rough 粗糙度、ao 环境遮蔽、metal 金属度、height 高度。arm 是合并贴图，R、G、B 分别对应遮蔽、粗糙度、金属度。不要将 arm 当成彩色底图。
- 颜色贴图按 sRGB 解码，法线、粗糙度与其他数据通道按非颜色数据读取。检查法线方向、色彩空间、切线方向和真实重复尺度。布料纹理应随袖子动，砖纹随站台固定。别把整张照片平铺在人脸上。
- 需要看 Blender 原文件时优先使用禁用自动执行的独立场景，核对外部依赖、坐标、单位、法线与子对象层级。通用道具保留各自的网格与贴图，它们不属于角色的眼睛、手套或裙摆分组。
- 把参考材质放到最能暴露问题的实拍机位。关掉一盏灯，检查面部、衣料与地面的变化。移开遮挡物，检查它原先遮住的区域是否变亮。鞋底支撑时核对相对地面的位移，牵手时关掉星芒看手掌是否接触。
- 固定机位、时间、调色与姿态分别试材质和灯光。检查白发层次、边缘噪点、物体比例、接触阴影与运动时的闪烁。小道具不抢主角，暗部仍然可读，再扩展到全片。复核后只把有效的资产加入可复用清单。

