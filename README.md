# Chat Dataset / 个人聊天记录数据集

基于群聊 LLM 话题提取结果，提取包含指定用户参与的所有对话，生成结构化的个人聊天数据集。

## 数据流

```
data/{chat}/cleaned/messages.csv   ──>  重建 u_id <-> wxid 映射
data/{chat}/llm/input/*.txt       ──>  构建 content -> correct_uid 映射
data/{chat}/llm/output/*.txt      ──>  修复u_id + 加载话题聚类结果
                                            │
scripts_dataset/fix_uid.py         ──>  两阶段修复LLM幻觉导致的u_id错误
scripts_dataset/config.yaml        ──>  指定"我"的wxid + 联系人nickname
                                            │
                                            ▼
                                  修正u_id，过滤含"我"的话题，替换 u:N 为 nickname
                                            │
                                            ▼
res_dataset/{chat}/personal.json   ──>  每群的个人数据集
res_dataset/combined.json          ──>  全群合并，按时间排序
```

## 项目结构

```
scripts_dataset/
  config.yaml           # 配置：我的wxid、联系人nickname映射、群组列表
  fix_uid.py            # 修复LLM幻觉导致的u_id映射错误
  extract_dataset.py    # 数据集提取脚本（集成u_id修复）

res_dataset/
  {group}/
    personal.json       # 该群中含"我"参与的话题
  combined.json         # 所有群合并，按 StartTime 排序
```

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

## 输出格式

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

## 运行

```sh
cd scripts_dataset
python extract_dataset.py
```

## 前置条件

需要先完成以下流程（参见 [README-old.md](README-old.md)）：
1. `preprocess.py` — 数据预处理，生成 `cleaned/messages.csv`
2. `llm_preprocess.py` + `llm_topic_*.py` + `llm_postprocess.py` — LLM 话题提取，生成 `llm/output/*.txt`
