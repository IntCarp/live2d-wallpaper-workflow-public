# 在 Wallpaper Engine 编辑器制作原生 2D 场景

## 先试一只手

打开工程副本，或把补好遮挡区的背景拖到[创建壁纸](https://docs.wallpaperengine.io/en/scene/first/gettingstarted.html)，另取工程名，核对分辨率和裁切。多窗口时，用工程目录、窗口标题和图层列表确认目标。导入、保存前复核弹窗归属和当前图层，保留其他窗口的未保存内容。

先做一次手腕转动和回正，保存重开通过后再做全身。优先使用编辑器提供的绑定与动画。需要点击或拖动时，按项目约定使用[原生交互](scene.md)。

## 导入素材

- **独立 PNG**　将带透明边缘的手和前臂作为一个图像层导入，按原图对齐。移开看背景有无残影，复位看腕线是否重合。只有手部单图时，将旋转支点放在腕线，保持背景里的前臂固定，试转两端检查腕口有无裂缝。
- **[分层 PSD](https://docs.wallpaperengine.io/en/scene/puppet-warp/charactersheet.html)**　角色放进顶层组 `Rig`，每个部件建一个子组，对应一根骨骼。组内另建以 `joint` 开头的图层，在转轴处画小点。导入时在 `Import Puppet` 核对部件和骨骼。组外图层不会随角色导入，背景另加。

## 从绑定到播放

选中图像层，打开 [Edit Puppet Warp](https://docs.wallpaperengine.io/en/scene/puppet-warp/introduction.html)。已生成的步骤点 `Edit` 检查，每步用 `Confirm` 确认。分件图可在权重与动画之间设置参考姿态。

1. **Geometry**　检查网格覆盖指尖、留出指缝，弯曲处按需增加细分。
2. **Skeleton**　根骨放在前臂稳定处，选中父骨后在腕关节添加手部骨骼。
3. **Weights**　转腕预览，用 `Paint Weights` 修正误动区域，平滑腕部过渡，再点 `Reset Pose` 复位。权重面板的试摆不会生成动画关键帧。
4. **Reference Pose（可选）**　分件图先在 `Optional` 中叠加原姿参考图，拼回各部件，校正遮挡顺序。
5. **Animation**　点 `Add`，设循环、时长和帧率。在起点和终点记录原姿，中段给手腕角度打关键帧，检查回环。先用关节角度完成屈伸，单独核对有意加入的位移和缩放。确认后回到图像层的 **Puppet Warp Animation → Add**，选中刚建的动作，在完整场景看播放效果。

## 复用和[重导入](https://docs.wallpaperengine.io/en/scene/puppet-warp/extending.html)

同图层可添加多个动作。复用同一图像的层共享绑定，`Remove` 会连同动画一起删除，无法撤销。PSD 保持原路径，右键角色层选 `Image Editing → Reimport PSD Puppet`，核对增删后更新。普通部件图保留旧部件坐标，优先填空，必要时只向右或下扩展。从高级纹理设置的 `Albedo → Manual Editing → Import Texture File` 更新。若网格已锁定，用 `Edit Topology` 补网格，再查骨骼、权重和参考姿态。

保存后可先做[场景文件检查](scene-check.md)。按[验收与交付](delivery.md)重开目标副本，检查骨骼、权重和关键帧能否再编辑，回放两轮。迁移 Zipzi 动作时，逐帧对照原姿、极姿和回程的腕线与指尖轨迹。记录实际导入或手工重建的部分，缺少重开实测时标为待验证。
