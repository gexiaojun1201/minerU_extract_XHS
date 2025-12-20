"""
MinerU API PDF解析模块
通过API调用MinerU服务解析PDF
"""

import os
import time
import requests
import logging
from pathlib import Path
from typing import Optional, Tuple


class MinerUParser:
    """MinerU API解析器"""

    def __init__(self, config: dict):
        self.config = config
        self.mineru_config = config.get('mineru', {})

        self.api_key = self.mineru_config.get('api_key', '')
        self.api_url = self.mineru_config.get('api_url', 'https://mineru.net/api/v4')
        self.model_version = self.mineru_config.get('model_version', 'vlm')

        self.poll_interval = self.mineru_config.get('poll_interval', 5)
        self.max_poll_time = self.mineru_config.get('max_poll_time', 600)

        if not self.api_key or self.api_key == 'YOUR_MINERU_API_KEY':
            raise ValueError("请在config.yaml中配置有效的MinerU API Key")

        self.logger = logging.getLogger(__name__)

    def _get_headers(self) -> dict:
        """获取API请求头"""
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "*/*"
        }

    def parse(self, pdf_path: str, pdf_url: Optional[str] = None) -> str:
        """
        解析PDF文件

        Args:
            pdf_path: PDF本地路径（用于生成输出路径）
            pdf_url: PDF的URL（如果提供，直接使用；否则需要上传）

        Returns:
            解析结果ZIP文件的本地路径
        """
        # 如果没有提供URL，需要先上传文件
        if not pdf_url:
            self.logger.info("未提供PDF URL，开始上传文件...")
            pdf_url = self._upload_file(pdf_path)
            self.logger.info(f"文件上传成功: {pdf_url}")

        # 创建解析任务
        task_id = self._create_task(pdf_url, pdf_path)
        self.logger.info(f"解析任务已创建，Task ID: {task_id}")

        # 轮询任务结果
        result_zip_url = self._poll_task_result(task_id)
        self.logger.info(f"解析完成，结果URL: {result_zip_url}")

        # 下载结果ZIP
        local_zip_path = self._download_result(result_zip_url, task_id)
        self.logger.info(f"结果已下载到: {local_zip_path}")

        return local_zip_path

    def _upload_file(self, pdf_path: str) -> str:
        """
        上传PDF文件到MinerU

        Args:
            pdf_path: PDF本地路径

        Returns:
            上传后的batch_id（用于后续查询任务）
        """
        pdf_path = Path(pdf_path)

        # 1. 申请上传链接
        url = f"{self.api_url}/file-urls/batch"
        data = {
            "files": [{"name": pdf_path.name}],
            "model_version": self.model_version
        }

        response = requests.post(url, headers=self._get_headers(), json=data)

        if response.status_code != 200:
            raise Exception(f"申请上传链接失败: {response.status_code} - {response.text}")

        result = response.json()
        if result.get('code') != 0:
            raise Exception(f"申请上传链接失败: {result.get('msg')}")

        batch_id = result['data']['batch_id']
        upload_url = result['data']['file_urls'][0]

        self.logger.info(f"获取上传链接成功，Batch ID: {batch_id}")

        # 2. 分块上传文件（避免大文件占用过多内存）
        chunk_size = 8192  # 8KB chunks
        with open(pdf_path, 'rb') as f:
            upload_response = requests.put(
                upload_url,
                data=iter(lambda: f.read(chunk_size), b'')
            )

        if upload_response.status_code != 200:
            raise Exception(f"文件上传失败: {upload_response.status_code}")

        self.logger.info("文件上传成功，等待系统自动提交解析任务...")

        # 3. 等待系统处理
        time.sleep(3)

        return batch_id  # 返回batch_id用于后续查询

    def _create_task(self, pdf_url_or_batch_id: str, pdf_path: str) -> str:
        """
        创建解析任务

        Args:
            pdf_url_or_batch_id: PDF URL或batch_id
            pdf_path: PDF本地路径（用于生成data_id）

        Returns:
            任务ID
        """
        # 如果是batch_id（UUID格式），则等待自动任务创建
        if len(pdf_url_or_batch_id) == 36 and '-' in pdf_url_or_batch_id:
            # 这是batch_id，通过batch查询接口获取task_id
            return self._get_task_from_batch(pdf_url_or_batch_id)

        # 否则是URL，创建单个任务
        url = f"{self.api_url}/extract/task"

        data = {
            "url": pdf_url_or_batch_id,
            "model_version": self.model_version,
            "is_ocr": self.mineru_config.get('enable_ocr', False),
            "enable_formula": self.mineru_config.get('enable_formula', True),
            "enable_table": self.mineru_config.get('enable_table', True),
            "language": self.mineru_config.get('language', 'ch'),
            "data_id": Path(pdf_path).stem
        }

        response = requests.post(url, headers=self._get_headers(), json=data)

        if response.status_code != 200:
            raise Exception(f"创建解析任务失败: {response.status_code} - {response.text}")

        result = response.json()
        if result.get('code') != 0:
            raise Exception(f"创建解析任务失败: {result.get('msg')}")

        return result['data']['task_id']

    def _get_task_from_batch(self, batch_id: str) -> str:
        """
        从batch_id获取task_id

        Args:
            batch_id: 批量任务ID

        Returns:
            任务ID
        """
        url = f"{self.api_url}/extract-results/batch/{batch_id}"

        max_wait = 30  # 最多等待30秒
        start_time = time.time()

        while time.time() - start_time < max_wait:
            response = requests.get(url, headers=self._get_headers())

            if response.status_code != 200:
                raise Exception(f"获取批量任务失败: {response.status_code} - {response.text}")

            result = response.json()
            if result.get('code') != 0:
                raise Exception(f"获取批量任务失败: {result.get('msg')}")

            extract_results = result['data'].get('extract_result', [])
            if extract_results and len(extract_results) > 0:
                first_result = extract_results[0]
                state = first_result.get('state')

                # 如果状态不是waiting-file，说明已经开始处理
                if state != 'waiting-file':
                    # 返回batch_id作为标识（后续用batch查询接口）
                    return batch_id

            time.sleep(2)

        raise Exception("等待任务创建超时")

    def _poll_task_result(self, task_id_or_batch_id: str) -> str:
        """
        轮询任务结果

        Args:
            task_id_or_batch_id: 任务ID或batch_id

        Returns:
            结果ZIP文件URL
        """
        # 判断是task_id还是batch_id
        is_batch = len(task_id_or_batch_id) == 36 and '-' in task_id_or_batch_id

        if is_batch:
            url = f"{self.api_url}/extract-results/batch/{task_id_or_batch_id}"
        else:
            url = f"{self.api_url}/extract/task/{task_id_or_batch_id}"

        start_time = time.time()
        last_progress = None

        while time.time() - start_time < self.max_poll_time:
            response = requests.get(url, headers=self._get_headers())

            if response.status_code != 200:
                raise Exception(f"查询任务失败: {response.status_code} - {response.text}")

            result = response.json()
            if result.get('code') != 0:
                raise Exception(f"查询任务失败: {result.get('msg')}")

            # 处理batch和单任务的返回格式差异
            if is_batch:
                extract_results = result['data'].get('extract_result', [])
                if not extract_results:
                    raise Exception("批量任务结果为空")
                task_data = extract_results[0]
            else:
                task_data = result['data']

            state = task_data.get('state')

            if state == 'done':
                return task_data.get('full_zip_url')
            elif state == 'failed':
                err_msg = task_data.get('err_msg', '未知错误')
                raise Exception(f"解析失败: {err_msg}")
            elif state == 'running':
                progress = task_data.get('extract_progress', {})
                if progress != last_progress:
                    extracted = progress.get('extracted_pages', 0)
                    total = progress.get('total_pages', 0)
                    self.logger.info(f"解析进度: {extracted}/{total}")
                    last_progress = progress
            elif state in ['pending', 'converting', 'waiting-file']:
                self.logger.info(f"任务状态: {state}")

            time.sleep(self.poll_interval)

        raise Exception("解析超时")

    def _download_result(self, zip_url: str, task_id: str) -> str:
        """
        下载解析结果ZIP文件

        Args:
            zip_url: ZIP文件URL
            task_id: 任务ID

        Returns:
            本地ZIP文件路径
        """
        # 创建临时目录
        temp_dir = Path(self.config['paths'].get('backup_dir', 'data/backup')) / 'temp'
        temp_dir.mkdir(parents=True, exist_ok=True)

        # 下载文件
        local_path = temp_dir / f"{task_id}.zip"

        response = requests.get(zip_url, stream=True)
        if response.status_code != 200:
            raise Exception(f"下载结果失败: {response.status_code}")

        with open(local_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        return str(local_path)


class MinerUParserLocal:
    """
    MinerU本地解析器（备用）
    如果需要本地解析，使用magic-pdf库
    """

    def __init__(self, config: dict):
        self.config = config
        self.logger = logging.getLogger(__name__)

        try:
            from magic_pdf.pdf_parse_union_core_v2 import pdf_parse_union
            self.pdf_parse_union = pdf_parse_union
            self.local_available = True
        except ImportError:
            self.logger.warning("magic-pdf未安装，本地解析不可用")
            self.local_available = False

    def parse(self, pdf_path: str) -> str:
        """
        本地解析PDF

        Args:
            pdf_path: PDF文件路径

        Returns:
            解析结果目录路径
        """
        if not self.local_available:
            raise Exception("本地解析不可用，请安装magic-pdf或使用API模式")

        # TODO: 实现本地解析逻辑
        raise NotImplementedError("本地解析功能尚未实现，请使用API模式")
