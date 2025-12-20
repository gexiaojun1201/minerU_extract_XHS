"""
工具函数模块
"""

import os
import re
import csv
import yaml
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    print("警告: PyMuPDF未安装，PDF标题提取功能受限")


def load_config(config_path: str) -> dict:
    """加载配置文件"""
    config_path = Path(config_path)

    if not config_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def setup_logging(config: dict):
    """设置日志"""
    logs_dir = Path(config['paths'].get('logs_dir', 'logs'))
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / 'app.log'

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )


def get_pdf_title(pdf_path: str) -> str:
    """从PDF中提取标题"""
    if not HAS_PYMUPDF:
        return Path(pdf_path).stem

    doc = None
    try:
        doc = fitz.open(pdf_path)

        # 尝试从元数据获取标题
        metadata = doc.metadata
        if metadata and metadata.get('title'):
            title = metadata['title'].strip()
            if title:
                return title

        # 尝试从第一页提取标题
        if len(doc) > 0:
            first_page = doc[0]
            blocks = first_page.get_text("dict")["blocks"]

            max_size = 0
            title = ""

            for block in blocks:
                if "lines" in block:
                    for line in block["lines"]:
                        for span in line["spans"]:
                            if span["size"] > max_size:
                                max_size = span["size"]
                                title = span["text"].strip()

            if title:
                return title

    except Exception as e:
        print(f"警告: 无法从PDF提取标题: {e}")
    finally:
        if doc is not None:
            doc.close()

    return Path(pdf_path).stem


def generate_unique_id(title: str) -> str:
    """基于标题生成唯一ID"""
    # 简化标题
    simple_title = re.sub(r'[^a-zA-Z0-9\u4e00-\u9fff]', '_', title)
    simple_title = re.sub(r'_+', '_', simple_title).strip('_')
    simple_title = simple_title[:30]

    # 生成hash
    hash_input = f"{title}_{datetime.now().isoformat()}"
    hash_value = hashlib.md5(hash_input.encode()).hexdigest()[:8]

    # 时间戳
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    return f"{simple_title}_{hash_value}_{timestamp}"


def calculate_file_hash(file_path: str) -> str:
    """计算文件MD5 hash"""
    hasher = hashlib.md5()
    with open(file_path, 'rb') as f:
        # 分块读取大文件
        for chunk in iter(lambda: f.read(8192), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def update_csv_log(result: Dict[str, Any], config: dict):
    """更新CSV处理日志"""
    csv_file = Path(config['processing']['csv_file'])
    csv_file.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        'id',
        'title',
        'status',
        'start_time',
        'end_time',
        'duration_seconds',
        'image_count',
        'content_generated',
        'results_path',
        'error_message',
        'processed_date',
        'model_used',
        'is_duplicate',
        'file_hash'
    ]

    # 计算处理耗时
    duration = None
    if result.get('start_time') and result.get('end_time'):
        try:
            start = datetime.fromisoformat(result['start_time'])
            end = datetime.fromisoformat(result['end_time'])
            duration = (end - start).total_seconds()
        except (ValueError, TypeError) as e:
            logging.warning(f"无法计算处理耗时: {e}")

    row = {
        'id': result.get('id', ''),
        'title': result.get('title', ''),
        'status': result.get('status', 'unknown'),
        'start_time': result.get('start_time', ''),
        'end_time': result.get('end_time', ''),
        'duration_seconds': duration,
        'image_count': result.get('image_count', 0),
        'content_generated': result.get('content_generated', False),
        'results_path': result.get('results_path', ''),
        'error_message': result.get('error_message', ''),
        'processed_date': datetime.now().strftime('%Y-%m-%d'),
        'model_used': config.get('gemini', {}).get('model', 'unknown'),
        'is_duplicate': result.get('is_duplicate', False),
        'file_hash': result.get('file_hash', '')
    }

    file_exists = csv_file.exists()

    with open(csv_file, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)

        if not file_exists:
            writer.writeheader()

        writer.writerow(row)


def get_csv_stats(config: dict) -> Dict[str, Any]:
    """获取CSV统计信息"""
    csv_file = Path(config['processing']['csv_file'])

    if not csv_file.exists():
        return {
            'total_processed': 0,
            'success_count': 0,
            'failed_count': 0,
            'skipped_count': 0,
            'total_images': 0
        }

    stats = {
        'total_processed': 0,
        'success_count': 0,
        'failed_count': 0,
        'skipped_count': 0,
        'total_images': 0,
        'avg_duration': 0
    }

    durations = []

    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            stats['total_processed'] += 1

            status = row.get('status', '')
            if status == 'success':
                stats['success_count'] += 1
            elif status == 'failed':
                stats['failed_count'] += 1
            elif status == 'skipped':
                stats['skipped_count'] += 1

            if row.get('image_count'):
                try:
                    stats['total_images'] += int(row['image_count'])
                except (ValueError, TypeError):
                    pass

            if row.get('duration_seconds'):
                try:
                    durations.append(float(row['duration_seconds']))
                except (ValueError, TypeError):
                    pass

    if durations:
        stats['avg_duration'] = sum(durations) / len(durations)

    return stats
