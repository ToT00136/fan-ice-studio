# 现成动作、表演绑定与环境特效

## 按镜头选来源

先看工程里有没有能接入的骨架、动捕和特效，再查 GitHub、原作者的资产页与许可。优先试能表达动作意图的片段。选择时区别原地与带位移、成对与单人、自由手势和带道具接触。通用人形动作直接套给大头短臂角色常导致手臂穿过头发、两人握不住和双脚滑动。

| 需要 | 可检索的库和实用线索 |
|---|---|
| 等候、伸手、走路 | [Quaternius 官方 Universal Animation Library](https://quaternius.com/packs/universalanimationlibrary.html) 与 [Standard 的 glTF 仓库](https://github.com/J-Ponzo/gltf-universal-animation-library)。免费标准包包含 Idle、Walk、Interact 等，按实际文件检查片名。伸手只是起势，视线和手指由角色演出决定 |
| 双人换步与转身 | [CMU Motion Capture](https://mocap.cs.cmu.edu/subjects.php) 与 [BVH 版](https://github.com/una-dinosauria/cmu-mocap)。先读 READMEFIRST 和索引，按需要取文件。60_02 与 61_02 为同一段的双人轨迹，05_02、05_11 有展臂转步，93_03 可配合轻快脚步。双人轨迹转换前另存各自原始第一帧根偏移和缩放，用同一时刻对齐，不要逐人重置后直接叠放 |
| 站台雾、茶气、雨滴、光斑 | [Kenney Particle Pack](https://kenney.nl/assets/particle-pack) 与 [纹理仓库](https://github.com/Calinou/kenney-particle-pack)。挑少量源图，看透明通道。烟气贴到热源上方，雨水从伞缘滴落，散景只在镜头外焦物体上。按实际使用的图像记录来源，不需要把整包素材装入工程 |

## 把 BVH 转成关节轨迹

~~~powershell
python scripts/mv.py motion "capture.bvh" --out "processed/steps.npz" --skip 1
~~~

默认按常见 CMU MotionBuilder 命名读取，略过一帧预备 T Pose。普通文件首帧就是动作时用 --skip 0。关节名称不匹配时可指定 --joints 和依次 18 个源骨骼名，按骨盆、脊柱、颈、头、左肩肘腕、右肩肘腕、左髋膝踝趾、右髋膝踝趾排列。需 BVH 标准层级和通道，Y 向上。导出不覆盖原有 NPZ。

输出包含 positions、rotations、joint_names、fps 和恢复根位移用的 origin_xz、floor_y、leg_unit。positions 为 [帧,18,3] 世界关节点，按左大腿加小腿的长度归一化。首帧骨盆 XZ 归零，脚趾低分位估算地面。rotations 为世界旋转，套到新骨架前先做静止姿态校准。双人世界位置恢复时，先乘回各自 leg_unit，再加回第一帧的 origin_xz 和 floor_y，最后对两个角色用同一世界原点和统一比例。不同资料的轴向、比例与身体朝向要用骨架排帧确认。

## 重定向与检查

- 用源骨骼的方向驱动目标骨段，按目标模型的实际肩肘腕、髋膝踝长度重新解算。肩、肘和手分开处理，避免把前臂当作肩膀的刚性延长。角色先看、再移重心、最后转身。让发束、袖口和裙摆保留少量惯性，随动作停下。
- 旋转先展开连续角度，四元数同半球再平滑。平滑后重建关节端点，再做足底和手掌接触，避免独立滤波把四肢拉开。镜头切入切出保留运动余量。
- scripts/contact.py 的 plant 输入脚踝和髋坐标 [N,2,3]、左右脚连续朝向 [N,2]，单位为弧度。输出两脚目标、朝向、脚掌俯仰与支撑掩码。内置参数采用总腿长约 0.86、脚踝高约 0.128、每秒约 60 个采样的方块角色。其他模型先按比例改参数。只适合移动中交替支撑，跳跃的腾空段和静止双脚站立需单独约束。先调整骨盆保证可达，再用双骨 IK 落脚。
- 给握杯、握伞和牵手定义世界坐标接触点。道具和手共同追踪该点，松手有时间差。把特效全部关掉再看轮廓，不能靠闪光遮掩接触误差。
- 选用特效时先说清它从哪里产生、如何被遮挡、何时消失。在同一镜头只留下能服务画面的效果。用户不喜欢腕边发光丝带时，完全撤掉手部拖尾、闪光、连线及同类替代物。
- 输出同拍前后对比。看全速和慢放，检查脚底漂移、转向突跳、手指相交、裙摆穿插、视线与字幕争抢、反光噪点。不要仅凭总帧数和 fps 下结论。

CMU 建议的来源文字可写入成片说明或文件元数据。The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217. BVH conversion by Bruce Hahne.

