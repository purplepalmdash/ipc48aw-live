@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo   正在启动 TL-IPC48AW 直播台 ...
echo   本机看: http://127.0.0.1:8765/   (会自动打开浏览器)
echo   关闭本窗口或按 Ctrl+C 即停止服务。
echo.
python\python.exe server.py --open
echo.
echo 服务已停止，按任意键关闭窗口。
pause >nul
