"""
Google Drive 上传工具 - 图形界面
"""
import os
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor, as_completed

from auth import get_drive_service
from uploader import get_or_create_folder
from uploader_gui import upload_file_with_callback


class UploaderGUI:
    """上传工具图形界面"""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Google Drive 上传工具")
        self.root.geometry("650x550")
        self.root.resizable(True, True)

        self.service = None
        self.is_uploading = False
        self.total_files = 0
        self.completed_files = 0
        self.upload_lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=3)  # 3个并发上传

        self._create_widgets()
        self._load_config()

    def _create_widgets(self):
        """创建界面组件"""
        # 文件选择区域
        frame_local = ttk.LabelFrame(self.root, text="选择文件/文件夹", padding=10)
        frame_local.pack(fill="x", padx=10, pady=5)

        btn_frame = ttk.Frame(frame_local)
        btn_frame.pack(fill="x")

        ttk.Button(btn_frame, text="选择文件", command=self._browse_files).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="选择文件夹", command=self._browse_folder).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="清空列表", command=self._clear_files).pack(side="left", padx=5)

        # 文件列表
        list_frame = ttk.Frame(frame_local)
        list_frame.pack(fill="both", expand=True, pady=5)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side="right", fill="y")

        self.file_listbox = tk.Listbox(list_frame, height=5, yscrollcommand=scrollbar.set)
        self.file_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.file_listbox.yview)

        self.selected_paths = []  # 存储选中的文件/文件夹路径

        # 目标文件夹 ID
        frame_target = ttk.LabelFrame(self.root, text="Google Drive 文件夹 ID", padding=10)
        frame_target.pack(fill="x", padx=10, pady=5)

        self.var_target = tk.StringVar()
        ttk.Entry(frame_target, textvariable=self.var_target, width=70).pack(fill="x")

        # 按钮区域（放在进度区域之前）
        frame_btn = ttk.Frame(self.root)
        frame_btn.pack(fill="x", padx=10, pady=10)

        self.btn_start = ttk.Button(frame_btn, text="🚀 开始上传", command=self._start_upload)
        self.btn_start.pack(side="left", padx=5, ipadx=15, ipady=8)

        ttk.Button(frame_btn, text="❌ 退出", command=self.root.quit).pack(side="right", padx=5, ipadx=10, ipady=5)

        # 进度显示区域
        frame_progress = ttk.LabelFrame(self.root, text="上传进度", padding=10)
        frame_progress.pack(fill="both", expand=True, padx=10, pady=5)

        # 总进度
        self.label_overall = ttk.Label(frame_progress, text="总进度: 0/0", font=('Arial', 10, 'bold'))
        self.label_overall.pack(anchor="w")

        self.overall_progress_bar = ttk.Progressbar(frame_progress, length=550, mode="determinate")
        self.overall_progress_bar.pack(pady=5)

        # 当前文件
        self.label_file = ttk.Label(frame_progress, text="当前文件: 等待上传...", foreground="blue")
        self.label_file.pack(anchor="w", pady=(10, 0))

        self.file_progress_bar = ttk.Progressbar(frame_progress, length=550, mode="determinate")
        self.file_progress_bar.pack(pady=5)

        self.label_status = ttk.Label(frame_progress, text="")
        self.label_status.pack(anchor="w")

        # 日志区域
        self.log_text = tk.Text(frame_progress, height=6, state="disabled")
        self.log_text.pack(fill="both", expand=True, pady=5)

    def _load_config(self):
        """加载配置文件"""
        config_path = os.path.join(os.path.dirname(__file__), "config.ini")
        if os.path.exists(config_path):
            import configparser
            config = configparser.ConfigParser()
            config.read(config_path, encoding="utf-8")
            self.var_target.set(config.get("settings", "target_folder", fallback=""))

    def _browse_files(self):
        """选择多个文件"""
        files = filedialog.askopenfilenames(title="选择文件")
        for file in files:
            if file and file not in self.selected_paths:
                self.selected_paths.append(file)
                self.file_listbox.insert("end", file)

    def _browse_folder(self):
        """选择文件夹"""
        folder = filedialog.askdirectory(title="选择文件夹")
        if folder and folder not in self.selected_paths:
            self.selected_paths.append(folder)
            self.file_listbox.insert("end", f"[文件夹] {folder}")

    def _clear_files(self):
        """清空文件列表"""
        self.selected_paths.clear()
        self.file_listbox.delete(0, "end")

    def _log(self, message: str):
        """添加日志"""
        self.log_text.config(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _update_progress(self, file_name: str, percent: float, speed: str, eta: str):
        """更新当前文件进度"""
        self.label_file.config(text=f"当前文件: {file_name}")
        self.file_progress_bar["value"] = percent
        self.label_status.config(text=f"{percent:.1f}% | {speed} | 剩余 {eta}")

    def _update_overall_progress(self):
        """更新总进度"""
        if self.total_files > 0:
            overall_percent = (self.completed_files / self.total_files) * 100
            self.label_overall.config(text=f"总进度: {self.completed_files}/{self.total_files} ({overall_percent:.1f}%)")
            self.overall_progress_bar["value"] = overall_percent
        else:
            self.label_overall.config(text="总进度: 0/0")
            self.overall_progress_bar["value"] = 0

    def _start_upload(self):
        """开始上传"""
        if self.is_uploading:
            return

        if not self.selected_paths:
            messagebox.showerror("错误", "请选择要上传的文件或文件夹")
            return

        target_id = self.var_target.get().strip()
        if not target_id:
            messagebox.showerror("错误", "请输入 Google Drive 文件夹 ID")
            return

        self.is_uploading = True
        self.btn_start.config(state="disabled")
        self._log("正在连接 Google Drive...")

        thread = threading.Thread(target=self._upload_thread, args=(target_id,))
        thread.daemon = True
        thread.start()

    def _upload_thread(self, target_id: str):
        """上传线程 - 并发上传文件"""
        try:
            self.service = get_drive_service()
            self.root.after(0, lambda: self._log("Connected successfully!"))

            # 统计总文件数并收集所有文件
            all_files = []
            for path in self.selected_paths:
                if os.path.isdir(path):
                    folder_name = os.path.basename(os.path.normpath(path))
                    parent_id = get_or_create_folder(self.service, folder_name, target_id)
                    self._collect_files_recursive(path, parent_id, all_files)
                else:
                    all_files.append((path, target_id))

            self.total_files = len(all_files)
            self.completed_files = 0
            self.root.after(0, lambda: self._update_overall_progress())

            start_time = time.time()

            # 并发上传所有文件
            futures = []
            for file_path, parent_id in all_files:
                future = self.executor.submit(self._upload_single_file, file_path, parent_id)
                futures.append(future)

            # 等待所有上传完成
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    self.root.after(0, lambda err=str(e): self._log(f"Upload error: {err}"))

            elapsed = time.time() - start_time
            self.root.after(0, lambda: self._log(
                f"\nUpload completed! {self.completed_files}/{self.total_files} files in {elapsed:.1f}s"
            ))
            self.root.after(0, lambda: messagebox.showinfo("Success", "All files uploaded successfully!"))

        except Exception as e:
            self.root.after(0, lambda: self._log(f"Error: {e}"))
            self.root.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self.is_uploading = False
            self.root.after(0, lambda: self.btn_start.config(state="normal"))

    def _collect_files_recursive(self, folder_path: str, parent_id: str, files_list: list):
        """递归收集文件夹中的所有文件"""
        for item in os.listdir(folder_path):
            item_path = os.path.join(folder_path, item)

            if os.path.isdir(item_path):
                sub_id = get_or_create_folder(self.service, item, parent_id)
                self._collect_files_recursive(item_path, sub_id, files_list)
            else:
                files_list.append((item_path, parent_id))

    def _upload_single_file(self, file_path: str, parent_id: str):
        """上传单个文件（线程安全）"""
        file_name = os.path.basename(file_path)

        def on_progress(percent, speed, eta):
            self.root.after(0, lambda: self._update_progress(file_name, percent, speed, eta))

        try:
            upload_file_with_callback(self.service, file_path, parent_id, on_progress)

            with self.upload_lock:
                self.completed_files += 1

            self.root.after(0, lambda: self._update_overall_progress())
            self.root.after(0, lambda fn=file_name: self._log(f"✓ {fn}"))
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda fn=file_name, err=error_msg: self._log(f"✗ {fn}: {err}"))

    def run(self):
        """运行程序"""
        self.root.mainloop()


if __name__ == "__main__":
    app = UploaderGUI()
    app.run()
