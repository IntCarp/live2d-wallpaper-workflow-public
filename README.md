# live2d-wallpaper-workflow

从插画分层、手眼联动和网格变形，到 Wallpaper Engine 原生场景交互与创意工坊发布前检查的中文技能。可按任务选择步骤，三个离线检查脚本也可独立使用。

## 使用

下载 [技能包](live2d-wallpaper-workflow.skill)，或把 [技能目录](skills/live2d-wallpaper-workflow) 放入支持 SKILL.md 的工具的技能目录。先读 [使用说明](skills/live2d-wallpaper-workflow/SKILL.md)，按需要选取对应检查。此仓库不包含壁纸项目、原画、模型、商用素材或授权凭据。

| 任务 | 离线脚本 | 指南 |
| --- | --- | --- |
| 原图复合误差与图层边界 | check_layers.py | [图层核对](skills/live2d-wallpaper-workflow/references/checks.md) |
| 轨迹、接缝与网格异常 | check_motion.py | [动作核对](skills/live2d-wallpaper-workflow/references/motion.md) |
| 首发与更新、预览图、用户属性、可疑附件 | check_workshop.py | [工坊发布前核对](skills/live2d-wallpaper-workflow/references/workshop.md) |

使用 Python 3.10 或更高版本。图层检查需要 Pillow，工坊检查只使用标准库。在仓库根目录运行以下命令。把示例路径替换为本地项目目录。

```sh
python skills/live2d-wallpaper-workflow/scripts/check_workshop.py ./demo --mode new --json
python -B -m unittest discover -s tests
```

## 检查范围

脚本只读取本地资料，测试使用虚构输入。返回值 0 表示静态检查未发现已覆盖的问题，1 表示需要复核，2 表示应先处理阻断项或输入错误。分享报告前检查路径和文件名。不要上传工程、凭证或身份资料来复现问题。

根据 [Wallpaper Engine 2.9 官方公告](https://store.steampowered.com/news/app/431960/view/686398872497422522)，首次发布和后续更新只通过 Wallpaper Engine 内置创意工坊界面进行。外部上传会被认定为篡改并导致封禁。脚本不执行上传，无法代替编辑器预览、素材授权确认或平台审核。
