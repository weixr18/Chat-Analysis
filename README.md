# Chat Analysis / 微信群聊分析工具

## 项目简介 | Introduction

微信/QQ群聊导出数据的分析工具，提供**基础统计分析**和**LLM话题提取**两大功能模块。

A toolkit for analyzing exported WeChat/QQ group chat data, with two modules: **basic statistical analysis** and **LLM-based topic extraction**.

### 基础统计 | Basic Statistics

- **水群天梯** — 总榜与分时段（半年）消息数/字数排行榜
- **群热度曲线** — 按日/按月统计群聊消息量变化趋势
- **个人水群曲线** — 按日/按周/按月统计指定用户的活跃度
- **词云生成** — 基于 jieba 分词，生成总词云与月度词云

<!-- EN -->
- **Activity Leaderboard** — Overall and half-yearly rankings by message count / word count
- **Group Activity Curve** — Daily and monthly message volume trends
- **User Activity Curve** — Per-user daily, weekly, and monthly activity charts
- **Word Cloud** — Overall and monthly word clouds using jieba Chinese word segmentation

### LLM 话题提取 | LLM Topic Extraction

- 将每月聊天记录发送给大语言模型，自动识别话题及其起止时间
- 支持多种 LLM 提供商：阿里通义千问、智谱 GLM、Moonshot、DeepSeek、NVIDIA 托管模型、本地 SGLang 部署
- 支持串行 API、批量 API、批量文件 API 和本地推理等多种调用方式

<!-- EN -->
- Sends monthly chat logs to an LLM to automatically identify conversation topics with start/end timestamps
- Supports multiple providers: Alibaba Qwen, Zhipu GLM, Moonshot, DeepSeek, NVIDIA-hosted models, and local SGLang deployment
- Supports serial API, batch API, batch file API, and local inference

---

## 项目结构 | Project Structure

```
Chat-Analysis/
├── scripts/                         # 基础统计模块 | Basic analysis
│   ├── f_params.py                  # 用户配置（需自行创建，已gitignore）| User config (create your own)
│   ├── utils.py                     # 命令行参数解析 | CLI argument parsing
│   ├── preprocess.py                # 原始数据预处理 | Data preprocessing
│   ├── stats.py                     # 统计与图表生成 | Statistics & charting
│   ├── word_cloud.py                # 词云生成 | Word cloud generation
│   ├── f_stop_words.py              # 停用词表 | Stop words list
│   └── txt2origin_csv.py            # 旧格式转换工具 | Legacy format converter
├── llm_topic/                       # LLM话题提取模块 | LLM topic extraction
│   ├── f_params.py                  # LLM配置（API密钥等）| LLM config (API keys, etc.)
│   ├── utils.py                     # 核心工具（模型初始化、输入分片、结果解析）| Core utilities
│   ├── llm_preprocess.py            # 准备LLM输入数据 | Prepare LLM input
│   ├── llm_topic_serial_api.py      # 串行API调用 | Serial API calls
│   ├── llm_topic_batch_api.py       # 批量API调用（智谱）| Batch API (Zhipu)
│   ├── llm_topic_batch_file.py      # 批量文件API（NVIDIA）| Batch file API (NVIDIA)
│   ├── llm_topic_local.py           # 本地SGLang推理 | Local SGLang inference
│   ├── llm_postprocess.py           # 结果后处理（JSON→CSV）| Post-processing (JSON to CSV)
│   └── test_llm.py                  # API连通性测试 | API connectivity test
├── data/                            # 数据目录（已gitignore）| Data directory (gitignored)
│   └── {ChatCode}/
│       ├── origin/                  # 原始导出文件（.csv, .txt）| Raw exported files
│       ├── cleaned/                 # 清洗后数据 | Cleaned data
│       ├── merged/                  # 按月合并文本 | Per-month merged text
│       └── llm/                     # LLM输入/输出 | LLM input/output
├── res/                             # 生成结果（图表、词云）| Generated results (charts, word clouds)
├── docs/                            # 文档（部署指南、报告模板）| Documentation & reports
├── run.sh                           # 一键运行基础统计 | Run basic analysis pipeline
└── run_llm.sh                       # 一键运行LLM预处理 | Run LLM preprocessing
```

### 数据处理流程 | Data Pipeline

```
origin/*.csv + origin/*.txt
  └─> preprocess.py ──> cleaned/ + merged/
        ├─> stats.py ──> res/{chat}/*.png
        ├─> word_cloud.py ──> res/{chat}/wordcloud/*.png
        └─> llm_preprocess.py ──> llm/input/ + llm/start.json
              └─> llm_topic_*.py ──> llm/output/
                    └─> llm_postprocess.py ──> llm/topics.csv + llm/pure_topics.txt
```

---

## 快速开始 | Getting Started

### 1. 安装依赖 | Install Dependencies

```sh
pip install pandas numpy matplotlib jieba wordcloud openai tqdm
```

系统需要安装中文字体：
- matplotlib 使用 **SimHei**（黑体）渲染中文
- wordcloud 使用 **msyh.ttc**（微软雅黑）渲染中文

<!-- EN -->
System requirements: Chinese fonts must be installed.
- matplotlib uses **SimHei** for Chinese text rendering
- wordcloud uses **msyh.ttc** (Microsoft YaHei) for Chinese text rendering

### 2. 配置 | Configuration

创建 `scripts/f_params.py` 文件，配置以下字典变量：

Create `scripts/f_params.py` and configure the following dictionary variables:

```python
months = {
    "宿舍群": [
        '2023-9', '2023-10', '2023-11', '2023-12',
        '2024-1', '2024-2', '2024-3', '2024-4', '2024-5', '2024-6',
        '2024-7', '2024-8', '2024-9', '2024-10', '2024-11', '2024-12',
        '2025-1',
    ],  # 聊天记录的时间范围（按月）| Chat time range (by month)
}

txt_paths = {
    "宿舍群": [
        '../data/宿舍群/origin/宿舍群.txt',
    ],  # 导出的txt文件路径（包含链接消息），可添加多个 | Exported txt paths (link messages), supports multiple
}

csv_paths = {
    "宿舍群": [
        '../data/宿舍群/origin/宿舍群.csv',
    ],  # 导出的csv文件路径（包含文本消息），可添加多个 | Exported csv paths (text messages), supports multiple
}

periods = {
    "宿舍群": [
        ('2024-01-01', '2024-06-30'),
        ('2024-07-01', '2024-12-31'),
        ('2025-01-01', '2025-06-30'),
    ],  # 分时段统计的日期范围 | Date ranges for half-year ranking analysis
}

user_lists = {
    "宿舍群": [
        'AAA坦克租赁', '𝓚𝓲𝓻𝓪☆彡星空の猫', '量子波动养生大师',
    ],  # 需要生成个人活跃度曲线的用户ID | User IDs to generate individual activity charts
}
```

每个群聊需要一个唯一的 **ChatCode**（中英文均可）作为配置字典的 key。导出的 `.csv` 和 `.txt` 文件放到对应的 `data/{ChatCode}/origin/` 目录下。

<!-- EN -->
Each group chat needs a unique **ChatCode** (Chinese or English) as the dictionary key. Place exported `.csv` and `.txt` files in the corresponding `data/{ChatCode}/origin/` directory.

### 3. 运行 | Usage

每个脚本都需要指定 `--chat` 参数，即上面配置的 ChatCode：

Each script requires a `--chat` argument matching the ChatCode from your config:

```sh
# 基础统计流程 | Basic analysis pipeline
cd ./scripts
python ./preprocess.py --chat {ChatCode}
python ./stats.py --chat {ChatCode}
python ./word_cloud.py --chat {ChatCode}

# LLM话题提取流程 | LLM topic extraction pipeline
cd ./llm_topic
python ./llm_preprocess.py --chat {ChatCode}
python ./llm_topic_serial_api.py --chat {ChatCode}   # 串行API | Serial API
python ./llm_postprocess.py --chat {ChatCode}
```

或使用一键脚本批量运行：

Or use the batch scripts to run all chats at once:

```sh
bash run.sh        # 基础统计 | Basic stats
bash run_llm.sh    # LLM预处理 | LLM preprocessing
```

### 4. LLM 配置 | LLM Configuration

LLM 相关配置（API Key、模型名称、Base URL 等）位于 `llm_topic/f_params.py`，支持以下提供商：

LLM settings (API keys, model names, base URLs) are in `llm_topic/f_params.py`. Supported providers:

| 提供商 Provider | 变量名 Variable | 模型 Model |
|---|---|---|
| 阿里通义千问 Alibaba Qwen | `aliyun` | qwen-plus |
| 智谱 GLM Zhipu GLM | `zhipu` | glm-4-flash |
| Moonshot | `moonshot` | moonshot-v1-8k |
| DeepSeek | `deepseek` | deepseek-chat |
| NVIDIA | `nvidia` | DeepSeek-R1 |
| 本地 SGLang Local | `local` | 自定义 Custom |

---

## 目录约定 | Directory Convention

```
data/{ChatCode}/
├── origin/          # 放入原始导出文件 | Place raw exported files here
│   ├── *.csv        # 文本消息导出 | Text message exports
│   └── *.txt        # 链接消息导出 | Link message exports
├── cleaned/         # preprocess.py 自动生成 | Auto-generated by preprocess.py
├── merged/          # preprocess.py 自动生成 | Auto-generated by preprocess.py
└── llm/             # LLM流程自动生成 | Auto-generated by LLM pipeline
```

---


## 数据无价，尊重他人 | Data is Priceless, Respect Others

使用此代码时，应始终尊重和保护他人的数据隐私。所有分析和处理过程中涉及的任何个人或群体信息，均需严格遵循相关的法律法规以及数据隐私保护政策。代码使用时，应最大程度减少数据泄露或滥用的风险。所有数据的获取、存储、传输与处理，均应符合数据所有者的授权与同意。任何因用户违反隐私法规或未经授权使用数据而引发的法律责任，均由代码使用者自行承担，开发者不对使用本项目分析任何未经授权或未经合法途径获取的个人数据承担责任。

When using this code, you should always respect and protect the privacy of others' data. Any personal or group information involved in the analysis and processing should strictly follow the relevant laws, regulations, and data privacy protection policies. The risk of data leakage or misuse should be minimized as much as possible. All data acquisition, storage, transmission, and processing should comply with the authorization and consent of the data owner. Any legal responsibility arising from violation of privacy regulations or unauthorized use of data shall be borne by the user.