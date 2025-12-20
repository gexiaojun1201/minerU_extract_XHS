"""
GUI拖拽界面
支持直接拖拽PDF文件进行处理
使用tkinter + tkinterdnd2实现拖拽功能
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from pathlib import Path
from datetime import datetime
from typing import Optional

# 尝试导入拖拽库
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAS_DND = True
except ImportError:
    HAS_DND = False
    print("警告: tkinterdnd2未安装，拖拽功能不可用")
    print("安装方法: pip install tkinterdnd2")

# 导入项目模块
from .utils import (
    load_config, setup_logging, generate_unique_id,
    update_csv_log, get_pdf_title, get_csv_stats
)
from .duplicate_checker import DuplicateChecker
from .pdf_parser import MinerUParser
from .image_extractor import ImageExtractor
from .gemini_generator import GeminiGenerator
from .file_manager import FileManager


class PDFProcessorGUI:
    """PDF处理器GUI界面"""

    def __init__(self):
        # 加载配置
        config_path = Path(__file__).parent.parent / "config" / "config.yaml"
        self.config = load_config(str(config_path))

        # 初始化组件
        self.duplicate_checker = DuplicateChecker(self.config)
        self.file_manager = FileManager(self.config)
        self.file_manager.ensure_directories()

        # 处理状态
        self.is_processing = False
        self.process_queue = []

        # 创建窗口
        self._create_window()
        self._create_widgets()
        self._setup_drag_drop()

    def _create_window(self):
        """创建主窗口"""
        if HAS_DND:
            self.root = TkinterDnD.Tk()
        else:
            self.root = tk.Tk()

        gui_config = self.config.get('gui', {})

        self.root.title(gui_config.get('window_title', 'PDF → 小红书文案生成器'))
        self.root.geometry(f"{gui_config.get('window_width', 900)}x{gui_config.get('window_height', 700)}")

        # 配置样式
        self.style = ttk.Style()
        self.style.configure('Title.TLabel', font=('Microsoft YaHei', 16, 'bold'))
        self.style.configure('Status.TLabel', font=('Microsoft YaHei', 10))
        self.style.configure('Drop.TFrame', relief='ridge', borderwidth=3)

    def _create_widgets(self):
        """创建界面组件"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_label = ttk.Label(
            main_frame,
            text="📄 PDF论文 → 小红书文案生成器",
            style='Title.TLabel'
        )
        title_label.pack(pady=(0, 10))

        # 拖拽区域
        self.drop_frame = ttk.Frame(main_frame, style='Drop.TFrame', height=150)
        self.drop_frame.pack(fill=tk.X, pady=10)
        self.drop_frame.pack_propagate(False)

        self.drop_label = ttk.Label(
            self.drop_frame,
            text="🎯 将PDF文件拖拽到这里\n或点击选择文件",
            font=('Microsoft YaHei', 12),
            justify=tk.CENTER
        )
        self.drop_label.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # 绑定点击事件
        self.drop_frame.bind('<Button-1>', self._on_click_select)
        self.drop_label.bind('<Button-1>', self._on_click_select)

        # 状态显示
        status_frame = ttk.LabelFrame(main_frame, text="处理状态", padding="5")
        status_frame.pack(fill=tk.X, pady=10)

        self.status_var = tk.StringVar(value="等待处理...")
        self.status_label = ttk.Label(
            status_frame,
            textvariable=self.status_var,
            style='Status.TLabel'
        )
        self.status_label.pack(anchor=tk.W)

        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            status_frame,
            variable=self.progress_var,
            maximum=100
        )
        self.progress_bar.pack(fill=tk.X, pady=5)

        # 日志区域
        log_frame = ttk.LabelFrame(main_frame, text="处理日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=15,
            font=('Consolas', 9),
            state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 配置日志颜色标签
        self.log_text.tag_config('INFO', foreground='black')
        self.log_text.tag_config('SUCCESS', foreground='green')
        self.log_text.tag_config('WARNING', foreground='orange')
        self.log_text.tag_config('ERROR', foreground='red')
        self.log_text.tag_config('DUPLICATE', foreground='purple')

        # 底部按钮区域
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)

        # 打开结果文件夹按钮
        self.open_results_btn = ttk.Button(
            button_frame,
            text="📁 打开结果文件夹",
            command=self._open_results_folder
        )
        self.open_results_btn.pack(side=tk.LEFT, padx=5)

        # 查看处理记录按钮
        self.view_csv_btn = ttk.Button(
            button_frame,
            text="📊 查看处理记录",
            command=self._view_csv
        )
        self.view_csv_btn.pack(side=tk.LEFT, padx=5)

        # 清空日志按钮
        self.clear_log_btn = ttk.Button(
            button_frame,
            text="🗑️ 清空日志",
            command=self._clear_log
        )
        self.clear_log_btn.pack(side=tk.LEFT, padx=5)

        # 统计信息
        self.stats_var = tk.StringVar(value="已处理: 0 | 成功: 0 | 失败: 0 | 重复: 0")
        stats_label = ttk.Label(button_frame, textvariable=self.stats_var)
        stats_label.pack(side=tk.RIGHT, padx=5)

        # 更新统计
        self._update_stats()

    def _setup_drag_drop(self):
        """设置拖拽功能"""
        if HAS_DND:
            self.drop_frame.drop_target_register(DND_FILES)
            self.drop_frame.dnd_bind('<<Drop>>', self._on_drop)
            self.drop_frame.dnd_bind('<<DragEnter>>', self._on_drag_enter)
            self.drop_frame.dnd_bind('<<DragLeave>>', self._on_drag_leave)
        else:
            self.drop_label.config(
                text="⚠️ 拖拽功能不可用\n请点击选择文件\n(安装tkinterdnd2启用拖拽)"
            )

    def _on_drag_enter(self, event):
        """拖拽进入时的效果"""
        self.drop_label.config(text="🎯 松开鼠标放置文件")

    def _on_drag_leave(self, event):
        """拖拽离开时的效果"""
        self.drop_label.config(text="🎯 将PDF文件拖拽到这里\n或点击选择文件")

    def _on_drop(self, event):
        """处理拖拽放置事件"""
        self.drop_label.config(text="🎯 将PDF文件拖拽到这里\n或点击选择文件")

        # 解析拖拽的文件路径
        files = self._parse_drop_data(event.data)

        # 筛选PDF文件
        pdf_files = [f for f in files if f.lower().endswith('.pdf')]

        if not pdf_files:
            self._log("未检测到PDF文件", "WARNING")
            return

        # 添加到处理队列
        for pdf_path in pdf_files:
            self._add_to_queue(pdf_path)

    def _parse_drop_data(self, data: str) -> list:
        """解析拖拽数据"""
        files = []

        # 处理花括号格式
        if '{' in data:
            import re
            files = re.findall(r'\{([^}]+)\}', data)
            # 也添加非花括号部分
            remaining = re.sub(r'\{[^}]+\}', '', data).strip()
            if remaining:
                files.extend(remaining.split())
        else:
            files = data.split()

        # 清理路径
        cleaned = []
        for f in files:
            f = f.strip().strip('"').strip("'")
            if f and os.path.exists(f):
                cleaned.append(f)

        return cleaned

    def _on_click_select(self, event=None):
        """点击选择文件"""
        files = filedialog.askopenfilenames(
            title="选择PDF文件",
            filetypes=[("PDF文件", "*.pdf"), ("所有文件", "*.*")]
        )

        for pdf_path in files:
            self._add_to_queue(pdf_path)

    def _add_to_queue(self, pdf_path: str):
        """添加PDF到处理队列"""
        self._log(f"添加到队列: {Path(pdf_path).name}", "INFO")
        self.process_queue.append(pdf_path)

        # 如果没有正在处理，开始处理
        if not self.is_processing:
            self._process_next()

    def _process_next(self):
        """处理队列中的下一个PDF"""
        if not self.process_queue:
            self.is_processing = False
            self.status_var.set("等待处理...")
            self.progress_var.set(0)
            return

        self.is_processing = True
        pdf_path = self.process_queue.pop(0)

        # 在新线程中处理
        thread = threading.Thread(
            target=self._process_pdf,
            args=(pdf_path,),
            daemon=True
        )
        thread.start()

    def _process_pdf(self, pdf_path: str):
        """处理单个PDF（在后台线程中运行）"""
        pdf_name = Path(pdf_path).name
        result = {
            "status": "pending",
            "id": None,
            "title": None,
            "start_time": datetime.now().isoformat(),
            "end_time": None,
            "image_count": 0,
            "content_generated": False,
            "error_message": None,
            "is_duplicate": False
        }

        try:
            # Step 1: 检查重复
            self._update_status(f"检查重复: {pdf_name}", 5)
            self._log(f"[1/6] 检查是否重复...", "INFO")

            is_duplicate, duplicate_info = self.duplicate_checker.check(pdf_path)

            if is_duplicate:
                result["is_duplicate"] = True
                on_duplicate = self.config.get('duplicate_check', {}).get('on_duplicate', 'ask')

                if on_duplicate == 'skip':
                    self._log(f"⚠️ 发现重复，跳过处理: {duplicate_info}", "DUPLICATE")
                    result["status"] = "skipped"
                    result["error_message"] = f"重复文件: {duplicate_info}"
                    self._finish_processing(result)
                    return

                elif on_duplicate == 'ask':
                    should_continue = self._ask_duplicate(pdf_name, duplicate_info)
                    if not should_continue:
                        self._log(f"用户取消处理重复文件", "DUPLICATE")
                        result["status"] = "skipped"
                        result["error_message"] = f"用户取消: 重复文件"
                        self._finish_processing(result)
                        return

            # Step 2: 获取标题和生成ID
            self._update_status(f"读取PDF信息: {pdf_name}", 10)
            self._log(f"[2/6] 读取PDF信息...", "INFO")

            pdf_title = get_pdf_title(pdf_path)
            unique_id = generate_unique_id(pdf_title)
            result["id"] = unique_id
            result["title"] = pdf_title

            self._log(f"    标题: {pdf_title}", "INFO")
            self._log(f"    ID: {unique_id}", "INFO")

            # Step 3: 备份原始PDF
            self._update_status(f"备份PDF: {pdf_name}", 20)
            self._log(f"[3/6] 备份原始PDF...", "INFO")

            backup_pdf_path = self.file_manager.backup_original_pdf(pdf_path, unique_id)
            self._log(f"    已备份到: {backup_pdf_path}", "SUCCESS")

            # Step 4: MinerU解析
            self._update_status(f"MinerU解析中: {pdf_name}", 30)
            self._log(f"[4/6] 使用MinerU API解析PDF（可能需要几分钟）...", "INFO")

            parser = MinerUParser(self.config)
            parsed_path = parser.parse(pdf_path)

            # 备份解析结果
            backup_parsed_path = self.file_manager.backup_parsed_result(
                parsed_path, unique_id
            )
            self._log(f"    解析完成，已备份", "SUCCESS")

            # Step 5: 提取图片
            self._update_status(f"提取图片: {pdf_name}", 50)
            self._log(f"[5/6] 提取图片...", "INFO")

            extractor = ImageExtractor(self.config)
            images_dir, image_files = extractor.extract_images(
                backup_path=backup_parsed_path,
                unique_id=unique_id
            )
            result["image_count"] = len(image_files)
            self._log(f"    提取到 {len(image_files)} 张图片", "SUCCESS")

            # Step 6: Gemini生成文案
            self._update_status(f"生成文案: {pdf_name}", 70)
            self._log(f"[6/6] 使用Gemini生成小红书文案...", "INFO")

            generator = GeminiGenerator(self.config)
            prompt_template = self.file_manager.read_prompt_template()
            paper_content = extractor.get_paper_text(backup_parsed_path)

            if image_files:
                content = generator.generate_content(
                    images=image_files,
                    paper_title=pdf_title,
                    paper_content=paper_content,
                    prompt_template=prompt_template
                )
            else:
                content = generator.generate_content_text_only(
                    paper_title=pdf_title,
                    paper_content=paper_content,
                    prompt_template=prompt_template
                )

            result["content_generated"] = True
            self._log(f"    文案生成完成", "SUCCESS")

            # Step 7: 打包结果
            self._update_status(f"整理结果: {pdf_name}", 90)

            results_path = self.file_manager.package_results(
                unique_id=unique_id,
                images=image_files,
                content=content
            )
            result["results_path"] = str(results_path)

            # 记录到重复检测
            self.duplicate_checker.record(pdf_path, unique_id, pdf_title)

            # 完成
            result["status"] = "success"
            result["end_time"] = datetime.now().isoformat()

            self._update_status(f"完成: {pdf_name}", 100)
            self._log(f"✅ 处理完成！结果保存在: {results_path}", "SUCCESS")

        except Exception as e:
            result["status"] = "failed"
            result["end_time"] = datetime.now().isoformat()
            result["error_message"] = str(e)

            self._log(f"❌ 处理失败: {e}", "ERROR")
            import traceback
            self._log(traceback.format_exc(), "ERROR")

        finally:
            self._finish_processing(result)

    def _finish_processing(self, result: dict):
        """完成处理后的操作"""
        # 更新CSV
        update_csv_log(result, self.config)

        # 更新统计
        self.root.after(0, self._update_stats)

        # 处理下一个
        self.root.after(100, self._process_next)

    def _ask_duplicate(self, pdf_name: str, duplicate_info: str) -> bool:
        """询问用户是否继续处理重复文件"""
        import threading

        result_event = threading.Event()
        result_container = {'response': False}

        def ask():
            response = messagebox.askyesno(
                "发现重复文件",
                f"文件: {pdf_name}\n\n"
                f"重复信息: {duplicate_info}\n\n"
                f"是否继续处理？"
            )
            result_container['response'] = response
            result_event.set()

        # 在主线程中执行
        self.root.after(0, ask)

        # 等待结果（使用Event而不是忙等待）
        result_event.wait()

        return result_container['response']

    def _update_status(self, message: str, progress: float):
        """更新状态显示"""
        self.root.after(0, lambda: self.status_var.set(message))
        self.root.after(0, lambda: self.progress_var.set(progress))

    def _log(self, message: str, level: str = "INFO"):
        """添加日志"""
        def do_log():
            self.log_text.config(state=tk.NORMAL)

            timestamp = datetime.now().strftime("%H:%M:%S")
            log_line = f"[{timestamp}] {message}\n"

            self.log_text.insert(tk.END, log_line, level)
            self.log_text.see(tk.END)

            self.log_text.config(state=tk.DISABLED)

        self.root.after(0, do_log)

    def _update_stats(self):
        """更新统计信息"""
        stats = get_csv_stats(self.config)

        self.stats_var.set(
            f"已处理: {stats['total_processed']} | "
            f"成功: {stats['success_count']} | "
            f"失败: {stats['failed_count']} | "
            f"跳过: {stats.get('skipped_count', 0)}"
        )

    def _open_results_folder(self):
        """打开结果文件夹"""
        results_dir = Path(self.config['paths']['results_dir'])
        results_dir.mkdir(parents=True, exist_ok=True)

        if sys.platform == 'win32':
            os.startfile(results_dir)
        elif sys.platform == 'darwin':
            os.system(f'open "{results_dir}"')
        else:
            os.system(f'xdg-open "{results_dir}"')

    def _view_csv(self):
        """查看CSV记录"""
        csv_file = Path(self.config['processing']['csv_file'])

        if not csv_file.exists():
            messagebox.showinfo("提示", "还没有处理记录")
            return

        if sys.platform == 'win32':
            os.startfile(csv_file)
        elif sys.platform == 'darwin':
            os.system(f'open "{csv_file}"')
        else:
            os.system(f'xdg-open "{csv_file}"')

    def _clear_log(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def run(self):
        """运行GUI"""
        self._log("程序启动，等待PDF文件...", "INFO")
        self._log(f"结果将保存到: {self.config['paths']['results_dir']}", "INFO")
        self._log("", "INFO")
        self._log("📖 使用说明:", "INFO")
        self._log("1. 拖拽PDF文件到上方区域，或点击选择文件", "INFO")
        self._log("2. 系统会自动处理PDF并生成小红书文案", "INFO")
        self._log("3. 处理完成后，点击'打开结果文件夹'查看结果", "INFO")
        self._log("", "INFO")
        self.root.mainloop()


def main():
    """GUI入口"""
    app = PDFProcessorGUI()
    app.run()


if __name__ == "__main__":
    main()
