@echo off
chcp 65001 >nul
title Google Drive 上传工具

cd /d "%~dp0"

if not exist "credentials.json" (
    echo [错误] 找不到 credentials.json 文件
    pause
    exit /b 1
)

python gui.py

pause
