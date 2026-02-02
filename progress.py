"""
上传进度显示模块
"""
import time


class UploadProgress:
    """上传进度追踪器"""

    def __init__(self, file_name: str, total_size: int):
        self.file_name = file_name
        self.total_size = total_size
        self.start_time = time.time()
        self.last_update = 0

    def update(self, uploaded_bytes: int):
        """更新进度显示"""
        now = time.time()
        if now - self.last_update < 0.5 and uploaded_bytes < self.total_size:
            return
        self.last_update = now

        elapsed = now - self.start_time
        progress = uploaded_bytes / self.total_size if self.total_size > 0 else 1
        percent = progress * 100

        speed = uploaded_bytes / elapsed if elapsed > 0 else 0
        remaining_bytes = self.total_size - uploaded_bytes
        eta = remaining_bytes / speed if speed > 0 else 0

        print(
            f"\r{self.file_name}: {percent:.1f}% | "
            f"{format_size(uploaded_bytes)}/{format_size(self.total_size)} | "
            f"{format_size(speed)}/s | "
            f"剩余 {format_time(eta)}",
            end="", flush=True
        )

        if uploaded_bytes >= self.total_size:
            print()


def format_size(size: float) -> str:
    """格式化文件大小"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024:
            return f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}TB"


def format_time(seconds: float) -> str:
    """格式化时间"""
    if seconds < 60:
        return f"{int(seconds)}秒"
    if seconds < 3600:
        return f"{int(seconds // 60)}分{int(seconds % 60)}秒"
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    return f"{hours}时{minutes}分"
