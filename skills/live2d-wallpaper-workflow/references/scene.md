# Wallpaper Engine 场景与交互

## 用原生动画接一次点击

先按[原生编辑器制作](editor.md)在副本中完成单部件的参考姿态和待机循环，保存重开后复测。核对工程类型、入口和实际加载的场景。在原生预览中开关目标图层，确认画面变化。只有背景可见时，骨骼和时间线仍待验证。

1. 在同一角色上新建单次动作片段 `WristTurn`（Single），手腕从原姿转出再回正。用 `Select Animation Bones` 限定受影响的骨骼。
2. 在图像层的 `Puppet Warp Animation → Add` 加入片段，把这条**动画层**的 `Name` 设为唯一的 `TapWrist`。保留待机层。按[多动画混合](https://docs.wallpaperengine.io/en/scene/puppet-warp/animationmixing.html)检查播放顺序、`Rate` 和 `Blend`。要在待机上增加转角就开 `Additive`，首尾增量为零。要接管选中骨骼就关闭叠加，检查覆盖强度和结束后能否交还控制。
3. 项目允许 SceneScript 时，给所需事件绑定脚本。若要求全程无脚本，保留直接绑定并说明哪些响应尚未实现。选中手部图像层，勾选 `Miscellaneous → Enable click events`，在可见性旁的齿轮选 `Bind Script`。已有绑定时合并事件，保留原逻辑。以下示例用于独立手部图像层，整个人物共用一层时还要限定手部命中区。

```js
'use strict';
let tap = null;

export function init(value) {
    const matches = [];
    for (let i = 0; i < thisLayer.getAnimationLayerCount(); i++) {
        const layer = thisLayer.getAnimationLayer(i);
        if (layer && layer.name === 'TapWrist') matches.push(layer);
    }
    tap = matches.length === 1 ? matches[0] : null;
    if (tap) tap.stop();
    else console.error('请检查 TapWrist 动画层，匹配数', matches.length);
    return value;
}

export function cursorClick(event) {
    if (tap && !tap.isPlaying()) tap.play();
}
```

示例按[图像层 API](https://docs.wallpaperengine.io/en/scene/scenescript/reference/class/IImageLayer.html)枚举现有动画层，原样返回可见性。若保留 `update(value)`，无改动时也返回原值。启动预览先看日志，再确认待机持续、点击转腕、播放中连点被忽略、结束后可重播。无响应时查[动画层](https://docs.wallpaperengine.io/en/scene/scenescript/reference/class/IAnimationLayer.html)是否启用，速度与混合强度是否为零。若改用 `playSingleAnimation('WristTurn')`，传入的是**片段名**，会临时新建一层，找不到时返回 `null`。同一点击只选一种播放方式。

### 需要连续响应时

上面的防重入示例适合只播放一次的动作。要让每次点击都有反馈，给每只手单独设一条短的叠加动作，起止回到零增量。连点时保持当前角度，按剩余可动幅度增加目标握力，分开控制施力与放松。也可以在一轮将结束时记住下一次点击，衔接下一轮。分别测试慢点、快速三连点、两手交替和按住移出，确认各手独立、没有跳回初始帧或持续累积变形。

## 用户属性

能直接控制的选项用 `Bind User Property`。标签优先写清楚的纯文本，如“转腕幅度”，脚本按编辑器显示的键读取。对照源工程的动作标记、参数范围和默认值。若使用 [applyUserProperties](https://docs.wallpaperengine.io/en/scene/scenescript/reference/event/applyUserProperties.html)，后续调用可能只发变更项。用 `if (p.hasOwnProperty('amount')) amount = p.amount;` 判断键是否出现，保留 `0` 和 `false`。分别试滑块最小值、默认值、最大值和复位，再恢复预期默认值。调拖头量时单查视线，调投影时单查发束固有色。

## 动作与输入分离

按[鼠标事件](https://docs.wallpaperengine.io/en/scene/scenescript/reference/event/cursor.html)检查接收范围。图像层边界内的透明区域也可能收到事件。在 `View → Show Debug → Show Hitboxes` 检查[骨骼命中框](https://docs.wallpaperengine.io/en/scene/puppet-warp/interactive.html)。跟着移动目标测试中心、附近偏移、镂空缝隙、重叠处和裁切边缘，明确哪些装饰可穿透、哪些前景应阻挡后层。

每次按下重新定位，记录目标与当前强度，拖动期间保持捕获。原对象在别处释放时仍可收到 `cursorUp`，同一对象按下并释放后还会触发 `cursorClick`，避免两处重复播放。若需要长按，超过时限时取消待触发的短按，限幅重复或保持，松开后平滑回到当前待机姿态。若要求连点都响应，每个对象单独从当前权重接续，保持待机相位连续。

| 操作 | 观察 | 异常优先查 |
| --- | --- | --- |
| 点击移动中的指尖，再点透明指缝 | 前者响应，后者按穿透规则处理 | 是否沿用静态矩形或原位遮罩 |
| 连续点同一处，再切换另一目标 | 确认每次命中的对象和有效响应 | 旧计时器、全局锁、重复触发 |
| 按住、移出窗口、松开或失焦 | 清除捕获并逐渐复位 | 仅在窗口内监听释放、状态未清 |
| 拖到边缘后反向，期间开启风或缩放 | 眼神、发梢和拾取保持一致 | 视差重复应用、指针坐标系错误 |
| 跨循环长按，随后关闭交互再开启 | 待机连续，旧动作不会再次跳出 | 动作时钟重置、禁用时遗漏旧状态 |
| 切换不同宽高比和暂停恢复 | 轮廓不过度拉伸，可见区域仍能点击 | 取景偏移、时间增量异常、裁切缓存 |

将一次输入拆成“收到事件、命中对象、参数改变、画面变化、恢复待机”五项记录。离线重放可查前几项和状态机。保存重开后，在目标环境复查渲染、窗口事件和交互手感。网页运行、原生场景与成片播放分别记录。

## 仅用于明确采用自定义网格的工程

- 初始化时建立图集区域、索引和绘制顺序。只在相邻图层且材质、混合和可见性控制兼容时合批。半透明前后关系优先。复用顶点缓冲，每帧从中性位求状态，更新位置、颜色与最终透明度。
- 编辑器暂停脚本时如需静态姿态，复用同一网格导出预览。进入运行状态时核查静态层是否已隐藏。隐藏一个批次中的单件时同步更新其可见性、实际输出透明度与命中开关。
- 记录窗口有效画布、裁切、缩放、原点、纵轴和相机变换。若 `screen = offset + scale × model`，先减偏移再除缩放。若还有翻转、旋转或视差，按绘制时的逆序还原，或直接在屏幕空间测试变形后的三角形。引擎若已返回世界坐标，省去已完成的转换。
- 从前到后遍历可交互层。先查包围盒，再查当前三角形。用重心系数插值 UV，在对应图集区域取透明度，乘上实际可见权重。忽略不可见区域和退化面，按遮挡规则决定是否继续查后层。
