# -*- coding: utf-8 -*-
"""数据加载模块：从 res/personal_dataset 读取所有JSON文件，解析为DataFrame"""

import json
import os
import glob
import re
import pandas as pd
import yaml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(BASE_DIR, 'res', 'personal_dataset')
CONFIG_PATH = os.path.join(BASE_DIR, 'personal_dataset', 'config.yaml')


def load_config():
    """加载 config.yaml，返回 me_name 和 contacts_dict"""
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    me_wxid = config['me']['wxid']
    contacts = {}
    me_name = None
    for c in config['contacts']:
        contacts[c['wxid']] = c['nickname']
        if c['wxid'] == me_wxid:
            me_name = c['nickname']
    return me_name, contacts


def parse_speakers(msgs):
    """从消息列表中解析出所有发言者名字（去重）"""
    speakers = set()
    for msg in msgs:
        # 格式: "昵称: 内容"，只split第一个": "
        match = msg.split(': ', 1)
        if len(match) >= 1:
            name = match[0]
            # 过滤掉明显不是人名的（太长或为空）
            if name and len(name) < 50:
                speakers.add(name)
    return list(speakers)


def load_group_data(group_dir):
    """加载单个群目录下的所有月度JSON文件"""
    all_topics = []
    json_files = sorted(glob.glob(os.path.join(group_dir, '*.json')))

    for fpath in json_files:
        with open(fpath, 'r', encoding='utf-8') as f:
            topics = json.load(f)
        all_topics.extend(topics)

    return all_topics


def load_all_data():
    """加载 _combined 目录下的所有数据，返回DataFrame

    Returns:
        pd.DataFrame with columns:
            topic, start_time, end_time, count, source_group,
            msgs, speakers, duration_min, year_month, hour, weekday
    """
    combined_dir = os.path.join(DATASET_DIR, '_combined')
    topics = load_group_data(combined_dir)

    rows = []
    for t in topics:
        start = pd.to_datetime(t['StartTime'])
        end = pd.to_datetime(t['EndTime'])
        duration = (end - start).total_seconds() / 60.0
        speakers = parse_speakers(t.get('msgs', []))

        rows.append({
            'topic': t['Topic'],
            'start_time': start,
            'end_time': end,
            'count': t['Count'],
            'source_group': t['SourceGroup'],
            'msgs': t.get('msgs', []),
            'speakers': speakers,
            'duration_min': duration,
            'year_month': start.strftime('%Y-%m'),
            'hour': start.hour,
            'weekday': start.weekday(),  # 0=Mon, 6=Sun
        })

    df = pd.DataFrame(rows)
    df = df.sort_values('start_time').reset_index(drop=True)

    # 确保 year_month 是有序的
    df['year_month'] = pd.Categorical(df['year_month'],
                                       categories=sorted(df['year_month'].unique()),
                                       ordered=True)

    return df


def load_per_group_data():
    """分别加载每个群的数据，返回 dict {group_name: DataFrame}"""
    me_name, _ = load_config()
    groups = ['Zhihu', 'Junwu', 'Mai', 'Yanqiu', '00']
    result = {}

    for g in groups:
        gdir = os.path.join(DATASET_DIR, g)
        if not os.path.isdir(gdir):
            continue
        topics = load_group_data(gdir)
        rows = []
        for t in topics:
            start = pd.to_datetime(t['StartTime'])
            end = pd.to_datetime(t['EndTime'])
            duration = (end - start).total_seconds() / 60.0
            speakers = parse_speakers(t.get('msgs', []))
            rows.append({
                'topic': t['Topic'],
                'start_time': start,
                'end_time': end,
                'count': t['Count'],
                'source_group': t['SourceGroup'],
                'msgs': t.get('msgs', []),
                'speakers': speakers,
                'duration_min': duration,
                'year_month': start.strftime('%Y-%m'),
                'hour': start.hour,
                'weekday': start.weekday(),
            })
        if rows:
            rdf = pd.DataFrame(rows).sort_values('start_time').reset_index(drop=True)
            result[g] = rdf

    return result


if __name__ == '__main__':
    me_name, contacts = load_config()
    print(f'当前用户: {me_name}')
    print(f'联系人数量: {len(contacts)}')

    df = load_all_data()
    print(f'\n总话题数: {len(df)}')
    print(f'总消息数: {df["count"].sum()}')
    print(f'时间范围: {df["start_time"].min()} ~ {df["end_time"].max()}')
    print(f'\n各群话题数:')
    print(df.groupby('source_group', observed=True)['count'].agg(['count', 'sum']))
    print(f'\nDataFrame columns: {list(df.columns)}')
    print(f'\n前3行:')
    print(df[['topic', 'start_time', 'count', 'source_group', 'speakers']].head(3).to_string())
