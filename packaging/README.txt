拾光琴 LumenPiano v1.0 · Windows 便携版

首次运行
1. 完整解压 LumenPiano 文件夹，保留所有文件和子目录。请勿直接在压缩包内启动或单独移动 LumenPiano.exe。
2. 双击 LumenPiano.exe，无需安装 Python。若提示缺少 Microsoft Edge WebView2 运行时，请从微软官网下载并安装后重试。
   https://developer.microsoft.com/microsoft-edge/webview2/
3. 若 Windows SmartScreen 提示“Windows 已保护你的电脑”，请先核对下载来源。仅在确认文件可信后选择“更多信息” → “仍要运行”。来源不明时请取消。
4. 按 A 试音，或点击“自由演奏”开始弹琴。

添加 SoundFont 音色
把可信的 .sf2 文件放进 LumenPiano.exe 旁的 soundfonts/ 文件夹（没有就新建），重启即可。也可以在“设置 → 音频与硬件”中加载音色。
程序依次检查程序目录、工作目录、%APPDATA%\ShiguangPiano 下的 soundfonts/。同一文件夹内优先选择 GeneralUser 开头的 .sf2 文件，其余按文件名排序。
没有找到音色或加载失败时，程序会尝试使用 Windows MIDI（WinMM）。更新便携版前请另行备份个人音色文件。
