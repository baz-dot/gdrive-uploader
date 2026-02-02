@echo off
chcp 65001 >nul
title Google Drive 上传工具

echo ========================================
echo    Google Drive 文件夹上传工具
echo ========================================
echo.

cd /d "%~dp0"

if not exist "credentials.json" (
    echo [错误] 找不到 credentials.json 文件
    echo 请将 Google OAuth 凭据文件放到此目录
    pause
    exit /b 1
)

if not exist "config.ini" (
    echo [错误] 找不到 config.ini 配置文件
    pause
    exit /b 1
)

echo 正在启动上传...
echo.

python main.py --config config.ini

echo.
echo ========================================
pause
