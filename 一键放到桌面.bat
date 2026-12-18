@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0创建桌面图标与开机自启.ps1"
echo.
echo 正在为你启动「拾刻」桌面插件...
wscript "%~dp0启动拾刻.vbs"
pause
