"""
文件夹监控模块 - 实时监控文件变化并上传
"""
import os
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from uploader import (
    upload_file, get_or_create_folder, check_remote_file,
    load_upload_record, save_upload_record, get_file_key
)


class DriveUploadHandler(FileSystemEventHandler):
    """文件变化事件处理器"""

    def __init__(self, service, local_folder: str, target_folder_id: str):
        self.service = service
        self.local_folder = os.path.abspath(local_folder)
        self.target_folder_id = target_folder_id
        self.debounce_dict = {}
        self.debounce_seconds = 2

    def _get_relative_path(self, path: str) -> str:
        """获取相对于监控根目录的路径"""
        return os.path.relpath(path, self.local_folder)

    def _get_target_folder_id(self, file_path: str) -> str:
        """根据文件路径获取目标文件夹 ID"""
        rel_path = self._get_relative_path(file_path)
        parent_dir = os.path.dirname(rel_path)

        if not parent_dir:
            return self.target_folder_id

        folder_id = self.target_folder_id
        for folder_name in parent_dir.split(os.sep):
            folder_id = get_or_create_folder(
                self.service, folder_name, folder_id
            )
        return folder_id

    def _should_process(self, path: str) -> bool:
        """防抖处理，避免重复上传"""
        now = time.time()
        last_time = self.debounce_dict.get(path, 0)
        if now - last_time < self.debounce_seconds:
            return False
        self.debounce_dict[path] = now
        return True

    def on_created(self, event):
        """文件创建事件"""
        if event.is_directory:
            return
        self._handle_file_change(event.src_path, "新增")

    def on_modified(self, event):
        """文件修改事件"""
        if event.is_directory:
            return
        self._handle_file_change(event.src_path, "修改")

    def _handle_file_change(self, file_path: str, action: str):
        """处理文件变化"""
        if not self._should_process(file_path):
            return

        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        file_key = get_file_key(file_path)
        record = load_upload_record()

        try:
            target_id = self._get_target_folder_id(file_path)

            # 检查云端是否已有完整文件
            remote_id = check_remote_file(self.service, file_name, target_id, file_size)
            if remote_id and action == "新增":
                print(f"⊙ 云端已存在: {file_path}")
                record[file_key] = remote_id
                save_upload_record(record)
                return

            result = upload_file(self.service, file_path, target_id)
            record[file_key] = result['id']
            save_upload_record(record)
            print(f"✓ {action}: {file_path}")
        except Exception as e:
            print(f"✗ {action}失败: {file_path} - {e}")


def start_watching(service, local_folder: str, target_folder_id: str):
    """启动文件夹监控"""
    handler = DriveUploadHandler(service, local_folder, target_folder_id)
    observer = Observer()
    observer.schedule(handler, local_folder, recursive=True)
    observer.start()

    print(f"开始监控: {local_folder}")
    print("按 Ctrl+C 停止监控\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print("\n监控已停止")

    observer.join()
