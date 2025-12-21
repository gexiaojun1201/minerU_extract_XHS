"""
文件管理模块
负责文件的解压、备份、整理和打包
"""

import shutil
import zipfile
from pathlib import Path
from typing import Optional
from datetime import datetime


class FileManager:
    """文件管理器"""

    def __init__(self, config: dict):
        self.config = config
        self.paths = config['paths']

    def ensure_directories(self):
        """确保所有必要的目录存在"""
        for key, path in self.paths.items():
            if key.endswith('_dir'):
                Path(path).mkdir(parents=True, exist_ok=True)

        # 确保logs目录存在
        Path(self.paths.get('logs_dir', 'logs')).mkdir(parents=True, exist_ok=True)

    def backup_original_pdf(self, pdf_path: str, unique_id: str) -> Path:
        """
        备份原始PDF文件

        Args:
            pdf_path: 原PDF路径
            unique_id: 唯一ID

        Returns:
            备份后的PDF路径
        """
        pdf_path = Path(pdf_path)

        # 创建备份目录
        backup_dir = Path(self.paths['backup_dir']) / unique_id
        backup_dir.mkdir(parents=True, exist_ok=True)

        # 复制PDF
        backup_pdf = backup_dir / "original.pdf"
        shutil.copy2(pdf_path, backup_pdf)

        return backup_pdf

    def backup_parsed_result(
        self,
        parsed_path: str,
        unique_id: str
    ) -> Path:
        """
        备份MinerU解析结果

        Args:
            parsed_path: 解析结果路径（可能是zip或目录）
            unique_id: 唯一ID

        Returns:
            备份目录路径
        """
        parsed_path = Path(parsed_path)

        # 备份目录
        backup_dir = Path(self.paths['backup_dir']) / unique_id / "parsed"
        backup_dir.mkdir(parents=True, exist_ok=True)

        try:
            # 如果是zip文件，解压到备份目录
            if parsed_path.suffix.lower() == '.zip':
                with zipfile.ZipFile(parsed_path, 'r') as zip_ref:
                    zip_ref.extractall(backup_dir)
                # 只有在成功解压后才删除原zip
                parsed_path.unlink()
            # 如果是目录，复制过去
            elif parsed_path.is_dir():
                shutil.copytree(parsed_path, backup_dir, dirs_exist_ok=True)
                # 只有在成功复制后才删除原目录
                shutil.rmtree(parsed_path)
            else:
                # 单文件，复制过去
                shutil.copy2(parsed_path, backup_dir / parsed_path.name)
                # 删除原文件
                parsed_path.unlink()
        except Exception as e:
            # 如果备份失败，清理可能部分创建的备份目录
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            raise Exception(f"备份解析结果失败: {e}")

        return backup_dir

    def extract_and_backup(
        self,
        zip_path: str,
        unique_id: str,
        delete_zip: bool = True,
        delete_pdf: bool = False
    ) -> Path:
        """
        解压zip文件并备份内容（兼容旧接口）

        Args:
            zip_path: zip文件路径
            unique_id: 唯一ID
            delete_zip: 是否删除原zip文件
            delete_pdf: 是否删除原PDF文件

        Returns:
            备份目录路径
        """
        return self.backup_parsed_result(zip_path, unique_id)

    def read_prompt_template(self) -> str:
        """
        读取Prompt模板文件

        Returns:
            Prompt模板内容
        """
        prompt_file = Path(self.paths['prompt_file'])

        if not prompt_file.exists():
            raise FileNotFoundError(f"Prompt文件不存在: {prompt_file}")

        return prompt_file.read_text(encoding='utf-8')

    def package_results(
        self,
        unique_id: str,
        images: list,
        content: str
    ) -> Path:
        """
        打包结果到results文件夹

        Args:
            unique_id: 唯一ID
            images: 图片文件列表
            content: 生成的文案内容

        Returns:
            结果目录路径
        """
        # 创建结果目录
        results_dir = Path(self.paths['results_dir']) / unique_id
        results_dir.mkdir(parents=True, exist_ok=True)

        # 创建图片子目录
        images_subdir = results_dir / 'images'
        images_subdir.mkdir(exist_ok=True)

        # 复制图片
        for img_path in images:
            img_path = Path(img_path)
            if img_path.exists():
                shutil.copy2(img_path, images_subdir / img_path.name)

        # 保存文案内容
        content_file = results_dir / 'content.md'
        content_file.write_text(content, encoding='utf-8')

        # 创建README文件
        readme_content = f"""# {unique_id}

## 文件说明

- `content.md`: 生成的小红书文案
- `images/`: 论文中提取的图片

## 生成时间

{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## 图片列表

共 {len(images)} 张图片：

"""
        for img in images:
            readme_content += f"- {Path(img).name}\n"

        readme_file = results_dir / 'README.md'
        readme_file.write_text(readme_content, encoding='utf-8')

        return results_dir

    def get_backup_path(self, unique_id: str) -> Optional[Path]:
        """获取指定ID的备份路径"""
        backup_dir = Path(self.paths['backup_dir']) / unique_id
        if backup_dir.exists():
            return backup_dir
        return None

    def get_results_path(self, unique_id: str) -> Optional[Path]:
        """获取指定ID的结果路径"""
        results_dir = Path(self.paths['results_dir']) / unique_id
        if results_dir.exists():
            return results_dir
        return None
