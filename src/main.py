"""
PDF论文图片提取 & 小红书文案生成器 - 主程序入口
支持命令行和GUI两种模式
"""

import argparse
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def main():
    """主入口"""
    parser = argparse.ArgumentParser(
        description="PDF论文图片提取 & 小红书文案生成器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 启动GUI界面（默认）
  python -m src.main --gui

  # 处理单个PDF文件
  python -m src.main --pdf paper.pdf

  # 监控input目录
  python -m src.main --watch

  # 跳过重复检测
  python -m src.main --pdf paper.pdf --no-duplicate-check
        """
    )

    parser.add_argument(
        "--gui",
        action="store_true",
        help="启动GUI界面（默认）"
    )
    parser.add_argument(
        "--pdf",
        type=str,
        help="指定要处理的PDF文件路径（命令行模式）"
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="监控input目录，自动处理新PDF"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="配置文件路径（默认: config/config.yaml）"
    )
    parser.add_argument(
        "--no-duplicate-check",
        action="store_true",
        help="禁用重复检测"
    )

    args = parser.parse_args()

    # 如果没有指定任何模式，默认启动GUI
    if not args.pdf and not args.watch:
        args.gui = True

    if args.gui:
        # 启动GUI
        from src.gui_app import main as gui_main
        gui_main()
    else:
        # 命令行模式
        from src.cli_processor import process_cli
        process_cli(args)


if __name__ == "__main__":
    main()
