"""
图片提取模块
从MinerU解析结果中提取图片
"""

import shutil
from pathlib import Path
from typing import Tuple, List


class ImageExtractor:
    """图片提取器"""

    def __init__(self, config: dict):
        self.config = config
        self.supported_formats = config.get('processing', {}).get(
            'supported_image_formats',
            ['.png', '.jpg', '.jpeg', '.webp', '.gif']
        )
        self.max_images = config.get('processing', {}).get('max_images_per_pdf', 20)

    def extract_images(
        self,
        backup_path: Path,
        unique_id: str
    ) -> Tuple[Path, List[str]]:
        """
        从MinerU解析结果中提取图片

        Args:
            backup_path: MinerU解析结果备份目录
            unique_id: 唯一ID

        Returns:
            (图片目录, 图片文件列表)
        """
        # 创建图片输出目录
        images_dir = Path(self.config['paths']['images_dir']) / unique_id
        images_dir.mkdir(parents=True, exist_ok=True)

        # 查找所有图片文件
        image_files = []
        backup_path = Path(backup_path)

        # MinerU解析结果通常在images子目录中
        possible_image_dirs = [
            backup_path / 'images',
            backup_path / 'auto' / 'images',
            backup_path,
        ]

        for img_dir in possible_image_dirs:
            if not img_dir.exists():
                continue

            for ext in self.supported_formats:
                found_images = list(img_dir.glob(f'**/*{ext}'))
                image_files.extend(found_images)

        # 去重并排序
        image_files = list(set(image_files))
        image_files.sort(key=lambda x: x.name)

        # 限制图片数量
        if len(image_files) > self.max_images:
            image_files = image_files[:self.max_images]

        # 复制图片到输出目录
        copied_images = []
        for i, img_path in enumerate(image_files):
            # 生成新文件名：保留原扩展名，使用序号命名
            new_name = f"image_{i+1:03d}{img_path.suffix}"
            dest_path = images_dir / new_name

            shutil.copy2(img_path, dest_path)
            copied_images.append(str(dest_path))

        return images_dir, copied_images

    def get_paper_text(self, backup_path: Path) -> str:
        """
        从MinerU解析结果中获取论文文本内容

        Args:
            backup_path: MinerU解析结果备份目录

        Returns:
            论文文本内容（markdown格式）
        """
        backup_path = Path(backup_path)

        # 查找markdown文件
        md_files = list(backup_path.glob('**/*.md'))

        if not md_files:
            return ""

        # 通常主要内容在第一个.md文件中
        # 或者名为content.md、auto.md等
        primary_md = None
        for md_file in md_files:
            if md_file.name in ['content.md', 'auto.md', 'output.md']:
                primary_md = md_file
                break

        if not primary_md:
            primary_md = md_files[0]

        try:
            content = primary_md.read_text(encoding='utf-8')
            # 限制长度（避免过长）
            if len(content) > 10000:
                content = content[:10000] + "\n\n[内容过长，已截断...]"
            return content
        except Exception as e:
            print(f"读取论文文本失败: {e}")
            return ""

    def get_paper_abstract(self, backup_path: Path) -> str:
        """
        尝试从论文中提取摘要

        Args:
            backup_path: MinerU解析结果备份目录

        Returns:
            论文摘要
        """
        content = self.get_paper_text(backup_path)

        if not content:
            return ""

        # 简单的摘要提取逻辑
        # 查找Abstract, 摘要等关键词
        import re

        # 查找Abstract部分
        abstract_patterns = [
            r'(?i)abstract[:\s]*\n(.*?)(?=\n\n|\n#|\nkeywords|\nintroduction)',
            r'摘\s*要[:\s]*\n(.*?)(?=\n\n|\n#|\n关键词)',
        ]

        for pattern in abstract_patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                abstract = match.group(1).strip()
                # 限制长度
                if len(abstract) > 1000:
                    abstract = abstract[:1000] + "..."
                return abstract

        # 如果找不到，返回前500字符
        first_part = content[:500].strip()
        if first_part:
            return first_part + "..."

        return ""
