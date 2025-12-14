# PDF论文 → 小红书文案生成器 🎯

将学术论文PDF一键转化为小红书风格文案！

## ✨ 功能特点

- 🖱️ **拖拽操作** - 直接拖PDF到窗口即可处理
- 📦 **完整备份** - PDF原文件 + 解析结果全部备份
- 🔍 **智能去重** - 基于文件内容hash防止重复处理
- 🖼️ **图片提取** - 自动提取论文中的图表
- ✍️ **AI文案** - Gemini生成专业小红书文案
- 📊 **处理记录** - CSV完整记录所有处理历史
- 🌐 **云端解析** - 使用MinerU API云端解析PDF

## 📁 项目结构

```
minerU_extract_XHS/
├── config/
│   ├── config.yaml              # 配置文件
│   └── prompts/
│       └── xiaohongshu_prompt.txt   # 小红书文案prompt
├── src/
│   ├── __init__.py
│   ├── main.py                  # 主程序入口
│   ├── gui_app.py               # GUI拖拽界面
│   ├── pdf_parser.py            # MinerU API解析模块
│   ├── image_extractor.py       # 图片提取模块
│   ├── gemini_generator.py      # Gemini文案生成模块
│   ├── file_manager.py          # 文件管理模块
│   ├── duplicate_checker.py     # 防重复检测模块
│   ├── cli_processor.py         # 命令行处理器
│   └── utils.py                 # 工具函数
├── data/
│   ├── input/                   # PDF输入目录（监控用）
│   ├── backup/                  # 备份目录
│   │   └── {ID}/
│   │       ├── original.pdf     # 原始PDF备份
│   │       └── parsed/          # MinerU解析结果
│   ├── images/                  # 提取的图片
│   │   └── {ID}/
│   └── results/                 # 最终结果
│       └── {ID}/
│           ├── images/
│           └── content.md
├── logs/
│   ├── processing.csv           # 处理记录
│   └── duplicates.json          # 重复检测记录
├── run_gui.py                   # GUI启动脚本
├── requirements.txt
└── README.md
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置API Key

编辑 `config/config.yaml`:

```yaml
# Gemini API配置
gemini:
  api_key: "你的GEMINI_API_KEY"  # 必须配置

# MinerU API配置
mineru:
  api_key: "你的MINERU_API_KEY"  # 必须配置
```

**获取API Key:**

- **Gemini API Key**: 访问 [Google AI Studio](https://makersuite.google.com/app/apikey)
- **MinerU API Key**: 访问 [MinerU官网](https://mineru.net/) 申请Token

### 3. 启动程序

#### 方式一：双击运行（推荐）

```
双击 run_gui.py
```

#### 方式二：PyCharm运行

```
右键 run_gui.py → Run 'run_gui'
```

#### 方式三：命令行

```bash
# GUI模式
python run_gui.py

# 或
python -m src.main --gui
```

## 📖 使用说明

### GUI模式

1. **启动程序** - 运行 `run_gui.py`
2. **拖拽PDF** - 将PDF文件拖到窗口的拖拽区域
3. **等待处理** - 系统自动完成以下步骤：
   - 检查重复
   - 备份原始PDF
   - MinerU云端解析
   - 提取图片
   - Gemini生成文案
   - 打包结果
4. **查看结果** - 点击"打开结果文件夹"查看生成的文案和图片

### 命令行模式

```bash
# 处理单个PDF
python -m src.main --pdf paper.pdf

# 监控input目录（自动处理新PDF）
python -m src.main --watch

# 跳过重复检测
python -m src.main --pdf paper.pdf --no-duplicate-check
```

## ⚙️ 配置说明

### 防重复设置

```yaml
duplicate_check:
  enabled: true
  method: "hash"      # hash/title/both
  on_duplicate: "ask" # skip/ask/rename
```

- **method**:
  - `hash`: 基于文件内容MD5检测
  - `title`: 基于论文标题检测
  - `both`: 两种方式都检测

- **on_duplicate**:
  - `skip`: 自动跳过重复文件
  - `ask`: 询问用户是否继续
  - `rename`: 重命名并继续处理

### MinerU API配置

```yaml
mineru:
  api_key: "YOUR_MINERU_API_KEY"
  api_url: "https://mineru.net/api/v4"
  model_version: "vlm"  # pipeline 或 vlm
  poll_interval: 5      # 轮询间隔(秒)
  max_poll_time: 600    # 最大轮询时间(秒)
```

### Gemini配置

```yaml
gemini:
  api_key: "YOUR_GEMINI_API_KEY"
  model: "gemini-2.0-flash-exp"
  max_tokens: 4096
  temperature: 0.7
```

## 📊 处理流程

```
1. 检查重复 → 2. 读取PDF信息 → 3. 备份原始PDF
    ↓
4. MinerU API解析 → 5. 提取图片 → 6. Gemini生成文案
    ↓
7. 打包结果（images + content.md）
```

## 🗂️ 输出结果

每个处理完的PDF会生成以下文件：

```
data/results/{ID}/
├── images/           # 提取的图片
│   ├── image_001.png
│   ├── image_002.png
│   └── ...
├── content.md        # 生成的小红书文案
└── README.md         # 结果说明
```

## 📝 生成的文案格式

生成的小红书文案包含：

1. **5个备选标题** - 不同风格供选择
2. **正文内容** - 通俗易懂的论文解读
3. **推荐标签** - 10-15个相关标签
4. **图片使用建议** - 图片展示顺序和说明
5. **发布建议** - 最佳时间、目标受众等

## 🔧 故障排除

### tkinterdnd2安装失败

**Windows:**
```bash
pip install tkinterdnd2
```

**Linux:**
```bash
sudo apt-get install python3-tk
pip install tkinterdnd2
```

**macOS:**
```bash
brew install python-tk
pip install tkinterdnd2
```

### PyMuPDF安装问题

```bash
pip install --upgrade pymupdf
```

### Gemini API调用失败

1. 检查API Key是否正确
2. 确认网络连接（可能需要代理）
3. 查看API配额是否用完

### MinerU API失败

1. 检查API Token是否有效
2. 确认文件大小不超过200MB
3. 查看API调用额度

## 📌 注意事项

1. **文件限制**:
   - PDF文件大小不超过200MB
   - 页数不超过600页

2. **API额度**:
   - MinerU每天2000页免费额度
   - Gemini有调用频率限制

3. **网络要求**:
   - 需要稳定的网络连接
   - 部分地区可能需要代理

## 🤝 贡献

欢迎提交Issue和Pull Request！

## 📄 License

MIT License

## 🙏 致谢

- [MinerU](https://github.com/opendatalab/MinerU) - PDF解析
- [Google Gemini](https://ai.google.dev/) - AI文案生成
- [tkinterdnd2](https://github.com/pmgagne/tkinterdnd2) - 拖拽功能

---

**Made with ❤️ for 小红书创作者**
