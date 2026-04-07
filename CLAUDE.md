# CLAUDE.md

## Project Overview

WeChat group chat analysis toolkit with two modules:
1. **Basic Statistics** (`scripts/`) — leaderboards, activity curves, word clouds
2. **LLM Topic Extraction** (`llm_topic/`) — uses LLMs to identify conversation topics from monthly chat logs
3. **Chat Dataset** (`scripts_dataset/`) — extracts personal conversation datasets from LLM topic results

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
data/{ChatCode}/      # Chat data (gitignored): origin/, cleaned/, merged/, llm/
res/{ChatCode}/       # Generated charts/wordclouds
res_dataset/          # Personal conversation datasets (JSON)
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

## Configuration

- `scripts/f_params.py` — chat paths, months, user lists, periods (gitignored, create your own)
- `llm_topic/f_params.py` — LLM API keys, model configs (gitignored)
- `scripts_dataset/config.yaml` — wxid, contact nicknames, group list

## Known Issues

- **LLM u_id hallucination**: LLM may alter user IDs in output (e.g., `u:59` in input becomes `u:57` in output). `scripts_dataset/fix_uid.py` fixes this via two-stage content matching against input files.

## Data Conventions

- Each group has a **ChatCode** (e.g., `Zhihu`, `Bieshu`, `00`) used as directory name and `--chat` argument
- Raw exports go in `data/{ChatCode}/origin/` (`.csv` for text, `.txt` for links)
- All scripts take `--chat {ChatCode}` as a CLI argument
- `data/` and `f_params.py` files are gitignored

## Language

- This is a Chinese-language project. Code comments, variable names, and outputs are primarily in Chinese.
- Be prepared to read/write Chinese in comments and documentation.
