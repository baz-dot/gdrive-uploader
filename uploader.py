"""
Google Drive 文件上传模块
"""
import os
import json
import time
import mimetypes
import threading
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

from progress import UploadProgress

MAX_RETRIES = 3
MAX_WORKERS = 1
UPLOAD_RECORD_FILE = "upload_record.json"
record_lock = threading.Lock()


def load_upload_record() -> dict:
    """加载上传记录"""
    if os.path.exists(UPLOAD_RECORD_FILE):
        with open(UPLOAD_RECORD_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_upload_record(record: dict):
    """保存上传记录（线程安全）"""
    with record_lock:
        with open(UPLOAD_RECORD_FILE, 'w', encoding='utf-8') as f:
            json.dump(record, f, ensure_ascii=False, indent=2)


def get_file_key(file_path: str) -> str:
    """生成文件唯一标识（路径+大小+修改时间）"""
    stat = os.stat(file_path)
    return f"{file_path}|{stat.st_size}|{int(stat.st_mtime)}"


def verify_upload(service, file_id: str, local_size: int) -> bool:
    """验证上传是否成功（对比文件大小）"""
    try:
        result = service.files().get(
            fileId=file_id, fields='size', supportsAllDrives=True
        ).execute()
        remote_size = int(result.get('size', 0))
        return remote_size == local_size
    except Exception:
        return False


def check_remote_file(service, file_name: str, parent_id: str,
                      local_size: int) -> Optional[str]:
    """检查云端是否已存在完整文件，返回文件ID或None"""
    query = (
        f"name='{file_name}' and "
        f"'{parent_id}' in parents and "
        f"trashed=false"
    )
    try:
        results = service.files().list(
            q=query, fields='files(id, size)',
            supportsAllDrives=True, includeItemsFromAllDrives=True
        ).execute()
        for f in results.get('files', []):
            if int(f.get('size', 0)) == local_size:
                return f['id']
    except Exception:
        pass
    return None


def get_or_create_folder(service, folder_name: str, parent_id: str) -> str:
    """
    获取或创建文件夹，返回文件夹 ID
    """
    query = (
        f"name='{folder_name}' and "
        f"'{parent_id}' in parents and "
        f"mimeType='application/vnd.google-apps.folder' and "
        f"trashed=false"
    )
    results = service.files().list(
        q=query, spaces='drive', fields='files(id, name)',
        supportsAllDrives=True, includeItemsFromAllDrives=True
    ).execute()

    files = results.get('files', [])
    if files:
        return files[0]['id']

    # 创建新文件夹
    file_metadata = {
        'name': folder_name,
        'mimeType': 'application/vnd.google-apps.folder',
        'parents': [parent_id]
    }
    folder = service.files().create(
        body=file_metadata, fields='id',
        supportsAllDrives=True
    ).execute()

    return folder.get('id')


def _do_upload(service, file_path: str, file_name: str,
               file_size: int, mime_type: str, parent_id: str) -> dict:
    """执行实际上传操作"""
    file_metadata = {'name': file_name, 'parents': [parent_id]}

    media = MediaFileUpload(
        file_path, mimetype=mime_type,
        resumable=True, chunksize=50 * 1024 * 1024
    )

    request = service.files().create(
        body=file_metadata, media_body=media,
        fields='id, name, webViewLink', supportsAllDrives=True
    )

    progress = UploadProgress(file_name, file_size)
    response = None

    while response is None:
        status, response = request.next_chunk()
        if status:
            progress.update(int(status.resumable_progress))

    progress.update(file_size)
    return response


def upload_file(service, file_path: str, parent_id: str) -> dict:
    """上传单个文件，带重试和校验"""
    file_name = os.path.basename(file_path)
    file_size = os.path.getsize(file_path)
    mime_type, _ = mimetypes.guess_type(file_path)
    if mime_type is None:
        mime_type = 'application/octet-stream'

    for attempt in range(MAX_RETRIES):
        try:
            response = _do_upload(service, file_path, file_name,
                                  file_size, mime_type, parent_id)
            if verify_upload(service, response['id'], file_size):
                return response
            print(f"校验失败，重试 ({attempt + 1}/{MAX_RETRIES})")
        except HttpError as e:
            print(f"上传出错: {e}, 重试 ({attempt + 1}/{MAX_RETRIES})")
            time.sleep(2 ** attempt)

    raise Exception(f"上传失败，已重试 {MAX_RETRIES} 次")


def _collect_files(local_folder: str, parent_id: str, service,
                   folder_map: dict) -> list:
    """递归收集所有待上传文件，同时创建文件夹结构"""
    files_to_upload = []
    for item in os.listdir(local_folder):
        item_path = os.path.join(local_folder, item)
        if os.path.isdir(item_path):
            folder_id = get_or_create_folder(service, item, parent_id)
            folder_map[item_path] = folder_id
            sub_files = _collect_files(item_path, folder_id, service, folder_map)
            files_to_upload.extend(sub_files)
        else:
            files_to_upload.append((item_path, parent_id))
    return files_to_upload


def _upload_single_file(service, file_path: str, parent_id: str,
                        record: dict, callback) -> Optional[dict]:
    """上传单个文件的任务函数"""
    file_key = get_file_key(file_path)
    file_name = os.path.basename(file_path)
    file_size = os.path.getsize(file_path)

    if file_key in record:
        print(f"跳过已上传: {file_path}")
        return None

    remote_id = check_remote_file(service, file_name, parent_id, file_size)
    if remote_id:
        print(f"云端已存在: {file_path}")
        record[file_key] = remote_id
        save_upload_record(record)
        return None

    try:
        result = upload_file(service, file_path, parent_id)
        record[file_key] = result['id']
        save_upload_record(record)
        if callback:
            callback(file_path, result)
        return result
    except Exception as e:
        print(f"上传失败: {file_path} - {e}")
        return None


def upload_folder(service, local_folder: str, parent_id: str,
                  callback=None, workers: int = MAX_WORKERS) -> list:
    """递归上传整个文件夹，支持并发上传"""
    record = load_upload_record()
    folder_map = {}

    files_to_upload = _collect_files(local_folder, parent_id, service, folder_map)
    if not files_to_upload:
        return []

    uploaded_files = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                _upload_single_file, service, fp, pid, record, callback
            ): fp for fp, pid in files_to_upload
        }
        for future in as_completed(futures):
            result = future.result()
            if result:
                uploaded_files.append(result)

    return uploaded_files
