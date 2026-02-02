#!/usr/bin/env python3
"""
Google Drive 文件夹上传工具

将本地文件夹内容自动上传到 Google Drive
"""
import argparse
import configparser
import os
import re
import sys

from auth import get_drive_service
from uploader import upload_folder, upload_file, get_or_create_folder
from watcher import start_watching


def extract_folder_id(url_or_id: str) -> str:
    """从 URL 或直接 ID 中提取文件夹 ID"""
    match = re.search(r'/folders/([a-zA-Z0-9_-]+)', url_or_id)
    if match:
        return match.group(1)
    return url_or_id


def load_config(config_path: str) -> dict:
    """从配置文件加载设置"""
    config = configparser.ConfigParser()
    config.read(config_path, encoding='utf-8')
    return {
        'target': config.get('settings', 'target_folder', fallback=''),
        'local_folder': config.get('settings', 'local_folder', fallback=''),
        'credentials': config.get('settings', 'credentials', fallback='credentials.json')
    }


def on_file_uploaded(file_path: str, result: dict):
    """上传完成回调"""
    print(f"✓ 已上传: {file_path}")


def main():
    parser = argparse.ArgumentParser(
        description='上传本地文件夹到 Google Drive'
    )
    parser.add_argument(
        'paths', nargs='*',
        help='要上传的文件或文件夹路径（支持多个）'
    )
    parser.add_argument(
        '--config',
        help='配置文件路径 (使用配置文件时无需其他参数)'
    )
    parser.add_argument(
        '--target', '-t',
        help='目标 Google Drive 文件夹 URL 或 ID'
    )
    parser.add_argument(
        '--credentials', '-c',
        default='credentials.json',
        help='OAuth 凭据文件路径'
    )
    parser.add_argument(
        '--watch', '-w',
        action='store_true',
        help='启用实时监控模式'
    )

    args = parser.parse_args()

    # 从配置文件加载
    if args.config:
        cfg = load_config(args.config)
        paths = args.paths or [cfg['local_folder']]
        target = args.target or cfg['target']
        credentials = cfg['credentials']
    else:
        paths = args.paths
        target = args.target
        credentials = args.credentials

    if not paths:
        print("错误: 请指定要上传的文件或文件夹路径")
        sys.exit(1)
    if not target:
        print("错误: 请指定目标 Google Drive 文件夹")
        sys.exit(1)

    # 验证所有路径
    for p in paths:
        if not os.path.exists(p):
            print(f"错误: 路径不存在 - {p}")
            sys.exit(1)

    folder_id = extract_folder_id(target)

    print(f"上传路径: {', '.join(paths)}")
    print(f"目标文件夹 ID: {folder_id}")
    print("正在连接 Google Drive...")

    try:
        service = get_drive_service(credentials)

        if args.watch:
            if len(paths) > 1:
                print("错误: 监控模式只支持单个文件夹")
                sys.exit(1)
            if not os.path.isdir(paths[0]):
                print("错误: 监控模式只支持文件夹")
                sys.exit(1)
            start_watching(service, paths[0], folder_id)
        else:
            uploaded = []
            for path in paths:
                if os.path.isdir(path):
                    name = os.path.basename(os.path.normpath(path))
                    target_id = get_or_create_folder(service, name, folder_id)
                    print(f"\n上传文件夹: {name}")
                    results = upload_folder(
                        service, path, target_id, callback=on_file_uploaded
                    )
                    uploaded.extend(results)
                else:
                    print(f"\n上传文件: {os.path.basename(path)}")
                    try:
                        result = upload_file(service, path, folder_id)
                        uploaded.append(result)
                        on_file_uploaded(path, result)
                    except Exception as e:
                        print(f"上传失败: {path} - {e}")

            print(f"\n完成! 共上传 {len(uploaded)} 个文件")

    except FileNotFoundError as e:
        print(f"错误: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"上传失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
