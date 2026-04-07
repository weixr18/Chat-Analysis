# CLAUDE.md

## Project Overview

WeChat group chat analysis toolkit with four modules:
1. **Basic Statistics** (`scripts/`) — leaderboards, activity curves, word clouds
2. **LLM Topic Extraction** (`llm_topic/`) — uses LLMs to identify conversation topics from monthly chat logs
3. **Chat Dataset** (`scripts_dataset/`) — extracts personal conversation datasets from LLM topic results
4. **Personal Stats** (`personal_stats/`) — personal social analytics and visualization from dataset

## Tech Stack

- Python, pandas, numpy, matplotlib, jieba, wordcloud, openai, tqdm, PyYAML
- Chinese fonts required: SimHei (matplotlib), msyh.ttc (wordcloud)
- Conda environment (called in `run.sh`)

## Project Structure

```
scripts/              # Basic stats: preprocess, stats, word_cloud
scripts_dataset/      # Personal dataset extraction from LLM results
  fix_uid.py          #   Two-stage fix for LLM hallucinated u_id mappings
  extract_dataset.py  #   Dataset extraction (integrates u_id fix)
llm_topic/            # LLM topic extraction pipeline
personal_stats/       # Personal social analytics & visualization
  data_loader.py      #   Load res_dataset JSON into DataFrame
  social_activity.py  #   Activity curves (monthly, hourly, weekday, duration)
  interaction.py      #   Interaction ranking (top partners, over time, by group)
  topic_analysis.py   #   Topic categorization (LLM, cached)
  fun_stats.py        #   Fun analyses (night owl, marathon, calendar, butterfly)
  main.py             #   Entry point (--skip-llm to skip LLM calls)
data/{ChatCode}/      # Chat data (gitignored): origin/, cleaned/, merged/, llm/
res/{ChatCode}/       # Generated charts/wordclouds
res_dataset/          # Personal conversation datasets (JSON)
res_personal/         # Personal social analytics charts (output)
```

## Key Workflows

**Basic stats pipeline** (run from `scripts/`):
```sh
python preprocess.py --chat {ChatCode}
python stats.py --chat {ChatCode}
python word_cloud.py --chat {ChatCode}
```

**LLM topic extraction** (run from `llm_topic/`):
```sh
python llm_preprocess.py --chat {ChatCode}
python llm_topic_serial_api.py --chat {ChatCode}
python llm_postprocess.py --chat {ChatCode}
```

**Dataset extraction** (run from `scripts_dataset/`):
```sh
python extract_dataset.py
```

**Personal stats** (run from `personal_stats/`):
```sh
python main.py              # 全部分析（含LLM话题分类）
python main.py --skip-llm   # 跳过LLM，仅用缓存做可视化
```

## Configuration

- `scripts/f_params.py` — chat paths, months, user lists, periods (gitignored, create your own)
- `llm_topic/f_params.py` — LLM API keys, model configs (gitignored)
- `scripts_dataset/config.yaml` — wxid, contact nicknames, group list

## Known Issues

- **LLM u_id hallucination**: LLM may alter user IDs in output (e.g., `u:59` in input becomes `u:57` in output). `scripts_dataset/fix_uid.py` fixes this via two-stage content matching against input files.
- **personal_stats 待修复**:
  - 活动日历(activity_calendar) y轴标签和方块大小需调整
  - Top30互动图标注文字过长导致重叠

## Data Conventions

- Each group has a **ChatCode** (e.g., `Zhihu`, `Bieshu`, `00`) used as directory name and `--chat` argument
- Raw exports go in `data/{ChatCode}/origin/` (`.csv` for text, `.txt` for links)
- All scripts take `--chat {ChatCode}` as a CLI argument
- `data/` and `f_params.py` files are gitignored

## Language

- This is a Chinese-language project. Code comments, variable names, and outputs are primarily in Chinese.
- Be prepared to read/write Chinese in comments and documentation.
