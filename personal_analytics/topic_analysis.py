# -*- coding: utf-8 -*-
"""模块3：话题分析（含LLM分类）"""

import os
import json
import itertools
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from tqdm import tqdm

plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(BASE_DIR, 'res', 'personal_analytics')
CACHE_PATH = os.path.join(RES_DIR, 'topic_categories.json')

COLORS = list(plt.cm.tab20.colors)

# LLM系统提示词
SYS_PROMPT = """你将收到一组微信群聊话题摘要（中文）。请将每个话题归入以下类别之一：
时事政治、科技数码、学术讨论、日常生活、娱乐文化、体育运动、投资理财、情感社交、搞笑吐槽、游戏、音乐影视、其他。

请输出JSON数组，每个元素格式：{"topic": "原文", "category": "类别"}
只输出JSON数组，不要输出其他内容。"""

# 默认使用的API provider
DEFAULT_PROVIDER = 'aliyun'

# 每批发送的话题数
BATCH_SIZE = 50


def ensure_dir():
    os.makedirs(RES_DIR, exist_ok=True)


def _get_api_client():
    """从 extract_topic/f_params.py 获取API配置，创建OpenAI客户端"""
    from openai import OpenAI
    import sys
    sys.path.insert(0, os.path.join(BASE_DIR, 'extract_topic'))
    from f_params import api_settings

    config = api_settings[DEFAULT_PROVIDER]
    client = OpenAI(api_key=config['API_KEY'], base_url=config['BASE_URL'])
    model = config['MODEL']
    return client, model


def _categorize_batch(client, model, topics_batch):
    """对一批话题进行LLM分类"""
    user_content = '\n'.join(f'{i+1}. {t}' for i, t in enumerate(topics_batch))

    response = client.chat.completions.create(
        model=model,
        messages=[
            {'role': 'system', 'content': SYS_PROMPT},
            {'role': 'user', 'content': user_content},
        ],
        max_tokens=4096,
        temperature=0.3,
        stream=False,
    )

    reply = response.choices[0].message.content.strip()

    # 尝试从回复中提取JSON
    # 有时LLM会在JSON前后加 ```json ``` 栅栏
    if '```' in reply:
        start = reply.find('[')
        end = reply.rfind(']') + 1
        if start >= 0 and end > start:
            reply = reply[start:end]

    try:
        results = json.loads(reply)
        return results
    except json.JSONDecodeError:
        print(f'  [警告] JSON解析失败，跳过此批次')
        return []


def categorize_topics(df, skip_llm=False):
    """对所有话题进行LLM分类，带缓存

    Returns:
        dict: {topic_string: category_string}
    """
    ensure_dir()

    # 加载缓存
    cache = {}
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, 'r', encoding='utf-8') as f:
            cache = json.load(f)
        print(f'  已加载缓存: {len(cache)} 个话题分类')

    # 收集唯一话题
    all_topics = df['topic'].unique().tolist()
    uncached = [t for t in all_topics if t not in cache]
    print(f'  总话题数: {len(all_topics)}，需分类: {len(uncached)}')

    if skip_llm or not uncached:
        if not uncached:
            print('  所有话题已缓存，跳过LLM调用')
        else:
            print('  跳过LLM调用（--skip-llm）')
        return cache

    client, model = _get_api_client()

    # 分批处理
    for i in tqdm(range(0, len(uncached), BATCH_SIZE), desc='  话题分类'):
        batch = uncached[i:i + BATCH_SIZE]
        results = _categorize_batch(client, model, batch)

        for r in results:
            if 'topic' in r and 'category' in r:
                cache[r['topic']] = r['category']

        # 每批保存一次缓存（防中断丢失）
        with open(CACHE_PATH, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

    print(f'  分类完成，共 {len(cache)} 个话题')
    return cache


def plot_category_donut(df, topic_categories):
    """话题分类饼图"""
    ensure_dir()

    # 统计各类别的话题数和消息数
    df_copy = df.copy()
    df_copy['category'] = df_copy['topic'].map(topic_categories).fillna('其他')

    cat_stats = df_copy.groupby('category').agg(
        topic_count=('topic', 'count'),
        msg_count=('count', 'sum')
    ).sort_values('msg_count', ascending=False)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7))

    # 左图：按消息数
    colors = [COLORS[i % len(COLORS)] for i in range(len(cat_stats))]
    wedges1, texts1, autotexts1 = ax1.pie(
        cat_stats['msg_count'], labels=cat_stats.index,
        autopct='%1.1f%%', colors=colors, pctdistance=0.8,
        startangle=90
    )
    ax1.set_title('话题分类（按消息数）')

    # 右图：按话题数
    wedges2, texts2, autotexts2 = ax2.pie(
        cat_stats['topic_count'], labels=cat_stats.index,
        autopct='%1.1f%%', colors=colors, pctdistance=0.8,
        startangle=90
    )
    ax2.set_title('话题分类（按话题数）')

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'topic_categories_donut.png'))
    plt.close()
    print('[完成] topic_categories_donut.png')


def plot_category_trends(df, topic_categories):
    """分类趋势随时间变化"""
    ensure_dir()

    df_copy = df.copy()
    df_copy['category'] = df_copy['topic'].map(topic_categories).fillna('其他')

    monthly = df_copy.groupby(['year_month', 'category'], observed=True).agg(
        msg_count=('count', 'sum')
    ).reset_index()

    pivot = monthly.pivot(index='year_month', columns='category', values='msg_count').fillna(0)
    pivot = pivot.reindex(sorted(pivot.index))

    fig, ax = plt.subplots(figsize=(18, 7))
    color_list = [COLORS[i % len(COLORS)] for i in range(len(pivot.columns))]
    pivot.plot.area(ax=ax, stacked=True, alpha=0.7, color=color_list)

    ax.set_xlabel('月份')
    ax.set_ylabel('消息数')
    ax.set_title('话题分类趋势变化')
    ax.legend(title='分类', bbox_to_anchor=(1.02, 1), loc='upper left')

    # x轴稀疏
    step = max(1, len(pivot.index) // 20)
    tick_pos = list(range(0, len(pivot.index), step))
    ax.set_xticks(tick_pos)
    ax.set_xticklabels([pivot.index[i] for i in tick_pos], rotation=45)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'category_trends.png'))
    plt.close()
    print('[完成] category_trends.png')


def plot_top_topics(df, top_n=20):
    """Top N 热门话题"""
    ensure_dir()

    # 按消息数汇总相同话题（可能跨多月出现）
    topic_stats = df.groupby('topic').agg(
        total_msgs=('count', 'sum'),
        occurrences=('topic', 'count'),
        groups=('source_group', lambda x: ', '.join(sorted(x.unique())))
    ).sort_values('total_msgs', ascending=False).head(top_n).iloc[::-1]

    fig, ax = plt.subplots(figsize=(14, max(8, top_n * 0.45)))
    colors = [COLORS[i % len(COLORS)] for i in range(len(topic_stats))]
    bars = ax.barh(range(len(topic_stats)), topic_stats['total_msgs'], color=colors, alpha=0.8)

    ax.set_yticks(range(len(topic_stats)))
    # 截断过长的话题名
    labels = [t[:30] + '...' if len(t) > 30 else t for t in topic_stats.index]
    ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel('总消息数')
    ax.set_title(f'Top {top_n} 热门话题')

    for i, (_, row) in enumerate(topic_stats.iterrows()):
        ax.text(row['total_msgs'] + 1, i,
                f'{int(row["total_msgs"])}消息/{int(row["occurrences"])}次',
                va='center', fontsize=8)

    plt.tight_layout()
    plt.savefig(os.path.join(RES_DIR, 'top20_topics.png'))
    plt.close()
    print('[完成] top20_topics.png')


def plot_all(df, skip_llm=False):
    """运行所有话题分析图表"""
    print('\n=== 模块3：话题分析 ===')

    topic_categories = categorize_topics(df, skip_llm=skip_llm)

    plot_category_donut(df, topic_categories)
    plot_category_trends(df, topic_categories)
    plot_top_topics(df)

    return topic_categories
