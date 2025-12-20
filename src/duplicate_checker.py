"""
防重复检测模块
基于文件hash和标题进行重复检测
"""

import json
import re
from pathlib import Path
from typing import Tuple, Optional, Dict, Any
from datetime import datetime

from .utils import calculate_file_hash


class DuplicateChecker:
    """重复文件检测器"""

    def __init__(self, config: dict):
        self.config = config
        self.enabled = config.get('duplicate_check', {}).get('enabled', True)
        self.method = config.get('duplicate_check', {}).get('method', 'hash')

        # 重复记录文件
        self.records_file = Path(config['processing'].get(
            'duplicates_file',
            'logs/duplicates.json'
        ))

        # 加载已有记录
        self.records = self._load_records()

    def _load_records(self) -> Dict[str, Any]:
        """加载重复检测记录"""
        if self.records_file.exists():
            try:
                with open(self.records_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError, IOError) as e:
                # 记录文件损坏或读取失败，使用空记录
                import logging
                logging.warning(f"无法加载重复检测记录: {e}")
        return {
            "by_hash": {},      # {hash: {id, title, path, time}}
            "by_title": {},     # {normalized_title: {id, hash, path, time}}
            "processed": []     # 处理历史列表
        }

    def _save_records(self):
        """保存重复检测记录"""
        self.records_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.records_file, 'w', encoding='utf-8') as f:
            json.dump(self.records, f, ensure_ascii=False, indent=2)

    def _normalize_title(self, title: str) -> str:
        """标准化标题用于比较"""
        # 转小写，移除特殊字符，压缩空格
        title = title.lower()
        title = re.sub(r'[^\w\s\u4e00-\u9fff]', '', title)
        title = re.sub(r'\s+', ' ', title).strip()
        return title

    def check(self, pdf_path: str, title: Optional[str] = None) -> Tuple[bool, str]:
        """
        检查文件是否重复

        Args:
            pdf_path: PDF文件路径
            title: 论文标题（可选）

        Returns:
            (是否重复, 重复信息)
        """
        if not self.enabled:
            return False, ""

        pdf_path = str(pdf_path)

        # 计算文件hash
        file_hash = calculate_file_hash(pdf_path)

        # 检查hash重复
        if self.method in ['hash', 'both']:
            if file_hash in self.records['by_hash']:
                info = self.records['by_hash'][file_hash]
                return True, f"内容相同 (ID: {info['id']}, 标题: {info['title']})"

        # 检查标题重复
        if self.method in ['title', 'both'] and title:
            normalized = self._normalize_title(title)
            if normalized in self.records['by_title']:
                info = self.records['by_title'][normalized]
                return True, f"标题相同 (ID: {info['id']}, Hash: {info['hash'][:8]}...)"

        return False, ""

    def record(self, pdf_path: str, unique_id: str, title: str):
        """
        记录已处理的文件

        Args:
            pdf_path: PDF文件路径
            unique_id: 唯一ID
            title: 论文标题
        """
        pdf_path = str(pdf_path)
        file_hash = calculate_file_hash(pdf_path)
        normalized_title = self._normalize_title(title)
        timestamp = datetime.now().isoformat()

        # 记录hash映射
        self.records['by_hash'][file_hash] = {
            'id': unique_id,
            'title': title,
            'path': pdf_path,
            'time': timestamp
        }

        # 记录标题映射
        self.records['by_title'][normalized_title] = {
            'id': unique_id,
            'hash': file_hash,
            'path': pdf_path,
            'time': timestamp
        }

        # 添加到历史
        self.records['processed'].append({
            'id': unique_id,
            'title': title,
            'hash': file_hash,
            'path': pdf_path,
            'time': timestamp
        })

        # 保存
        self._save_records()

    def get_history(self) -> list:
        """获取处理历史"""
        return self.records.get('processed', [])

    def clear_records(self):
        """清空所有记录"""
        self.records = {
            "by_hash": {},
            "by_title": {},
            "processed": []
        }
        self._save_records()

    def remove_record(self, unique_id: str):
        """
        移除指定ID的记录

        Args:
            unique_id: 要移除的唯一ID
        """
        # 从hash映射中移除
        hashes_to_remove = [
            h for h, info in self.records['by_hash'].items()
            if info['id'] == unique_id
        ]
        for h in hashes_to_remove:
            del self.records['by_hash'][h]

        # 从标题映射中移除
        titles_to_remove = [
            t for t, info in self.records['by_title'].items()
            if info['id'] == unique_id
        ]
        for t in titles_to_remove:
            del self.records['by_title'][t]

        # 从历史中移除
        self.records['processed'] = [
            p for p in self.records['processed']
            if p['id'] != unique_id
        ]

        self._save_records()
