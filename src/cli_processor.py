"""
命令行处理器
用于命令行模式下的PDF处理
"""

import os
import sys
from pathlib import Path
from datetime import datetime

from .utils import (
    load_config,
    setup_logging,
    generate_unique_id,
    update_csv_log,
    get_pdf_title
)
from .duplicate_checker import DuplicateChecker
from .pdf_parser import MinerUParser
from .image_extractor import ImageExtractor
from .gemini_generator import GeminiGenerator
from .file_manager import FileManager


def process_single_pdf(pdf_path: str, config: dict, skip_duplicate: bool = False) -> dict:
    """处理单个PDF文件"""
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
        # 初始化组件
        duplicate_checker = DuplicateChecker(config)
        file_manager = FileManager(config)
        file_manager.ensure_directories()

        # Step 1: 检查重复
        if not skip_duplicate:
            print(f"[1/6] 检查是否重复...")
            is_duplicate, duplicate_info = duplicate_checker.check(pdf_path)

            if is_duplicate:
                result["is_duplicate"] = True
                on_duplicate = config.get('duplicate_check', {}).get('on_duplicate', 'ask')

                if on_duplicate == 'skip':
                    print(f"⚠️ 发现重复，跳过: {duplicate_info}")
                    result["status"] = "skipped"
                    result["error_message"] = f"重复文件: {duplicate_info}"
                    return result
                elif on_duplicate == 'ask':
                    response = input(f"发现重复 ({duplicate_info})，是否继续? [y/N]: ")
                    if response.lower() != 'y':
                        result["status"] = "skipped"
                        result["error_message"] = "用户取消: 重复文件"
                        return result

        # Step 2: 获取PDF标题并生成ID
        print(f"[2/6] 读取PDF信息...")
        pdf_title = get_pdf_title(pdf_path)
        unique_id = generate_unique_id(pdf_title)
        result["id"] = unique_id
        result["title"] = pdf_title

        print(f"      标题: {pdf_title}")
        print(f"      ID: {unique_id}")

        # Step 3: 备份原始PDF
        print(f"[3/6] 备份原始PDF...")
        backup_pdf_path = file_manager.backup_original_pdf(pdf_path, unique_id)
        print(f"      已备份到: {backup_pdf_path}")

        # Step 4: MinerU解析
        print(f"[4/6] 使用MinerU API解析PDF（可能需要几分钟）...")
        parser = MinerUParser(config)
        parsed_path = parser.parse(pdf_path)

        backup_parsed_path = file_manager.backup_parsed_result(parsed_path, unique_id)
        print(f"      解析完成")

        # Step 5: 提取图片
        print(f"[5/6] 提取图片...")
        extractor = ImageExtractor(config)
        images_dir, image_files = extractor.extract_images(
            backup_path=backup_parsed_path,
            unique_id=unique_id
        )
        result["image_count"] = len(image_files)
        print(f"      提取到 {len(image_files)} 张图片")

        # Step 6: Gemini生成文案
        print(f"[6/6] 使用Gemini生成小红书文案...")
        generator = GeminiGenerator(config)
        prompt_template = file_manager.read_prompt_template()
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

        # 打包结果
        results_path = file_manager.package_results(
            unique_id=unique_id,
            images=image_files,
            content=content
        )

        # 记录到重复检测
        duplicate_checker.record(pdf_path, unique_id, pdf_title)

        result["status"] = "success"
        result["end_time"] = datetime.now().isoformat()
        result["results_path"] = str(results_path)

        print(f"✅ 处理完成！结果: {results_path}")

    except Exception as e:
        result["status"] = "failed"
        result["end_time"] = datetime.now().isoformat()
        result["error_message"] = str(e)
        print(f"❌ 处理失败: {e}")
        import traceback
        traceback.print_exc()

    return result


def process_cli(args):
    """命令行模式处理"""
    config = load_config(args.config)
    setup_logging(config)

    # 禁用重复检测
    if args.no_duplicate_check:
        config['duplicate_check']['enabled'] = False

    FileManager(config).ensure_directories()

    if args.pdf:
        # 处理单个PDF
        if not os.path.exists(args.pdf):
            print(f"错误: 文件不存在 - {args.pdf}")
            sys.exit(1)

        result = process_single_pdf(args.pdf, config)
        update_csv_log(result, config)

    elif args.watch:
        # 监控模式
        print("正在监控 input 目录...")
        try:
            from watchdog.observers import Observer
            from watchdog.events import FileSystemEventHandler
        except ImportError:
            print("错误: watchdog未安装，无法使用监控模式")
            print("安装方法: pip install watchdog")
            sys.exit(1)

        class PDFHandler(FileSystemEventHandler):
            def on_created(self, event):
                if event.src_path.endswith('.pdf'):
                    print(f"\n检测到新PDF: {event.src_path}")
                    result = process_single_pdf(event.src_path, config)
                    update_csv_log(result, config)

        observer = Observer()
        observer.schedule(
            PDFHandler(),
            config['paths']['input_dir'],
            recursive=False
        )
        observer.start()

        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
        observer.join()
