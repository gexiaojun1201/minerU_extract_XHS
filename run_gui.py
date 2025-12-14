#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PyCharm快速启动脚本
双击或在PyCharm中运行此文件即可启动GUI
"""

import os
import sys

# 确保工作目录正确
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 添加路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 启动GUI
from src.gui_app import main

if __name__ == "__main__":
    print("=" * 60)
    print("PDF论文 → 小红书文案生成器")
    print("=" * 60)
    print()
    print("正在启动GUI界面...")
    print()
    main()
