# -*- coding: utf-8 -*-
"""模块4：趣味分析"""

import os
import itertools
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.dates as mdates
from matplotlib.colors import LinearSegmentedColormap

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(BASE_DIR, 'res', 'personal_analytics')

COLORS = list(plt.cm.tab20.colors)


def ensure_dir():
    os.makedirs(RES_DIR, exist_ok=True)


def plot_night_owl_radar(df):
    """夜猫子指数 - 分时段雷达图（按群）"""
    ensure_dir()

    groups = sorted(df['source_group'].unique())
    time_labels = ['深夜\n0-4', '凌晨\n4-8', '上午\n8-12', '下午\n12-16', '傍晚\n16-20', '晚上\n20-24']
    bins = [0, 4, 8, 12, 16, 20, 24]

    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))

    angles = np.linspace(0, 2 * np.pi, 6, endpoint=False).tolist()
    angles += angles[:1]  # 闭合

    for gi, group in enumerate(groups):
        gdf = df[df['source_group'] == group]
        hourly = gdf.groupby('hour', observed=True)['count'].sum()
        # 分6段
        segments = []
        for i in range(6):
            seg = sum(hourly.get(h, 0) for h in range(bins[i], bins[i+1]))
            segments.append(seg)

        # 归一化为百分比
        total = sum(segments)
        if total > 0:
            segments = [s / total * 100 for s in segments]

        values = segments + segments[:1]  # 闭合
        color = COLORS[gi % len(COLORS)]
        ax.plot(angles, values, 'o-', label=group, color=color, linewidth=2)
        ax.fill(angles, values, alpha=0.1, color=color)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(time_labels, fontsize=10)
    ax.set_title('夜猫子指数 — 各群分时段活跃度', pad=20)
    ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1))

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'night_owl_radar.png'))
    plt.close()
    print('[完成] night_owl_radar.png')


def plot_longest_topics(df, top_n=10):
    """最长马拉松讨论 Top N"""
    ensure_dir()

    valid = df[df['duration_min'] > 0].nlargest(top_n, 'duration_min').iloc[::-1]

    fig, ax = plt.subplots(figsize=(14, max(6, top_n * 0.6)))
    colors = [COLORS[i % len(COLORS)] for i in range(len(valid))]
    bars = ax.barh(range(len(valid)), valid['duration_min'], color=colors, alpha=0.8)

    ax.set_yticks(range(len(valid)))
    labels = [t[:25] + '...' if len(t) > 25 else t for t in valid['topic']]
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel('持续时长（分钟）')
    ax.set_title(f'Top {top_n} 最长马拉松讨论')

    for i, (_, row) in enumerate(valid.iterrows()):
        hours = row['duration_min'] / 60
        label = f'{hours:.1f}小时' if hours >= 1 else f'{row["duration_min"]:.0f}分钟'
        label += f' | {int(row["count"])}消息 | {row["source_group"]}'
        ax.text(row['duration_min'] + 1, i, label, va='center', fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'longest_topics.png'))
    plt.close()
    print('[完成] longest_topics.png')


def plot_most_intense_topics(df, top_n=20):
    """最激烈讨论 Top N（消息密度最高）"""
    ensure_dir()

    valid = df[df['duration_min'] > 0].copy()
    valid['msgs_per_min'] = valid['count'] / valid['duration_min']
    top = valid.nlargest(top_n, 'msgs_per_min').iloc[::-1]

    fig, ax = plt.subplots(figsize=(14, max(8, top_n * 0.45)))
    colors = [COLORS[i % len(COLORS)] for i in range(len(top))]
    ax.barh(range(len(top)), top['msgs_per_min'], color=colors, alpha=0.8)

    ax.set_yticks(range(len(top)))
    labels = [t[:25] + '...' if len(t) > 25 else t for t in top['topic']]
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel('消息密度（条/分钟）')
    ax.set_title(f'Top {top_n} 最激烈讨论（消息密度最高）')

    for i, (_, row) in enumerate(top.iterrows()):
        ax.text(row['msgs_per_min'] + 0.1, i,
                f'{row["msgs_per_min"]:.1f}条/分 | {int(row["count"])}消息',
                va='center', fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'most_intense_topics.png'))
    plt.close()
    print('[完成] most_intense_topics.png')


def plot_activity_calendar(df):
    """GitHub风格活跃日历"""
    ensure_dir()

    # 按日期汇总消息数
    df_copy = df.copy()
    df_copy['date'] = df_copy['start_time'].dt.date
    daily = df_copy.groupby('date')['count'].sum()

    # 构建完整日期范围
    date_min = daily.index.min()
    date_max = daily.index.max()
    all_dates = pd.date_range(date_min, date_max, freq='D')
    daily_full = daily.reindex([d.date() for d in all_dates], fill_value=0)

    # 按周和星期几组织
    dates = list(daily_full.index)
    values = daily_full.values

    # 计算每个日期的 (week_index, weekday)
    first_date = dates[0]
    first_weekday = pd.Timestamp(first_date).weekday()

    n_weeks = (pd.Timestamp(dates[-1]) - pd.Timestamp(dates[0])).days // 7 + 2
    matrix = np.full((7, n_weeks), np.nan)

    for i, (d, v) in enumerate(zip(dates, values)):
        ts = pd.Timestamp(d)
        week_idx = (ts - pd.Timestamp(first_date)).days // 7
        weekday = ts.weekday()
        if 0 <= week_idx < n_weeks:
            matrix[weekday, week_idx] = v

    fig, ax = plt.subplots(figsize=(max(20, n_weeks * 0.28), 2.5))

    cmap = LinearSegmentedColormap.from_list('activity',
        ['#ebedf0', '#9be9a8', '#40c463', '#30a14e', '#216e39'])

    vmax = np.nanmax(matrix)
    if vmax > 0:
        norm = plt.Normalize(vmin=0, vmax=vmax)
    else:
        norm = plt.Normalize(vmin=0, vmax=1)

    for w in range(n_weeks):
        for d in range(7):
            val = matrix[d, w]
            if np.isnan(val):
                color = '#ebedf0'
            else:
                color = cmap(norm(val))
            # d=0 is Monday, draw Mon at bottom
            rect = plt.Rectangle((w, 6 - d), 0.9, 0.9,
                                  facecolor=color, edgecolor='white', linewidth=0.5)
            ax.add_patch(rect)

    ax.set_xlim(-0.5, n_weeks + 0.5)
    ax.set_ylim(-0.5, 7.5)
    ax.set_yticks([0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5])
    ax.set_yticklabels(['日', '六', '五', '四', '三', '二', '一'], fontsize=8)

    # x轴显示月份
    month_ticks = {}
    for i, d in enumerate(dates):
        ts = pd.Timestamp(d)
        key = ts.strftime('%Y-%m')
        week_idx = (ts - pd.Timestamp(first_date)).days // 7
        if key not in month_ticks:
            month_ticks[key] = week_idx

    ax.set_xticks(list(month_ticks.values()))
    ax.set_xticklabels(list(month_ticks.keys()), rotation=45, fontsize=8)

    ax.set_title('活跃日历（每日消息数）')
    ax.set_aspect('equal')
    ax.invert_yaxis()

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'activity_calendar.png'))
    plt.close()
    print('[完成] activity_calendar.png')


def plot_social_butterfly(df):
    """社交蝴蝶指数 - 每月参与群数"""
    ensure_dir()

    monthly_groups = df.groupby('year_month', observed=True)['source_group'].nunique()
    monthly_groups = monthly_groups.reindex(sorted(monthly_groups.index))

    fig, ax = plt.subplots(figsize=(16, 5))

    ax.fill_between(range(len(monthly_groups)), monthly_groups.values,
                    alpha=0.3, color=COLORS[0])
    ax.plot(range(len(monthly_groups)), monthly_groups.values,
            'o-', color=COLORS[0], markersize=3)

    ax.set_xlabel('月份')
    ax.set_ylabel('活跃群聊数')
    ax.set_title('社交蝴蝶指数 — 每月参与群聊数量')
    ax.set_ylim(0, monthly_groups.max() + 1)
    ax.set_yticks(range(0, monthly_groups.max() + 2))

    # x轴稀疏
    step = max(1, len(monthly_groups) // 20)
    ax.set_xticks(range(0, len(monthly_groups), step))
    ax.set_xticklabels(monthly_groups.index[::step], rotation=45)

    # 标注新群加入的月份
    first_appear = {}
    for _, row in df.iterrows():
        g = row['source_group']
        ym = row['year_month']
        if g not in first_appear or ym < first_appear[g]:
            first_appear[g] = ym

    for g, ym in sorted(first_appear.items(), key=lambda x: x[1]):
        if ym in monthly_groups.index:
            idx = list(monthly_groups.index).index(ym)
            ax.annotate(f'+{g}', xy=(idx, monthly_groups.iloc[idx]),
                       xytext=(idx, monthly_groups.iloc[idx] + 0.3),
                       fontsize=7, ha='center', color='red',
                       arrowprops=dict(arrowstyle='->', color='red', lw=0.5))

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'social_butterfly_index.png'))
    plt.close()
    print('[完成] social_butterfly_index.png')


def plot_all(df):
    """运行所有趣味分析图表"""
    print('\n=== 模块4：趣味分析 ===')
    plot_night_owl_radar(df)
    plot_longest_topics(df)
    plot_most_intense_topics(df)
    plot_activity_calendar(df)
    plot_social_butterfly(df)
