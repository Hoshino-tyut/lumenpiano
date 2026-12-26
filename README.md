# LumenPiano · 拾光琴 v1.0

在 Windows 上用电脑键盘弹钢琴。基于 WebView2 的 **Obsidian-Crystal Grand Piano（黑曜水晶三角钢琴）** 视图把 26 个字母排成一列白键，黑键支持鼠标点击及 `1–5 / 6–0 / - =` 快捷键直接弹奏。跟着瀑布落音练习，或按 F11 全屏演奏。

> 🎬 **30 秒交互式产品演示动画**：下载仓库后直接用浏览器打开 [promo/lumenpiano_promo_v2.html](promo/lumenpiano_promo_v2.html)（含 6 种乐器连切、双层水晶钢琴 + 实体 RGB 键盘同步亮灯与蓝眼泪流体特效）。

## 玩法引导

双击 `拾光琴Web版.cmd`，在顶栏点 **玩法引导**（窄窗口显示指南针图标）。也可以[下载单文件教程](docs/interactive-demo.html)，在 GitHub 文件页点 **Download raw file**，保存后断网双击打开。

| 玩法 | 跟着高亮区域操作 |
| --- | --- |
| 左手入门 · 5 步 | 在「曲库」选《晨光》，点「双手」切到「左手」，试用「演示」和「停止」。 |
| 练习神器 · 5 步 | 把顶栏的「1×」调到「0.75×」，在「设置」的「练习」页打开「节拍器」。 |
| 导入 MIDI 与换音色 · 5 步 | 从「曲库」底部的「导入乐谱 · MIDI / MusicXML」开始，切到「八音盒」，在「音频与硬件」开启「延音踏板」。 |
| 节奏闯关与弱项报告 · 4 步 | 点「等待」切到「闯关」，了解 T88 实体灯联动，在「统计与成就」查看「弱项键位 · 失误率」。 |

引导使用 ClickHere 聚光灯和真实界面截图，无声模拟操作。示例乐谱和报告已内置，不会读取你的 MIDI 文件或写入练习记录。进入引导会停止自动演示，暂停计时。

用 `Tab` 和 `Enter` 选择卡片，按 `←` / `→` 切换步骤，`F` 切换聚焦和全景，`R` 重玩。「全部玩法」返回玩法卡片。软件内按 `Esc` 或点「返回弹琴」退出，离线版按 `Esc` 回到卡片列表。

[![拾光琴 Web 版玩法引导中心](docs/guide-center-preview.png)](docs/interactive-demo.html)

修改 `web_ui/guides/` 下的播放器、步骤或截图后，运行 `python build_guides.py` 更新离线单文件。

## 三步启动源码版

1. 下载并解压[项目源码](https://github.com/Hoshino-tyut/lumenpiano)。准备 Python 3.13（含 Tk，安装时勾选加入 PATH）和 [Microsoft Edge WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)。
2. 在解压后包含 `start.cmd` 的目录打开终端，运行 `python -m pip install -r requirements.txt`。
3. 双击 `start.cmd` 启动 `app_web.py`。按下 A 试音，或点「曲库 → 晨光」再点「演示」。

下载的是便携版？完整解压文件夹后运行 `LumenPiano.exe`，无需安装 Python。详见[便携版说明](packaging/README.txt)。

## 自由演奏 · Free Play

点击底部「自由演奏」。从低到高依次是 `ZXCVBNM`、`ASDFGHJKL`、`QWERTYUIOP`，覆盖 C3 到 G6。按住多个字母可以弹和弦。点击 A 和 S 之间的黑键即可弹 C♯4，松开即释放。练习时点击黑键也能试音，不计分、不推进乐谱。

点「伴奏」打开鼓点与和弦垫。偏好三排键位时，在「设置 → 练习 → 琴键视图」切换到电脑键盘。

## 粘贴即弹 · Paste-to-Play

打开「曲库」，展开「粘贴字母谱 / 简谱」，粘贴乐谱后点「立刻开弹」。

- 字母谱按屏幕键位输入。只要出现数字 1–7 就会进入简谱模式，请先去掉小节编号。
- 数字简谱以 1 为 C，方括号表示同时按下，例如 `[135]`。单独的 `-` 延长一拍。

也可以从曲库导入 MIDI 或 MusicXML，或点击「从 MP3 / 音频转 MIDI（Basic Pitch ↗）」将喜欢的音频转为 `.mid` 后导入。用「等待」熟悉音序，再切换「闯关」练节奏。需要反复练一段时，在「设置 → 练习」设置 A、B 两个循环点。

## 多乐器音色与 MIDI 输入

顶栏「音色」一键切换 **6 种乐器**：**钢琴、电钢琴、八音盒、管风琴、弦乐、吉他**，随时切换不同曲风。

将可信的 SoundFont 文件（`.sf2`）放进程序旁的 `soundfonts/` 文件夹，重启自动加载。也可在「设置 → 音频与硬件 → 加载 SoundFont 音色」直接选文件。下方会显示当前音源。

启动时依次查找程序目录、工作目录和 `%APPDATA%\ShiguangPiano` 下的 `soundfonts/`。同一目录优先选用 `GeneralUser*.sf2`，其余按文件名排序。未找到可用音色时尝试 Windows MIDI（WinMM）。若显示「静音」，请检查音频输出设备并加载可用的音色文件。

USB MIDI 输入为可选功能。源码版先运行 `python -m pip install python-rtmidi`，接好设备后在「设置 → 音频与硬件」开启「USB MIDI 输入」。

## 实体键盘灯

灯光默认关闭。连接有线 T88 后，点击「实体灯」开启跟弹提示。遇到占用时请先退出其他灯控软件。关闭灯光不影响演奏。

其他键盘可先启动 OpenRGB 的 SDK 服务器（本机端口 6742），再在「设置 → 音频与硬件 → 灯光后端」选择「OpenRGB 通用」并开启实体键盘灯。逐键提示取决于设备支持，详见[适配你的键盘](docs/ADAPT_YOUR_KEYBOARD.md)。

## 支持与赞助

如果拾光琴让你在电脑键盘上弹出了第一段旋律，欢迎在右上角点一颗 **Star ⭐** 支持！

如果你想请作者喝杯咖啡，助力项目持续适配更多 RGB 键盘与音色，也可以通过页面侧栏 **Sponsor** 或在 Issue / 讨论区留言联系。

## 开发与旧版

运行 `python -m unittest` 执行测试。[拾光琴-v0.9.png](拾光琴-v0.9.png) 是旧版 Tkinter 界面预览。v1.0 默认入口为 `app_web.py`。

本项目采用 [MIT 许可](LICENSE)。`transport.py` 复用 Hoshino 的 T88 Agent Light 有线通信代码。
