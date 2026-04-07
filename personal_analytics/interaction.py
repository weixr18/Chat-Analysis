# -*- coding: utf-8 -*-
"""模块2：互动排名分析"""

import os
import itertools
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from data_loader import load_config

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(BASE_DIR, 'res', 'personal_analytics')

COLORS = list(plt.cm.tab20.colors)


def ensure_dir():
    os.makedirs(RES_DIR, exist_ok=True)


def get_interaction_stats(df, me_name):
    """统计每个参与者与"我"共同出现的话题数和消息数

    Returns DataFrame: speaker, topic_count, msg_count, groups
    """
    records = {}
    for _, row in df.iterrows():
        for speaker in row['speakers']:
            if speaker == me_name:
                continue
            if speaker not in records:
                records[speaker] = {'topic_count': 0, 'msg_count': 0, 'groups': set()}
            records[speaker]['topic_count'] += 1
            # 统计该人在此话题中的消息数
            speaker_msgs = [m for m in row['msgs'] if m.startswith(speaker + ': ')]
            records[speaker]['msg_count'] += len(speaker_msgs)
            records[speaker]['groups'].add(row['source_group'])

    result = pd.DataFrame([
        {
            'speaker': k,
            'topic_count': v['topic_count'],
            'msg_count': v['msg_count'],
            'groups': v['groups'],
        }
        for k, v in records.items()
    ]).sort_values('topic_count', ascending=False).reset_index(drop=True)

    return result


def plot_top_partners(interaction_df, top_n=30):
    """Top N 互动对象（横向柱状图）"""
    ensure_dir()

    top = interaction_df.head(top_n).iloc[::-1]  # 反转用于横向图

    fig, ax = plt.subplots(figsize=(12, max(8, top_n * 0.4)))
    colors = [COLORS[i % len(COLORS)] for i in range(len(top))]
    bars = ax.barh(range(len(top)), top['topic_count'], color=colors, alpha=0.8)

    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(top['speaker'])
    ax.set_xlabel('共同话题数')
    ax.set_title(f'Top {top_n} 互动对象（按共同参与话题数排名）')

    # 在柱子末端标注消息数
    for i, (_, row) in enumerate(top.iterrows()):
        ax.text(row['topic_count'] + 0.5, i, f'{row["topic_count"]}话题/{row["msg_count"]}消息',
                va='center', fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'top30_interaction_partners.png'))
    plt.close()
    print('[完成] top30_interaction_partners.png')


def plot_interaction_over_time(df, me_name, top_n=10):
    """互动排名随时间变化（Bump Chart）"""
    ensure_dir()

    # 取Top10互动对象
    interaction = get_interaction_stats(df, me_name)
    top_speakers = interaction.head(top_n)['speaker'].tolist()

    # 按年统计每个人的互动话题数
    df_copy = df.copy()
    df_copy['year'] = df_copy['start_time'].dt.year

    yearly = []
    for speaker in top_speakers:
        for year, ydf in df_copy.groupby('year'):
            count = sum(1 for _, row in ydf.iterrows() if speaker in row['speakers'])
            yearly.append({'speaker': speaker, 'year': year, 'topic_count': count})

    ydf = pd.DataFrame(yearly)
    pivot = ydf.pivot(index='year', columns='speaker', values='topic_count').fillna(0)

    fig, ax = plt.subplots(figsize=(16, 8))

    for i, speaker in enumerate(pivot.columns):
        color = COLORS[i % len(COLORS)]
        ax.plot(pivot.index, pivot[speaker], marker='o', label=speaker,
                color=color, linewidth=2, markersize=6)

    ax.set_xlabel('年份')
    ax.set_ylabel('共同话题数')
    ax.set_title(f'Top {top_n} 互动对象年度排名变化')
    ax.legend(loc='upper left', ncol=2)
    ax.set_xticks(sorted(pivot.index))

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'interaction_ranking_over_time.png'))
    plt.close()
    print('[完成] interaction_ranking_over_time.png')


def plot_per_group_interaction(interaction_df, top_n=15):
    """按群分布的互动对象（堆叠柱状图）"""
    ensure_dir()

    top = interaction_df.head(top_n)
    all_groups = sorted(set(g for gs in interaction_df['groups'] for g in gs))

    # 构建矩阵
    matrix = np.zeros((len(top), len(all_groups)))
    for i, (_, row) in enumerate(top.iterrows()):
        for g in row['groups']:
            j = all_groups.index(g)
            matrix[i, j] += 1

    fig, ax = plt.subplots(figsize=(14, 8))
    bottom = np.zeros(len(top))

    for j, group in enumerate(all_groups):
        color = COLORS[j % len(COLORS)]
        ax.barh(range(len(top)), matrix[:, j], left=bottom, label=group,
                color=color, alpha=0.8)
        bottom += matrix[:, j]

    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(top['speaker'])
    ax.set_xlabel('出现的群聊数量')
    ax.set_title(f'Top {top_n} 互动对象的群聊分布')
    ax.legend(title='群聊', loc='lower right')

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'per_group_interaction.png'))
    plt.close()
    print('[完成] per_group_interaction.png')


def plot_all(df):
    """运行所有互动分析图表"""
    print('\n=== 模块2：互动排名分析 ===')
    me_name, _ = load_config()

    interaction_df = get_interaction_stats(df, me_name)
    print(f'  共发现 {len(interaction_df)} 个互动对象')

    plot_top_partners(interaction_df)
    plot_interaction_over_time(df, me_name)
    plot_per_group_interaction(interaction_df)
