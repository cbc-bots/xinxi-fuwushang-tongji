@echo off
cd /d "%~dp0"
if not exist "bin\login.exe" echo 请先将小红书登录程序放入 bin 目录 & pause & exit /b 1
set "COOKIES_PATH=%~dp0cookies.json"
"bin\login.exe"
pause
