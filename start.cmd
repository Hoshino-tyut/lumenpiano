@echo off
setlocal
cd /d "%~dp0"
python --version
if errorlevel 1 (
    echo Python is missing. Install Python 3.13 and add it to PATH.
    goto failed
)
python -c "import webview, tinysoundfont, sounddevice, hid, mido, PIL"
if errorlevel 1 (
    echo Install the required packages with: python -m pip install -r requirements.txt
    goto failed
)
python app_web.py
if not errorlevel 1 exit /b 0
echo LumenPiano could not start. Check the error above and the WebView2 Runtime.
:failed
pause
exit /b 1
