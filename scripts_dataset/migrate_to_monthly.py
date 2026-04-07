"""迁移脚本：将 res_dataset 下旧格式（每个群一个 personal.json）转换为按月拆分的格式。

旧格式:
  res_dataset/{group}/personal.json        -> 一个大 JSON 列表
  res_dataset/combined.json                -> 所有群合并的列表

新格式:
  res_dataset/{group}/{YYYY-MM}.json       -> 每月一个文件
  res_dataset/_combined/{YYYY-MM}.json     -> 合并后按月拆分
"""
import os, json
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.join(SCRIPT_DIR, '..')
RES_DATASET = os.path.join(PROJECT_ROOT, 'res_dataset')


def split_by_month(topics):
    """按 StartTime 的年月分组。"""
    monthly = defaultdict(list)
    for t in topics:
        month = t.get('StartTime', '')[:7]  # "YYYY-MM"
        if month:
            monthly[month].append(t)
    return dict(monthly)


def migrate_group(group_dir):
    """迁移单个群目录下的 personal.json。"""
    personal_path = os.path.join(group_dir, 'personal.json')
    if not os.path.isfile(personal_path):
        return

    with open(personal_path, 'r', encoding='utf-8') as f:
        topics = json.load(f)

    if not topics:
        return

    monthly = split_by_month(topics)
    for month, month_topics in sorted(monthly.items()):
        out_path = os.path.join(group_dir, f'{month}.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(month_topics, f, ensure_ascii=False, indent=2)
    print(f"  {os.path.basename(group_dir)}: {len(topics)} topics -> {len(monthly)} monthly files")


def migrate_combined():
    """迁移 combined.json 到 _combined/ 目录。"""
    combined_path = os.path.join(RES_DATASET, 'combined.json')
    if not os.path.isfile(combined_path):
        return

    with open(combined_path, 'r', encoding='utf-8') as f:
        topics = json.load(f)

    if not topics:
        return

    out_dir = os.path.join(RES_DATASET, '_combined')
    os.makedirs(out_dir, exist_ok=True)

    monthly = split_by_month(topics)
    for month, month_topics in sorted(monthly.items()):
        out_path = os.path.join(out_dir, f'{month}.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(month_topics, f, ensure_ascii=False, indent=2)
    print(f"  _combined: {len(topics)} topics -> {len(monthly)} monthly files")


def main():
    print("Migrating res_dataset to monthly format...")

    # 迁移每个群目录
    for name in sorted(os.listdir(RES_DATASET)):
        group_dir = os.path.join(RES_DATASET, name)
        if os.path.isdir(group_dir) and name != '_combined':
            migrate_group(group_dir)

    # 迁移 combined.json
    migrate_combined()

    print("\nDone! Old files (personal.json, combined.json) are preserved.")
    print("You can delete them after verifying the new files.")


if __name__ == '__main__':
    main()
