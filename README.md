# Chat Dataset / 个人聊天记录数据集

基于群聊 LLM 话题提取结果，提取包含指定用户参与的所有对话，生成结构化的个人聊天数据集，并提供个人社交分析可视化。

## 数据流

```
data/{chat}/cleaned/messages.csv   ──>  重建 u_id <-> wxid 映射
data/{chat}/llm/input/*.txt       ──>  构建 content -> correct_uid 映射
data/{chat}/llm/output/*.txt      ──>  修复u_id + 加载话题聚类结果
                                            │
personal_dataset/fix_uid.py        ──>  两阶段修复LLM幻觉导致的u_id错误
personal_dataset/config.yaml       ──>  指定"我"的wxid + 联系人nickname
                                            │
                                            ▼
                                  修正u_id，过滤含"我"的话题，替换 u:N 为 nickname
                                            │
                                            ▼
res/personal_dataset/{group}/YYYY-MM.json  ──>  每群每月的个人数据集
res/personal_dataset/_combined/            ──>  全群合并，按时间排序
                                            │
personal_analytics/main.py         ──>  个人社交分析可视化
                                            │
                                            ▼
res/personal_analytics/*.png       ──>  16张可视化图表
```

## 项目结构

```
personal_dataset/
  config.yaml           # 配置：我的wxid、联系人nickname映射、群组列表
  fix_uid.py            # 修复LLM幻觉导致的u_id映射错误
  extract_dataset.py    # 数据集提取脚本（集成u_id修复）

personal_analytics/
  data_loader.py        # 从 res/personal_dataset 加载数据为 DataFrame
  social_activity.py    # 社交活跃度曲线（月度、分时、星期、时长）
  interaction.py        # 互动排名（Top伙伴、年度变化、群分布）
  topic_analysis.py     # 话题分析（LLM分类，支持缓存）
  fun_stats.py          # 趣味分析（夜猫子、马拉松、活跃日历、蝴蝶指数）
  main.py               # 入口：python main.py [--skip-llm]

res/personal_dataset/
  {group}/YYYY-MM.json  # 该群每月含"我"参与的话题
  _combined/            # 所有群合并，按 StartTime 排序
res/personal_analytics/
  *.png                 # 个人社交分析图表（16张）
```

## 个人社交分析

### 运行

```sh
cd personal_analytics
python main.py              # 全部分析（含LLM话题分类，需API key）
python main.py --skip-llm   # 跳过LLM，仅用已有缓存做可视化
```

### 输出图表

| 模块 | 图表 | 说明 |
|------|------|------|
| 社交活跃度 | monthly_activity_stacked | 月度活跃趋势（按群堆叠） |
| | monthly_by_group | 各群月度活跃小多图 |
| | hourly_distribution | 24小时活跃度分布 |
| | weekday_heatmap | 各群星期热力图 |
| | topic_duration_dist | 话题持续时长分布 |
| 互动排名 | top30_interaction_partners | Top 30 互动对象 |
| | interaction_ranking_over_time | 互动排名年度变化 |
| | per_group_interaction | 互动对象群聊分布 |
| 话题分析 | topic_categories_donut | 话题分类饼图（需LLM） |
| | category_trends | 分类趋势随时间变化 |
| | top20_topics | Top 20 热门话题 |
| 趣味分析 | night_owl_radar | 夜猫子指数雷达图 |
| | longest_topics | 最长马拉松讨论 Top10 |
| | most_intense_topics | 最激烈讨论 Top20 |
| | activity_calendar | GitHub风格活跃日历 |
| | social_butterfly_index | 社交蝴蝶指数 |

### LLM 话题分类

`topic_analysis.py` 使用 LLM API 对话题进行自动分类，结果缓存在 `res/personal_analytics/topic_categories.json`。
- 仅发送 `Topic` 字段，不会上传 `msgs` 内容
- API 配置复用 `extract_topic/f_params.py`
- 支持断点续传（每批保存缓存）

## 配置说明 (`config.yaml`)

```yaml
me:
  wxid: "wxid_xxx"          # 你的微信ID，用于过滤含你参与的话题

contacts:                     # 可选：为联系人指定固定 nickname
  - wxid: "wxid_yyy"          # 未配置的联系人自动用 messages.csv 中的 NickName
    nickname: "昵称"

groups:                       # 要处理的群组列表
  - Zhihu
  - 00
```

## 数据集输出格式

```json
[
  {
    "Topic": "话题标题",
    "StartTime": "2024-08-25 12:30:57",
    "EndTime": "2024-08-25 12:58:21",
    "Count": 5,
    "SourceGroup": "00",
    "msgs": [
      "昵称: 消息内容",
      "昵称: 另一条消息"
    ]
  }
]
```

## 数据集提取运行

```sh
cd personal_dataset
python extract_dataset.py
```

## 前置条件

需要先完成以下流程（参见 [README-old.md](README-old.md)）：
1. `preprocess.py` — 数据预处理，生成 `cleaned/messages.csv`
2. `llm_preprocess.py` + `llm_topic_*.py` + `llm_postprocess.py` — LLM 话题提取，生成 `llm/output/*.txt`
