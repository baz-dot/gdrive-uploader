"""
GUI 专用上传模块 - 支持进度回调
"""
import os
import time
import mimetypes
from googleapiclient.http import MediaFileUpload


def format_size(size: float) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def format_time(seconds: float) -> str:
    """格式化时间"""
    if seconds < 0 or seconds > 86400:  # 超过1天显示未知
        return "Unknown"
    if seconds < 60:
        return f"{int(seconds)}s"
    if seconds < 3600:
        return f"{int(seconds // 60)}m {int(seconds % 60)}s"
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    return f"{hours}h {minutes}m"


def upload_file_with_callback(service, file_path: str, parent_id: str, on_progress):
    """
    上传文件并通过回调报告进度

    Args:
        service: Google Drive API 服务
        file_path: 本地文件路径
        parent_id: 目标文件夹 ID
        on_progress: 回调函数 (percent, speed_str, eta_str)
    """
    file_name = os.path.basename(file_path)
    file_size = os.path.getsize(file_path)
    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type is None:
        mime_type = 'application/octet-stream'

    file_metadata = {'name': file_name, 'parents': [parent_id]}

    media = MediaFileUpload(
        file_path,
        mimetype=mime_type,
        resumable=True,
        chunksize=10 * 1024 * 1024
    )

    request = service.files().create(
        body=file_metadata,
        media_body=media,
        fields='id, name',
        supportsAllDrives=True
    )

    start_time = time.time()
    response = None

    while response is None:
        status, response = request.next_chunk()
        if status:
            uploaded = int(status.resumable_progress)
            percent = (uploaded / file_size) * 100
            elapsed = time.time() - start_time
            speed = uploaded / elapsed if elapsed > 0 else 0
            remaining = (file_size - uploaded) / speed if speed > 0 else 0

            on_progress(percent, f"{format_size(speed)}/s", format_time(remaining))

    on_progress(100, "-", "Done")
    return response
