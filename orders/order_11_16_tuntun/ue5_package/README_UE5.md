# 东湖畔的春日奇遇 · UE 5.8

1. 在 E:\Epic Games\UE_5.8 安装完成后，启动 Engine\Binaries\Win64\UnrealEditor.exe。新建空白项目，启用 Python Editor Script Plugin、Editor Scripting Utilities，重启编辑器。
2. 新建 Empty Level。在 File → Execute Python Script 选择本目录 import_to_ue5.py，保留脚本与两份 FBX 的相对位置。脚本会保存导入的资产到 /Game/TuntunCampus，按文件合并静态网格，导入基础材质，并在当前关卡放置校园、豚豚、天空、大气日光、天光与摄影机。已有同名网格直接复用，已有 Tuntun_ 演员时停止。
3. 在 Outliner 右键 Tuntun_Arrival 选择 Pilot，核对朝向、曝光与对焦。确认构图后另存关卡。需要电影渲染时在 Sequencer 创建 Camera Cuts 并绑定此机位，通过 Movie Render Queue 输出。
4. 若默认 Interchange 导入器拆散网格，在编辑器控制台输入 Interchange.FeatureFlags.Import.FBX 0，再在空关卡运行脚本使用传统 FBX 工厂。FBX 对自发光传递有限，可将 M_ffcb59、M_58eaff 的颜色接到 Emissive Color。两份 GLB 是保留 PBR 的替代资产，无需重复导入。

Blender 使用米，UE 使用厘米。此包供静态搭景，角色未绑定骨骼，事件、学生运动与随从行为在网页端运行。安装目录检查时仅有 .egstore/Pending，UE 编辑器实际执行和出片尚未验证。
