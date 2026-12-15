@echo off
chcp 65001 >nul
set ADB_LIBUSB=1
set ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe
if not exist "%ADB%" set ADB=adb
"%ADB%" start-server
"%ADB%" -s 2223e8784b0c7ece reverse tcp:8088 tcp:8088
"%ADB%" -s 2223e8784b0c7ece shell input keyevent KEYCODE_WAKEUP
"%ADB%" -s 2223e8784b0c7ece shell wm dismiss-keyguard
"%ADB%" -s 2223e8784b0c7ece shell am start -n vn.edu.hust.seee.smarthome/vn.edu.hust.seee.smarthome.MainActivity
set SCRCPY=%LOCALAPPDATA%\scrcpy\scrcpy.exe
if not exist "%SCRCPY%" set SCRCPY=scrcpy
start "" "%SCRCPY%" -s 2223e8784b0c7ece --window-title="Samsung Galaxy S9 - Smart Home Voice AI" --stay-awake
