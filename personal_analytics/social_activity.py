# -*- coding: utf-8 -*-
"""模块1：社交活跃度曲线可视化"""

import os
import itertools
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(BASE_DIR, 'res', 'personal_analytics')

COLORS = list(plt.cm.tab20.colors)


def ensure_dir():
    os.makedirs(RES_DIR, exist_ok=True)


def plot_monthly_activity_stacked(df):
    """月度活跃趋势（按群堆叠面积图）"""
    ensure_dir()

    groups = sorted(df['source_group'].unique())
    # 构建月度pivot
    monthly = df.groupby(['year_month', 'source_group'], observed=True).agg(
        topic_count=('topic', 'count'),
        msg_count=('count', 'sum')
    ).reset_index()

    pivot = monthly.pivot(index='year_month', columns='source_group', values='msg_count').fillna(0)
    pivot = pivot.reindex(sorted(pivot.index))

    fig, ax = plt.subplots(figsize=(18, 6))
    color_cycle = itertools.cycle(COLORS)
    pivot.plot.area(ax=ax, stacked=True, alpha=0.8,
                    color=[next(color_cycle) for _ in pivot.columns])

    ax.set_xlabel('月份')
    ax.set_ylabel('消息数')
    ax.set_title('月度群聊活跃度趋势（按群堆叠）')
    ax.legend(title='群聊', loc='upper left')

    # x轴标签稀疏化
    tick_positions = list(range(0, len(pivot.index), max(1, len(pivot.index) // 20)))
    ax.set_xticks(tick_positions)
    ax.set_xticklabels([pivot.index[i] for i in tick_positions], rotation=45)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'monthly_activity_stacked.png'))
    plt.close()
    print('[完成] monthly_activity_stacked.png')


def plot_monthly_by_group(df):
    """各群月度活跃（小多图）"""
    ensure_dir()

    groups = sorted(df['source_group'].unique())
    n = len(groups)
    fig, axes = plt.subplots(n, 1, figsize=(18, 3 * n), sharex=True)
    if n == 1:
        axes = [axes]

    for ax, group in zip(axes, groups):
        gdf = df[df['source_group'] == group]
        monthly = gdf.groupby('year_month', observed=True).agg(
            msg_count=('count', 'sum'),
            topic_count=('topic', 'count')
        ).reset_index()
        monthly = monthly.sort_values('year_month')

        color = COLORS[groups.index(group) % len(COLORS)]
        ax.bar(range(len(monthly)), monthly['msg_count'], color=color, alpha=0.7)
        ax.set_ylabel('消息数')
        ax.set_title(f'{group}（共{gdf["count"].sum()}条消息，{len(gdf)}个话题）')

        # x轴稀疏
        step = max(1, len(monthly) // 10)
        ax.set_xticks(range(0, len(monthly), step))
        ax.set_xticklabels(monthly['year_month'].iloc[::step], rotation=45)

    axes[-1].set_xlabel('月份')
    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'monthly_by_group.png'))
    plt.close()
    print('[完成] monthly_by_group.png')


def plot_hourly_distribution(df):
    """24小时分布（柱状图）"""
    ensure_dir()

    hourly = df.groupby('hour', observed=True).agg(
        msg_count=('count', 'sum'),
        topic_count=('topic', 'count')
    )
    hourly = hourly.reindex(range(24), fill_value=0)

    fig, ax = plt.subplots(figsize=(14, 5))

    # 颜色映射：夜间深色、白天浅色
    cmap = plt.cm.YlOrRd
    norm = mcolors.Normalize(vmin=hourly['msg_count'].min(), vmax=hourly['msg_count'].max())
    colors = [cmap(norm(v)) for v in hourly['msg_count'].values]

    bars = ax.bar(range(24), hourly['msg_count'], color=colors, alpha=0.85, edgecolor='white')

    ax.set_xticks(range(24))
    ax.set_xticklabels([f'{h}:00' for h in range(24)])
    ax.set_xlabel('时间段')
    ax.set_ylabel('消息数')
    ax.set_title('24小时活跃度分布')

    # 添加时间段背景色
    for start, end, label, alpha in [(0, 6, '深夜', 0.08), (6, 12, '上午', 0.04),
                                      (12, 18, '下午', 0.04), (18, 24, '晚上', 0.08)]:
        ax.axvspan(start - 0.5, end - 0.5, alpha=alpha, color='blue' if start < 6 or start >= 18 else 'orange')

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'hourly_distribution.png'))
    plt.close()
    print('[完成] hourly_distribution.png')


def plot_weekday_heatmap(df):
    """星期×群聊 活跃度热力图"""
    ensure_dir()

    groups = sorted(df['source_group'].unique())
    weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

    heat_data = df.groupby(['source_group', 'weekday'], observed=True).agg(
        msg_count=('count', 'sum')
    ).reset_index()

    matrix = np.zeros((len(groups), 7))
    for _, row in heat_data.iterrows():
        gi = groups.index(row['source_group'])
        matrix[gi, int(row['weekday'])] = row['msg_count']

    fig, ax = plt.subplots(figsize=(10, 5))
    im = ax.imshow(matrix, cmap='YlOrRd', aspect='auto')

    ax.set_xticks(range(7))
    ax.set_xticklabels(weekdays)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels(groups)

    # 在每个格子中标注数值
    for i in range(len(groups)):
        for j in range(7):
            val = int(matrix[i, j])
            if val > 0:
                color = 'white' if val > matrix.max() * 0.6 else 'black'
                ax.text(j, i, str(val), ha='center', va='center', color=color, fontsize=9)

    ax.set_title('各群星期活跃度热力图（消息数）')
    fig.colorbar(im, ax=ax, label='消息数')
    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'weekday_heatmap.png'))
    plt.close()
    print('[完成] weekday_heatmap.png')


def plot_topic_duration(df):
    """话题持续时长分布"""
    ensure_dir()

    # 过滤掉0时长
    durations = df[df['duration_min'] > 0]['duration_min']

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    # 左图：直方图
    ax1.hist(durations, bins=50, color=COLORS[0], alpha=0.7, edgecolor='white')
    ax1.axvline(durations.median(), color='red', linestyle='--', label=f'中位数: {durations.median():.1f}分钟')
    ax1.axvline(durations.quantile(0.95), color='orange', linestyle='--', label=f'95%分位: {durations.quantile(0.95):.1f}分钟')
    ax1.set_xlabel('持续时长（分钟）')
    ax1.set_ylabel('话题数量')
    ax1.set_title('话题持续时长分布')
    ax1.legend()

    # 右图：按群的箱线图
    groups = sorted(df['source_group'].unique())
    box_data = [df[(df['source_group'] == g) & (df['duration_min'] > 0)]['duration_min'].values for g in groups]
    bp = ax2.boxplot(box_data, labels=groups, patch_artist=True, showfliers=False)
    for patch, color in zip(bp['boxes'], COLORS):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)
    ax2.set_xlabel('群聊')
    ax2.set_ylabel('持续时长（分钟）')
    ax2.set_title('各群话题时长分布（不含离群点）')

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'topic_duration_dist.png'))
    plt.close()
    print('[完成] topic_duration_dist.png')


def plot_all(df):
    """运行所有社交活跃度图表"""
    print('\n=== 模块1：社交活跃度曲线 ===')
    plot_monthly_activity_stacked(df)
    plot_monthly_by_group(df)
    plot_hourly_distribution(df)
    plot_weekday_heatmap(df)
    plot_topic_duration(df)
