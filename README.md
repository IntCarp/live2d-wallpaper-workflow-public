# live2d-wallpaper-workflow

从插画分层、手眼联动和网格变形，到 Wallpaper Engine 原生场景交互与创意工坊发布前检查的中文技能。可按任务选择步骤，四个离线检查脚本也可独立使用。

## 使用

下载 [技能包](live2d-wallpaper-workflow.skill)，或把 [技能目录](skills/live2d-wallpaper-workflow) 放入支持 SKILL.md 的工具的技能目录。先读 [使用说明](skills/live2d-wallpaper-workflow/SKILL.md)，按需要选取对应检查。此仓库不包含壁纸项目、原画、模型、商用素材或授权凭据。

制作原生 2D 场景时，先按[编辑器实操](skills/live2d-wallpaper-workflow/references/editor.md)导入一个部件，设置几何、骨骼、权重和动画。把动作添加到图像层，保存并重开工程，再按[场景与交互](skills/live2d-wallpaper-workflow/references/scene.md)验证点击和复位。

| 任务 | 离线脚本 | 指南 |
| --- | --- | --- |
| 原图复合误差与图层边界 | check_layers.py | [图层核对](skills/live2d-wallpaper-workflow/references/checks.md) |
| 轨迹、接缝、局部伸缩与网格异常 | check_motion.py | [动作核对](skills/live2d-wallpaper-workflow/references/motion.md) |
| 原生骨骼、权重与动作挂载 | check_scene.py | [场景文件检查](skills/live2d-wallpaper-workflow/references/scene-check.md) |
| 首发与更新、预览图、用户属性、可疑附件 | check_workshop.py | [工坊发布前核对](skills/live2d-wallpaper-workflow/references/workshop.md) |

使用 Python 3.10 或更高版本。图层检查需要 Pillow，其余三项只使用标准库。在仓库根目录运行以下命令。把示例路径替换为本地项目目录。

```sh
python skills/live2d-wallpaper-workflow/scripts/check_motion.py skills/live2d-wallpaper-workflow/assets/motion-example.json --loop
python skills/live2d-wallpaper-workflow/scripts/check_scene.py ./demo --require-animation
python skills/live2d-wallpaper-workflow/scripts/check_workshop.py ./demo --mode new --json
python -B -m unittest discover -s tests
```

只有预计已挂载原生骨骼动画的源工程才加 `--require-animation`。用 `--object-id` 指定要检查的图像对象编号。场景检查不解码运行模型或创意工坊包。

## 检查范围

脚本只读取本地资料，测试使用虚构输入。返回值 0 表示静态检查未发现已覆盖的问题，1 表示需要复核，2 表示应先处理阻断项或输入错误。分享报告前检查路径和文件名。不要上传工程、凭证或身份资料来复现问题。

根据 [Wallpaper Engine 2.9 官方公告](https://store.steampowered.com/news/app/431960/view/686398872497422522)，首次发布和后续更新只通过 Wallpaper Engine 内置创意工坊界面进行。外部上传会被认定为篡改并导致封禁。脚本不执行上传，无法代替编辑器预览、素材授权确认或平台审核。
