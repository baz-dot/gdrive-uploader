# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 角色与规范

始终说中文。先确认需求再编写代码，注重代码稳定性。

**代码风格：**
- 函数式编程优先，每个函数不超过 20 行
- 仅在复杂逻辑处添加注释，说明"为什么"而非"是什么"
- 所有异步操作必须包含 Try/Catch

## 项目概述

Google Drive 文件夹上传工具 - 支持一次性上传和实时监控模式，自动同步到共享云端硬盘。

## 运行命令

```bash
# 安装依赖
pip install -r requirements.txt

# 一次性上传
python main.py <本地文件夹> -t <Google Drive文件夹ID>

# 实时监控模式（文件变化自动上传）
python main.py <本地文件夹> -t <文件夹ID> --watch

# 使用配置文件
python main.py --config config.ini
```

## Docker 部署

```bash
docker-compose build
docker-compose up -d
docker logs -f gdrive-uploader  # 查看进度
```

## 代码架构

- [main.py](main.py) - CLI 入口，支持命令行参数和配置文件
- [auth.py](auth.py) - Google OAuth 认证，自动刷新 token
- [uploader.py](uploader.py) - 上传逻辑，支持共享云端硬盘 (`supportsAllDrives=True`)
- [watcher.py](watcher.py) - 文件监控，使用 watchdog 检测变化
- [progress.py](progress.py) - 上传进度显示（速度、剩余时间）

## 关键技术点

- 共享云端硬盘需要 `supportsAllDrives=True` 和 `includeItemsFromAllDrives=True`
- 大文件使用 10MB chunksize 分块上传
- watcher 有 2 秒防抖避免重复上传

## 首次使用

1. Google Cloud Console 创建项目并启用 Drive API
2. 创建 OAuth 2.0 凭据，下载为 `credentials.json`
3. 首次运行会打开浏览器授权，生成 `token.json`
