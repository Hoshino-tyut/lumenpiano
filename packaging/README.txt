LumenPiano | 拾光琴

Keep the whole LumenPiano folder together. On Windows, run LumenPiano.exe.
The window requires Microsoft Edge WebView2 Runtime. Python is not required.
Select a song and press the keys shown on screen to play.

Optional SoundFont
Place a trusted .sf2 file in the soundfonts folder beside LumenPiano.exe
and restart. The app checks soundfonts under the working directory first,
then beside the executable, then %APPDATA%\ShiguangPiano\soundfonts.
Within each folder, GeneralUser*.sf2 files take priority, then name order.
If no file is found or loading fails, the app tries Windows MIDI (WinMM).

Keep a separate copy of personal SoundFonts before replacing this folder.
