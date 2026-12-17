# Blender 网格导出

使用 Blender 5 后台模式，从当前打开的 .blend 导出可见的、已求值网格。工具只读取源场景，不保存或覆盖它。

~~~powershell
&  --disable-autoexec -b 'D:\scene.blend' --python-exit-code 1 -P 'scripts\blender_mesh.py' -- --out 'D:\exports\actor' --views
~~~

输出以源 .blend 的文件名命名，包括 .bin、.json 和可选的 _front.png、_side.png、_back.png。视图默认使用中性棚拍背景。可用 --view-style dark 切换暗灰背景。

也可从普通 Python 调用 `python scripts/mv.py mesh scene.blend --out model --views`。在 PATH 中已有 Blender 或本机配置已指定时可省略 --blender。

## part 分组

优先使用网格对象上的自定义整数属性 part、part_id 或 mv_part，然后向父级查找同名属性。对象或父级 Empty 的规范名称也可映射为角色分组，例如 Vest、Head、Ear.R、Ear.L、Sleeve.R、Sleeve.L、Gaze、Hair back、Tail、Leg.R、Leg.L 和 Skirt。

格式支持 0,1,3,4,5,6,7,8,9,11,12,13。未知分组默认报错，并列出对象，防止错误分到其它骨骼。若有意导出已知部件并略过其余网格，可指定 --unknown-part skip。默认模式碰到未知分组返回非零退出码。使用 skip 时 JSON 会列出被略过对象及原始 ID。不会自动猜测未知网格的分组。

## 文件格式与变换

.bin 是 little-endian float32 数组，每三个顶点组成一个三角形，每个顶点 15 个数。导出器使用 Y 向上、角色朝向 +Z 的坐标。

| 字段 | 内容 |
| --- | --- |
| 0–2 | 世界坐标转换到角色坐标后的顶点 x,z,-y |
| 3–5 | 经世界矩阵逆转置并归一化的法线，轴同上 |
| 6–8 | sRGB 颜色 r,g,b，范围 0..1 |
| 9 | 发光强度 |
| 10–12 | 连通网格岛的世界坐标碎片支点，轴同上 |
| 13 | part ID |
| 14 | 稳定的碎片随机数，范围 0..1 |

导出从依赖图取得经过修改器、变形和实例变换的几何。镜像变换会结合行列式符号修正法线方向。材质名为六位十六进制颜色时会沿用该颜色。! 后缀使用现有发光约定，其余 Blender 材质会读取 Principled BSDF 的底色和发光设置。微小网格保留在文件中，并在报告中标出。

若场景包含骨骼变形，导出的是当前帧的变形后顶点。15 字段格式不能保存顶点权重、骨骼动画或多骨骼混合权重。骨骼和网格分组信息会出现在 JSON 报告中供检查。


