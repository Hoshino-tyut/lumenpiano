# LumenPiano · 拾光琴

**把电脑键盘变成一台会发光的钢琴。** 在 Windows 上用 A–L、Q–P、Z–M 三排字母键弹奏，跟着瀑布落音练习，导入自己的 MIDI / MusicXML，还能把演奏录成带声音的 WebM 视频。

**Turn your computer keyboard into a glowing piano.** Play with the letter keys on Windows, follow falling notes, import your own MIDI / MusicXML, and record your performance as a WebM video with sound.

[简体中文](#简体中文) · [English](#english) · [MIT License](LICENSE)

![拾光琴：瀑布落音与跟弹引导](docs/demo-preview.png)

---

## 简体中文

### 为什么试试拾光琴

- 没有 MIDI 键盘，也能用普通电脑键盘弹出一段旋律。
- 不想注册、不想装一堆软件：下载便携版，解压就能弹。
- 练习不只是“对或错”：等待模式熟悉音序，闯关模式练节奏，统计页告诉你哪些键最容易错。

### 最快上手（免安装 Python）

1. 打开 [Releases](https://github.com/Hoshino-tyut/lumenpiano/releases)，下载 **LumenPiano-v1.0.0-win64.zip**。
2. **完整解压**整个文件夹（不要在压缩包里直接运行，也不要单独挪走 exe）。
3. 双击 `LumenPiano.exe`。如果提示缺少 Microsoft Edge WebView2 运行时，按[微软官方页面](https://developer.microsoft.com/microsoft-edge/webview2/)安装后重试。
4. 按 **A** 试音，或点 **曲库 → 晨光 → 演示** 看一遍自动演奏。

> 如果 Windows SmartScreen 提示“已保护你的电脑”，请先确认下载来源；确认可信后再选“更多信息 → 仍要运行”。详见[便携版说明](packaging/README.txt)。

### 从源码运行

需要 Windows、Python 3.13（安装时勾选加入 PATH）和 WebView2 运行时。

```powershell
git clone https://github.com/Hoshino-tyut/lumenpiano.git
cd lumenpiano
python -m pip install -r requirements.txt
```

然后双击 `start.cmd`。

### 30 秒看懂怎么玩

点顶栏 **玩法引导**，里面有 4 套跟着高亮区域操作的互动教程。也可以下载 [docs/interactive-demo.html](docs/interactive-demo.html)，断网双击打开。

| 引导 | 你会学会 |
| --- | --- |
| 左手入门 | 选《晨光》，切到左手，用演示和停止 |
| 练习神器 | 调慢速度，打开节拍器 |
| 导入 MIDI 与换音色 | 导入乐谱，切换八音盒，打开延音踏板 |
| 节奏闯关与弱项报告 | 从等待切到闯关，查看弱项键位 |

### 核心特性

- **电脑键盘当钢琴**：白键按 `ZXCVBNM`、`ASDFGHJKL`、`QWERTYUIOP` 排列，覆盖 C3 到 G6；黑键可用鼠标点击或快捷键弹奏。
- **瀑布落音练习**：等待 / 闯关两种节奏模式，双手、左手、右手切换，可调 0.25×–2× 速度。
- **同步乐谱**：按 **F8** 在关闭、简谱、五线谱之间切换，蓝色左手、橙色右手。
- **导入乐谱**：支持 MIDI、MusicXML，也能粘贴字母谱或数字简谱直接开弹。
- **6 种音色**：钢琴、电钢琴、八音盒、管风琴、弦乐、吉他；可加载自己的 SoundFont（`.sf2`）。
- **自由演奏与循环录音**：打开鼓点和弦垫伴奏，用 Looper 录一段和弦循环再叠主旋律。
- **演奏视频**：一键录制 720p / 1080p WebM，本机合成琴声，不需要麦克风或 FFmpeg。
- **实体键盘灯（可选）**：有线 T88 或兼容 OpenRGB 的键盘可以亮起下一个要弹的键，默认关闭。
- **统计与成就**：记录练习情况和弱项键位。

![晨光双手练习中的五线谱与瀑布落音](docs/score-preview.png)

<!-- 建议补充：一段 10–20 秒 GIF，展示瀑布落音 → 按键 → 琴键发光；再补一张自由演奏 + Looper 的截图。 -->

### 常用按键

| 按键 | 作用 |
| --- | --- |
| `A`–`L` 等字母键 | 弹奏白键 |
| `,` `.` `/` `;` `'` / `1`–`5` / `6`–`0` / `-` `=` `[` | 弹奏黑键（从 C♯3 到 F♯6，导入曲目时使用） |
| `F8` | 切换同步乐谱 |
| `F11` | 全屏演奏 |

### 目录结构

```text
lumenpiano/
├─ app_web.py            # Web 版入口（pywebview + WebView2）
├─ web_ui/               # 界面、瀑布落音、乐谱、视频录制、玩法引导
├─ piano.py              # 旧版 Tk 桌面界面与基础乐理数据
├─ midi_import.py        # MIDI 导入
├─ musicxml_import.py    # MusicXML / MXL 导入
├─ text_score.py         # 粘贴字母谱 / 简谱
├─ synth.py              # SoundFont / Windows MIDI 音源
├─ looper.py             # 循环录音
├─ lights.py             # T88 实体灯
├─ openrgb_lights.py     # OpenRGB 灯光后端
├─ assets/  *.mid        # 示例曲目
├─ docs/                 # 截图、离线互动教程、键盘适配说明
├─ promo/                # 产品演示动画页面
└─ packaging/            # 便携版说明
```

### 开发

```powershell
python -m unittest
```

### 许可

[MIT](LICENSE)。`transport.py` 复用了 Hoshino 的 T88 Agent Light 有线通信代码。

如果拾光琴让你弹出了第一段旋律，欢迎点一颗 Star ⭐。

---

## English

### Why LumenPiano

- Play a melody on an ordinary computer keyboard, no MIDI keyboard required.
- No account and no installer: download the portable build, unzip, and play.
- Practice goes beyond right or wrong: Wait mode teaches the note order, Challenge mode trains rhythm, and the stats page shows which keys you miss most.

### Quick start (no Python needed)

1. Open [Releases](https://github.com/Hoshino-tyut/lumenpiano/releases) and download **LumenPiano-v1.0.0-win64.zip**.
2. **Extract the whole folder.** Do not run it from inside the zip, and do not move the exe out on its own.
3. Double-click `LumenPiano.exe`. If it reports a missing Microsoft Edge WebView2 Runtime, install it from [Microsoft](https://developer.microsoft.com/microsoft-edge/webview2/) and try again.
4. Press **A** to hear a note, or click **曲库 (Library) → 晨光 → 演示 (Demo)** to watch a song play itself.

> If Windows SmartScreen says it protected your PC, check where the download came from first. Only if you trust it, choose "More info" → "Run anyway". See the [portable build notes](packaging/README.txt) (Chinese).

The interface is currently in Chinese. The button names above are given with English glosses to help you find them.

### Run from source

Requires Windows, Python 3.13 (added to PATH) and the WebView2 Runtime.

```powershell
git clone https://github.com/Hoshino-tyut/lumenpiano.git
cd lumenpiano
python -m pip install -r requirements.txt
```

Then double-click `start.cmd`.

### Features

- **Keyboard as piano**: white keys follow `ZXCVBNM`, `ASDFGHJKL`, `QWERTYUIOP`, covering C3 to G6. Black keys can be clicked or played with shortcut keys.
- **Falling-note practice**: Wait and Challenge rhythm modes, both / left / right hand practice, speed from 0.25× to 2×.
- **Synced score**: press **F8** to cycle off, numbered notation and staff notation. Left hand is blue, right hand is orange.
- **Import songs**: MIDI and MusicXML, or paste letter notation or numbered notation and play right away.
- **6 instruments**: piano, electric piano, music box, organ, strings, guitar. You can load your own SoundFont (`.sf2`).
- **Free play and looper**: add drum and chord-pad backing, record a chord loop, then play a melody over it.
- **Performance video**: one click records a 720p or 1080p WebM with locally synthesized sound. No microphone or FFmpeg needed.
- **Physical keyboard lights (optional)**: a wired T88 or an OpenRGB-compatible keyboard can light up the next key. Off by default.
- **Stats and achievements**: practice history and your weakest keys.

![Staff notation and falling notes during two-hand practice](docs/score-preview.png)

<!-- Suggested: a 10–20 s GIF of falling notes, key presses and glowing keys, plus one screenshot of free play with the looper. -->

### Project layout

```text
lumenpiano/
├─ app_web.py            # Web edition entry point (pywebview + WebView2)
├─ web_ui/               # UI, falling notes, score strip, video recording, guided tours
├─ piano.py              # Legacy Tk desktop UI and note data
├─ midi_import.py        # MIDI import
├─ musicxml_import.py    # MusicXML / MXL import
├─ text_score.py         # Pasted letter / numbered notation
├─ synth.py              # SoundFont / Windows MIDI audio
├─ looper.py             # Note looper
├─ lights.py             # T88 keyboard lights
├─ openrgb_lights.py     # OpenRGB lighting backend
├─ assets/  *.mid        # Sample songs
├─ docs/                 # Screenshots, offline interactive guide, keyboard adaptation notes
├─ promo/                # Product demo animation pages
└─ packaging/            # Portable build notes
```

### Development

```powershell
python -m unittest
```

### License

[MIT](LICENSE). `transport.py` reuses wired-communication code from Hoshino's T88 Agent Light.

If LumenPiano helped you play your first melody on a computer keyboard, a Star ⭐ is appreciated.
