# Wallpaper Engine 创意工坊发布前核对

## 先核对上传渠道

依据 [Wallpaper Engine 2.9 公告的 Security Improvements](https://store.steampowered.com/news/app/431960/view/686398872497422522)，新发布和更新都只使用 Wallpaper Engine 内置的创意工坊发布窗口。SteamCMD 等外部上传方式会被认定为篡改，上传者会遭封禁。新条目和更新通过平台检查后才会公开。私密上传也属于上传。检查任务止于本地核对，不试发。只有明确获得发布授权后才提交。

该公告也说明应用壁纸支持已经移除。工坊网页壁纸不再支持 iframe 或页面重定向，用户手动添加的“打开网址”另有区别。原生场景使用 SceneScript。区分本地编辑、预览素材制作与向工坊提交的操作。公告没有把任意本地 JSON 编辑列为封禁原因。发布前再看当前版本公告和编辑器的创意工坊规则。

## 在制作目录运行

使用 Python 3.10+ 标准库。输入包含 project.json 的未打包项目目录。脚本只读本地文件，不执行工程代码，不联网，不写入项目。

```sh
python scripts/check_workshop.py ./demo --mode new --json
python scripts/check_workshop.py ./demo --mode update --expected-id 12345
python scripts/check_workshop.py ./demo --reference ./sample-a --reference ./sample-b
```

示例数字仅为占位符。更新时先从自己的工坊条目确认真实 ID。参考项目只汇总控件类型、条件和排版数量，优先对照同版本的编辑器新建项目、内置样例和同类型成品。对照差异要结合版本解释。不要复制其他作品的图、代码、身份、分级、审批状态或推广内容。

| 返回值 | 处理 |
| --- | --- |
| 0 | 当前静态规则无提示，继续在编辑器核对。平台尚未给出结论。 |
| 1 | 查看 review 列表。确认内置资源、链接用途、分级及标签来源。 |
| 2 | 停下并检查 stop 项或输入错误。解决后重新运行。 |

报告中的 stop 是本工具的保守建议。它不能预测封禁。工具按相同规则解析 `.json` 和纹理设置文件 `.tex-json`，检查重复或大小写冲突的键，并扫描解码后的文本。若纹理设置触发 `review-address`，核对是否含源图的本机路径，分别检查源工程和实际交付包。检查还覆盖部分本地依赖、发布字段、预览文件头及体积、常见控件、可执行文件头、可疑链接和常见私密文件。不解析打包格式、加密内容或完整脚本语法。单个文本超过 64 MiB 记为需人工检查，长编码串不进行完整解析。文件相对路径可能泄露身份，报告只留本地。不要把工具、测试、源稿、备份或报告放进上传目录。

## 核对文件与代码

1. 分清首发和更新。首发遇到已有发布 ID、作者 ID 或精选标记应停下查来源。更新时核对自己的条目，保留编辑器维护的关联信息。不要自行填入 approved、official 或虚构 tags。已上架作品出现这些字段不能单独证明违规。[官方精选说明](https://steamcommunity.com/app/431960/discussions/9/1697221160904462132/)解释了团队筛选流程。
2. 用编辑器选择符合实际的分类和年龄分级。不要以其他作品的标签数量推断封号机制。确认条目标题、描述、素材授权、署名及预览准确，若界面要求披露 AI 素材则按事实选择。移除广告、引流、无关程序、凭据和本机路径。对用户可选文件、快捷方式和外部链接逐个核对用途。
   - 分类仍显示 `Unspecified` 时在编辑器中选择准确题材。留意标签文本里的代码围栏，避免把整段示例代码粘贴到属性面板。遇到邀请评价的字样先看上下文。按[开发者的工坊指南](https://steamcommunity.com/workshop/discussions/18446744073709551615/2828702373007877657/?appid=431960)，互赞、互收藏可能构成操纵投票。普通致谢或评价邀请不能单凭关键词判为违规。审核期间不要重复上传。
3. 按[用户属性文档](https://docs.wallpaperengine.io/en/scene/userproperties/overview.html)检查 general.properties 的键、类型、初值、范围和排序。用编辑器提供的标题、描述、分隔线、分组和翻译。标题与描述优先使用文档列出的简单 Markdown。html_labels 统计旧式排版，需在目标客户端查看换行、样式和文本是否正常。不要假定任意 HTML 都受支持。条件示例为 `motion.value && follow.value`，下拉框比较实际选项值。
4. [SceneScript 属性事件](https://docs.wallpaperengine.io/en/scene/scenescript/reference/event/applyUserProperties.html)首次传入完整值，此后往往只有变化项。按键是否存在处理原始值，验证 false 和 0。不要套用网页壁纸的事件结构。用[自定义网格](https://docs.wallpaperengine.io/en/scene/scenescript/tutorial/models.html)时核对顶层资源注册与初始化顺序，逐个验证模块、材质、纹理和内置依赖。
5. 关闭并重开已保存的工程，在运行预览里检查日志、资源、控件开关、极值、连点、拖动、暂停和恢复。恢复用户默认值。对照前后文件清单，检查发布目录里的所有额外文件。预览画面需适合所有年龄、准确反映成品。按[发布指南](https://docs.wallpaperengine.io/en/scene/first/publishing.html)，动画 GIF 必须为正方形且不超过 256 × 256，预览上限 1 MB，建议低于 500 KB。工具保守使用十进制字节。另行解码全部帧并检查循环，不把 GIF 尺寸限制套到静态 PNG 上。
6. 首发核对发布按钮，更新核对更新按钮和目标条目，确认可见性。若按钮与预期不同，停止提交并检查关联。留存工程备份。分别报告实际检查过的文件、实际打开的编辑器、仍待确认的权限和是否已提交。
