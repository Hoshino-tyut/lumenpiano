# LumenPiano · 拾光琴 v1.0

在 Windows 上用电脑键盘弹钢琴。基于 WebView2 的 **Obsidian-Crystal Grand Piano（黑曜水晶三角钢琴）** 视图把 26 个字母排成一列白键，黑键支持鼠标点击及 `1–5 / 6–0 / - =` 快捷键直接弹奏。跟着瀑布落音练习，或按 F11 全屏演奏。

> 🎬 **30 秒交互式产品演示动画**：下载仓库后直接用浏览器打开 [promo/lumenpiano_promo_v2.html](promo/lumenpiano_promo_v2.html)（含 6 种乐器连切、双层水晶钢琴 + 实体 RGB 键盘同步亮灯与蓝眼泪流体特效）。

## 4 套玩法互动引导（软件内直达 + 离线单文件）

打开 `拾光琴Web版.cmd` 后，直接点击顶栏 **「玩法引导」** 即可在软件浮层中任选 4 套聚光灯互动教程；也可以[下载离线互动教程](docs/interactive-demo.html)（在 GitHub 文件页点 **Download raw file**），保存后断网双击浏览器直接体验：

1. **左手入门**：曲库选《晨光》→ 切「左手」（右手由拾光琴自动伴奏）→ 启动与停止演示
2. **练习神器**：顶栏调慢到 `0.75×` → 打开设置开启节拍器（并可使用 A–B 循环攻克难段）
3. **导入 MIDI 与换音色**：在曲库底部导入乐谱 → 切换八音盒等音色 → 在音频设置开启延音踏板
4. **节奏闯关与弱项报告**：切「闯关」模式首键起拍 → 打开「统计与成就」读懂弱项键位失误率（附 T88 实体灯联动说明）

这份教程用「点这里（ClickHere）」和拾光琴的真实界面截图制作，支持窄屏自动聚焦放大、按 `F` 切全景、`R` 重玩、`Esc` 返回。教程无声，不会改动练习记录。

[![试玩第 3 步：点「双手」切换到左手练习，开头的 D 和 J 只需自己按 D](docs/demo-preview.png)](docs/interactive-demo.html)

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
