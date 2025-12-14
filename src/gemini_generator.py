"""
Gemini文案生成模块
使用Google Gemini API生成小红书文案
"""

import logging
from pathlib import Path
from typing import List, Optional

import google.generativeai as genai
from PIL import Image


class GeminiGenerator:
    """Gemini文案生成器"""

    def __init__(self, config: dict):
        self.config = config
        self.gemini_config = config.get('gemini', {})

        self.api_key = self.gemini_config.get('api_key', '')
        self.model_name = self.gemini_config.get('model', 'gemini-2.0-flash-exp')
        self.max_tokens = self.gemini_config.get('max_tokens', 4096)
        self.temperature = self.gemini_config.get('temperature', 0.7)

        if not self.api_key or self.api_key == 'YOUR_GEMINI_API_KEY':
            raise ValueError("请在config.yaml中配置有效的Gemini API Key")

        # 配置API
        genai.configure(api_key=self.api_key)

        # 创建模型
        self.model = genai.GenerativeModel(self.model_name)

        self.logger = logging.getLogger(__name__)

    def generate_content(
        self,
        images: List[str],
        paper_title: str,
        paper_content: str,
        prompt_template: str
    ) -> str:
        """
        生成小红书文案

        Args:
            images: 图片文件路径列表
            paper_title: 论文标题
            paper_content: 论文内容
            prompt_template: Prompt模板

        Returns:
            生成的文案内容
        """
        try:
            # 准备图片
            pil_images = []
            for img_path in images[:10]:  # 最多10张图片
                try:
                    img = Image.open(img_path)
                    pil_images.append(img)
                except Exception as e:
                    self.logger.warning(f"无法加载图片 {img_path}: {e}")

            # 准备prompt
            # 提取摘要（取前500字符）
            paper_abstract = paper_content[:500] if paper_content else "无摘要"

            # 填充模板
            prompt = prompt_template.format(
                paper_title=paper_title,
                paper_abstract=paper_abstract
            )

            # 构建内容列表
            content_parts = [prompt]
            content_parts.extend(pil_images)

            self.logger.info(f"开始生成文案，使用 {len(pil_images)} 张图片")

            # 调用Gemini API
            response = self.model.generate_content(
                content_parts,
                generation_config=genai.GenerationConfig(
                    max_output_tokens=self.max_tokens,
                    temperature=self.temperature,
                )
            )

            # 提取文案
            content = response.text

            self.logger.info("文案生成成功")

            return content

        except Exception as e:
            self.logger.error(f"文案生成失败: {e}")
            raise Exception(f"Gemini文案生成失败: {e}")

    def generate_content_text_only(
        self,
        paper_title: str,
        paper_content: str,
        prompt_template: str
    ) -> str:
        """
        仅使用文本生成文案（无图片）

        Args:
            paper_title: 论文标题
            paper_content: 论文内容
            prompt_template: Prompt模板

        Returns:
            生成的文案内容
        """
        try:
            # 准备prompt
            paper_abstract = paper_content[:500] if paper_content else "无摘要"

            prompt = prompt_template.format(
                paper_title=paper_title,
                paper_abstract=paper_abstract
            )

            # 添加说明
            prompt += "\n\n注意：本次未提供图片，请基于文本信息生成文案。"

            self.logger.info("开始生成文案（纯文本模式）")

            # 调用Gemini API
            response = self.model.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    max_output_tokens=self.max_tokens,
                    temperature=self.temperature,
                )
            )

            content = response.text

            self.logger.info("文案生成成功")

            return content

        except Exception as e:
            self.logger.error(f"文案生成失败: {e}")
            raise Exception(f"Gemini文案生成失败: {e}")
