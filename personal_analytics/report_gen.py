# -*- coding: utf-8 -*-
"""报告生成模块：汇总分析数据，按section调用LLM生成叙述文本（多模态，附带图表），输出图文并茂的Markdown报告"""

import os
import json
import base64
import pandas as pd
import numpy as np
from openai import OpenAI

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(BASE_DIR, 'res', 'personal_analytics')
REPORT_PATH = os.path.join(RES_DIR, 'personal_report.md')

DEFAULT_PROVIDER = 'kimi'


def _get_api_client():
    """复用 topic_analysis 的 API 配置"""
    import sys
    sys.path.insert(0, os.path.join(BASE_DIR, 'extract_topic'))
    from f_params import api_settings

    config = api_settings[DEFAULT_PROVIDER]
    client = OpenAI(api_key=config['API_KEY'], base_url=config['BASE_URL'])
    model = config['MODEL']
    return client, model


# ──────────────────────────────────────────────
# 数据收集：从 DataFrame 中提取各模块的关键统计
# ──────────────────────────────────────────────

def _collect_overview(df, me_name, contacts):
    """总览数据"""
    groups = sorted(df['source_group'].unique())
    total_msgs = int(df['count'].sum())
    total_topics = len(df)
    date_min = df['start_time'].min().strftime('%Y-%m-%d')
    date_max = df['end_time'].max().strftime('%Y-%m-%d')
    total_days = (df['start_time'].max() - df['start_time'].min()).days + 1

    # 各群消息数排名
    group_stats = df.groupby('source_group', observed=True)['count'].sum().sort_values(ascending=False)
    group_ranking = {g: int(v) for g, v in group_stats.items()}

    # 各群话题数
    group_topic_count = df.groupby('source_group', observed=True)['topic'].count().sort_values(ascending=False)
    group_topics = {g: int(v) for g, v in group_topic_count.items()}

    # 各群占比
    group_pct = {g: round(v / total_msgs * 100, 1) for g, v in group_ranking.items()}

    return {
        'me_name': me_name,
        'total_msgs': total_msgs,
        'total_topics': total_topics,
        'total_days': total_days,
        'date_range': f'{date_min} ~ {date_max}',
        'num_groups': len(groups),
        'groups': groups,
        'group_msg_ranking': group_ranking,
        'group_topic_count': group_topics,
        'group_msg_pct': group_pct,
    }


def _collect_activity(df):
    """社交活跃度数据"""
    # 月度趋势
    monthly = df.groupby('year_month', observed=True)['count'].sum()
    peak_month = monthly.idxmax()
    peak_val = int(monthly.max())
    avg_monthly = int(monthly.mean())
    # 月度top5
    top5_months = monthly.nlargest(5)
    monthly_top5 = {str(k): int(v) for k, v in top5_months.items()}

    # 24h分布（完整数据）
    hourly = df.groupby('hour', observed=True)['count'].sum()
    hourly_full = {str(h): int(hourly.get(h, 0)) for h in range(24)}
    peak_hour = int(hourly.idxmax())
    night_pct = float(hourly.loc[0:5].sum() / hourly.sum() * 100) if hourly.sum() > 0 else 0

    # 星期分布（完整数据）
    weekday = df.groupby('weekday', observed=True)['count'].sum()
    weekday_names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
    weekday_full = {weekday_names[k]: int(v) for k, v in weekday.items()}
    peak_weekday = weekday_names[int(weekday.idxmax())]

    # 话题时长
    durations = df[df['duration_min'] > 0]['duration_min']
    median_dur = float(durations.median())
    p95_dur = float(durations.quantile(0.95))
    avg_dur = float(durations.mean())

    return {
        'peak_month': peak_month,
        'peak_month_msgs': peak_val,
        'avg_monthly_msgs': avg_monthly,
        'monthly_top5': monthly_top5,
        'peak_hour': peak_hour,
        'night_owl_pct': round(night_pct, 1),
        'hourly_distribution': hourly_full,
        'peak_weekday': peak_weekday,
        'weekday_distribution': weekday_full,
        'median_topic_duration_min': round(median_dur, 1),
        'p95_topic_duration_min': round(p95_dur, 1),
        'avg_topic_duration_min': round(avg_dur, 1),
    }


def _collect_interaction(df, me_name):
    """互动排名数据"""
    from interaction import get_interaction_stats

    stats = get_interaction_stats(df, me_name)

    # Top20（更丰富的列表）
    top20 = stats.head(20)[['speaker', 'topic_count', 'msg_count']].to_dict('records')
    total_partners = len(stats)

    # 跨群好友（出现在>=2个群的人）
    multi_group = stats[stats['groups'].apply(len) >= 2]
    cross_group_friends = multi_group[['speaker', 'topic_count', 'msg_count']].head(15).to_dict('records')

    # 互动分布：只聊过1次/2-5次/6-20次/20+次的分布
    bins = [0, 1, 5, 20, float('inf')]
    labels = ['1个话题', '2-5个话题', '6-20个话题', '20+话题']
    distribution = {}
    for i, label in enumerate(labels):
        count = int(((stats['topic_count'] > bins[i]) & (stats['topic_count'] <= bins[i+1])).sum())
        distribution[label] = count

    # Top5互动对象的群聊分布详情
    top5_group_detail = []
    for _, row in stats.head(5).iterrows():
        # 统计每个群中该人的消息数
        speaker = row['speaker']
        group_msgs = {}
        for _, trow in df.iterrows():
            if speaker in trow['speakers']:
                g = trow['source_group']
                sm = len([m for m in trow['msgs'] if m.startswith(speaker + ': ')])
                group_msgs[g] = group_msgs.get(g, 0) + sm
        top5_group_detail.append({
            'speaker': speaker,
            'total_topics': int(row['topic_count']),
            'total_msgs': int(row['msg_count']),
            'groups': sorted(row['groups']),
            'msg_per_group': {k: v for k, v in sorted(group_msgs.items())},
        })

    return {
        'total_partners': total_partners,
        'top20_partners': top20,
        'cross_group_friends': cross_group_friends,
        'interaction_distribution': distribution,
        'top5_group_detail': top5_group_detail,
    }


def _collect_topics(df, topic_categories):
    """话题分析数据"""
    df_copy = df.copy()
    df_copy['category'] = df_copy['topic'].map(topic_categories).fillna('其他')

    # 分类统计
    cat_stats = df_copy.groupby('category').agg(
        topic_count=('topic', 'count'),
        msg_count=('count', 'sum')
    ).sort_values('msg_count', ascending=False)

    category_ranking = {cat: {'topics': int(row['topic_count']), 'msgs': int(row['msg_count'])}
                        for cat, row in cat_stats.iterrows()}

    # Top20热门话题
    topic_stats = df.groupby('topic').agg(
        total_msgs=('count', 'sum'),
        occurrences=('topic', 'count'),
        groups=('source_group', lambda x: sorted(x.unique()))
    ).sort_values('total_msgs', ascending=False).head(20)
    top_topics = [{'topic': t, 'msgs': int(row['total_msgs']),
                   'occurrences': int(row['occurrences']),
                   'groups': row['groups']}
                  for t, row in topic_stats.iterrows()]

    return {
        'category_ranking': category_ranking,
        'top20_topics': top_topics,
    }


def _collect_fun_stats(df):
    """趣味分析数据"""
    # 最长马拉松 Top10
    valid = df[df['duration_min'] > 0].nlargest(10, 'duration_min')
    marathons = []
    for _, row in valid.iterrows():
        marathons.append({
            'topic': row['topic'][:50],
            'duration_min': round(row['duration_min'], 1),
            'msgs': int(row['count']),
            'group': row['source_group'],
            'speakers_count': len(row['speakers']),
        })

    # 最激烈讨论 Top10
    intense = df[df['duration_min'] > 0].copy()
    intense['density'] = intense['count'] / intense['duration_min']
    top_intense = intense.nlargest(10, 'density')
    intense_list = []
    for _, row in top_intense.iterrows():
        intense_list.append({
            'topic': row['topic'][:50],
            'density': round(row['density'], 1),
            'msgs': int(row['count']),
            'duration_min': round(row['duration_min'], 1),
            'group': row['source_group'],
        })

    # 活跃天数
    dates = df['start_time'].dt.date
    active_days = dates.nunique()
    total_days = (df['start_time'].max() - df['start_time'].min()).days + 1

    # 社交蝴蝶：每月参与群数
    monthly_groups = df.groupby('year_month', observed=True)['source_group'].nunique()
    max_groups_month = monthly_groups.idxmax()
    # 找到首次同时活跃在3个群以上的月份
    multi_group_months = monthly_groups[monthly_groups >= 3]
    first_multi = multi_group_months.index[0] if len(multi_group_months) > 0 else None

    # 单日消息最多的一天
    daily = df.groupby(df['start_time'].dt.date, observed=True)['count'].sum()
    busiest_day = daily.idxmax()
    busiest_day_msgs = int(daily.max())

    return {
        'marathon_top10': marathons,
        'intense_top10': intense_list,
        'active_days': active_days,
        'total_days': total_days,
        'active_ratio': round(active_days / total_days * 100, 1) if total_days > 0 else 0,
        'max_groups_month': max_groups_month,
        'first_multi_group_month': first_multi,
        'busiest_day': str(busiest_day),
        'busiest_day_msgs': busiest_day_msgs,
    }


def collect_all_stats(df, me_name, contacts, topic_categories):
    """汇总所有统计数据"""
    return {
        'overview': _collect_overview(df, me_name, contacts),
        'activity': _collect_activity(df),
        'interaction': _collect_interaction(df, me_name),
        'topics': _collect_topics(df, topic_categories),
        'fun': _collect_fun_stats(df),
    }


# ──────────────────────────────────────────────
# 多模态 LLM 调用
# ──────────────────────────────────────────────

def _encode_image_base64(img_path):
    """将图片编码为base64"""
    with open(img_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8')


def _call_llm_with_images(client, model, system_prompt, user_text, image_paths):
    """调用LLM，附带图片（多模态）"""
    content = []

    # 先加文本
    content.append({'type': 'text', 'text': user_text})

    # 加图片
    for img_path in image_paths:
        if os.path.exists(img_path):
            b64 = _encode_image_base64(img_path)
            content.append({
                'type': 'image_url',
                'image_url': {
                    'url': f'data:image/png;base64,{b64}',
                },
            })

    response = client.chat.completions.create(
        model=model,
        messages=[
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': content},
        ],
        max_tokens=4096,
        temperature=1,
        stream=False,
    )

    return response.choices[0].message.content.strip()


# ──────────────────────────────────────────────
# 各Section的提示词和数据组装
# ──────────────────────────────────────────────

REPORT_SYS_PROMPT_BASE = """你是一位微信聊天数据分析助手，帮用户写一份清晰好读的个人社交年报。

要求：
1. 语言风格：像朋友聊天一样自然，用大白话，不要学术腔。可以适当幽默，但别油腻。
2. 每个section写2-3段，用具体数据说话，但别堆数字——挑重点讲，说人话。
3. 发现什么有趣的就说，没有就简单带过，别硬凑。
4. 你会看到对应的图表，文字要和图表呼应，帮读者看懂图。
5. 输出纯Markdown（## 标题 + 正文），不要图片标签（程序会自动插图）。
6. 禁止使用以下表达："核心场域"、"维度"、"模式"、"画像"、"揭示"、"动态演变"、"权重分布"、"呈现"、"值得关注"、"值得注意"。用日常用语替代。"""


def _section_overview_prompt(stats):
    """总览section的提示词和数据"""
    o = stats['overview']
    data = {
        '用户': o['me_name'],
        '总消息数': o['total_msgs'],
        '总话题数': o['total_topics'],
        '时间跨度': o['date_range'],
        '总天数': o['total_days'],
        '涉及群聊数': o['num_groups'],
        '各群消息数': o['group_msg_ranking'],
        '各群话题数': o['group_topic_count'],
        '各群消息占比': o['group_msg_pct'],
    }
    prompt = f"""写"总览"章节。数据如下：

{json.dumps(data, ensure_ascii=False, indent=2)}

以"## 总览"开头，用2-3段话说清楚：
- 这一年聊了多少、在哪些群聊、聊了多久
- 哪个群是主阵地，各群占比怎样
- 一句话总结这个人的聊天风格"""
    return prompt


def _section_activity_prompt(stats):
    """活跃度section的提示词和数据"""
    a = stats['activity']
    data = {
        '月度活跃峰值': {'月份': a['peak_month'], '消息数': a['peak_month_msgs']},
        '月均消息数': a['avg_monthly_msgs'],
        '月度Top5': a['monthly_top5'],
        '活跃高峰时段': f'{a["peak_hour"]}:00',
        '深夜消息占比': f'{a["night_owl_pct"]}%',
        '24小时分布': a['hourly_distribution'],
        '最活跃星期': a['peak_weekday'],
        '星期分布': a['weekday_distribution'],
        '话题时长中位数': f'{a["median_topic_duration_min"]}分钟',
        '话题时长95分位': f'{a["p95_topic_duration_min"]}分钟',
        '话题时长均值': f'{a["avg_topic_duration_min"]}分钟',
    }
    prompt = f"""写"活跃度分析"章节。数据如下：

{json.dumps(data, ensure_ascii=False, indent=2)}

附带4张图：月度趋势图、24小时分布图、星期分布图、话题时长分布图。

以"## 活跃度分析"开头，用2-3段话说清楚：
- 几月聊得最多，可能是啥原因
- 一般几点聊，是不是夜猫子
- 工作日和周末有啥区别
- 一个话题通常聊多久"""
    return prompt


def _section_interaction_prompt(stats):
    """互动section的提示词和数据"""
    i = stats['interaction']
    data = {
        '互动对象总数': i['total_partners'],
        'Top20互动对象': i['top20_partners'],
        '跨群好友': i['cross_group_friends'],
        '互动频次分布': i['interaction_distribution'],
        'Top5互动对象群聊详情': i['top5_group_detail'],
    }
    prompt = f"""写"互动关系"章节。数据如下：

{json.dumps(data, ensure_ascii=False, indent=2)}

附带3张图：Top30互动对象柱状图、排名变化折线图、群聊分布堆叠图。

以"## 互动关系"开头，用2-3段话说清楚：
- 谁是你的聊天搭子，TOP5都是谁
- 有没有跨群认识的人（出现在2个群以上的人）
- 大部分人是只聊过几次还是经常聊"""
    return prompt


def _section_topics_prompt(stats):
    """话题section的提示词和数据"""
    t = stats['topics']
    data = {
        '话题分类统计': t['category_ranking'],
        'Top20热门话题': t['top20_topics'],
    }
    prompt = f"""写"话题版图"章节。数据如下：

{json.dumps(data, ensure_ascii=False, indent=2)}

附带3张图：话题分类饼图、分类趋势变化图、Top20热门话题柱状图。

以"## 话题版图"开头，用2-3段话说清楚：
- 大家都在聊什么类型的话题，哪类最多
- 最火的话题是哪些，简单说说内容
- 聊天话题的类型有没有随时间变化"""
    return prompt


def _section_fun_prompt(stats):
    """趣味section的提示词和数据"""
    f = stats['fun']
    data = {
        '马拉松讨论Top10': f['marathon_top10'],
        '最激烈讨论Top10': f['intense_top10'],
        '活跃天数': f['active_days'],
        '总天数': f['total_days'],
        '活跃率': f'{f["active_ratio"]}%',
        '最多群活跃月份': f['max_groups_month'],
        '首次多群活跃月份': f['first_multi_group_month'],
        '最繁忙的一天': {'日期': f['busiest_day'], '消息数': f['busiest_day_msgs']},
    }
    prompt = f"""写"趣味发现"章节。数据如下：

{json.dumps(data, ensure_ascii=False, indent=2)}

附带5张图：夜猫子雷达图、最长马拉松讨论图、最激烈讨论图、活跃日历、社交蝴蝶指数图。

以"## 趣味发现"开头，用2-3段话说清楚，可以轻松有趣一点：
- 哪个话题聊了最久，聊了多久
- 哪个话题聊得最密集（单位时间消息最多）
- 这一年有多少天在聊天，最忙的那天聊了多少
- 跨群活跃程度怎么样"""
    return prompt


# section定义: (标题, 提示词生成函数, 图片文件名列表)
SECTIONS = [
    ('总览', _section_overview_prompt, ['monthly_activity_stacked.png']),
    ('活跃度分析', _section_activity_prompt, [
        'hourly_distribution.png', 'weekday_heatmap.png',
        'topic_duration_dist.png', 'monthly_by_group.png',
    ]),
    ('互动关系', _section_interaction_prompt, [
        'top30_interaction_partners.png', 'interaction_ranking_over_time.png',
        'per_group_interaction.png',
    ]),
    ('话题版图', _section_topics_prompt, [
        'topic_categories_donut.png', 'category_trends.png', 'top20_topics.png',
    ]),
    ('趣味发现', _section_fun_prompt, [
        'night_owl_radar.png', 'longest_topics.png', 'most_intense_topics.png',
        'activity_calendar.png', 'social_butterfly_index.png',
    ]),
]


# ──────────────────────────────────────────────
# Markdown 组装
# ──────────────────────────────────────────────

def generate_report(df, me_name, contacts, topic_categories):
    """生成Markdown报告

    Args:
        df: DataFrame, 全部数据
        me_name: str, 当前用户名
        contacts: dict, 联系人映射
        topic_categories: dict, 话题分类结果
    """
    print('\n=== 模块5：生成分析报告 ===')

    os.makedirs(RES_DIR, exist_ok=True)

    # 收集统计数据
    stats = collect_all_stats(df, me_name, contacts, topic_categories)
    print(f'  数据汇总完成')

    # 准备LLM客户端
    client, model = _get_api_client()

    # 报告头部，先写入文件
    header_lines = [
        f'# {me_name}的微信群聊社交年报',
        '',
        f'> 数据范围：{stats["overview"]["date_range"]}',
        f'> 覆盖 {stats["overview"]["num_groups"]} 个群聊，共 {stats["overview"]["total_topics"]} 个话题，{stats["overview"]["total_msgs"]} 条消息',
        '',
        '---',
        '',
    ]
    with open(REPORT_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(header_lines))

    # 收集已覆盖的图片
    covered_images = set()

    # 按section逐个调用LLM，每完成一个就追加写入
    for idx, (section_title, prompt_fn, img_files) in enumerate(SECTIONS):
        print(f'  [{idx+1}/{len(SECTIONS)}] 正在生成 "{section_title}" 章节...')

        img_paths = [os.path.join(RES_DIR, f) for f in img_files]
        user_text = prompt_fn(stats)
        section_text = _call_llm_with_images(client, model, REPORT_SYS_PROMPT_BASE, user_text, img_paths)

        # 组装该section内容并立即追加写入
        section_lines = [section_text, '']
        for img_file in img_files:
            covered_images.add(img_file)
            img_path = os.path.join(RES_DIR, img_file)
            if os.path.exists(img_path):
                section_lines.append(f'![]({img_file})')
                section_lines.append('')

        with open(REPORT_PATH, 'a', encoding='utf-8') as f:
            f.write('\n'.join(section_lines))

        print(f'      "{section_title}" 完成 ({len(section_text)}字)，已写入报告')

    # 处理未被覆盖的图片
    all_pngs = sorted([f for f in os.listdir(RES_DIR) if f.endswith('.png')])
    remaining = [f for f in all_pngs if f not in covered_images]
    footer_lines = []
    if remaining:
        footer_lines.append('## 其他图表')
        footer_lines.append('')
        for img_file in remaining:
            footer_lines.append(f'![]({img_file})')
            footer_lines.append('')
    footer_lines.append('---')
    footer_lines.append('')
    footer_lines.append('*本报告由 LLM 自动生成，数据来源于个人微信聊天记录分析*')

    with open(REPORT_PATH, 'a', encoding='utf-8') as f:
        f.write('\n'.join(footer_lines))

    print(f'  报告已保存至: {REPORT_PATH}')
