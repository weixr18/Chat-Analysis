# -*- coding: utf-8 -*-
"""个人社交分析入口脚本

Usage:
    python main.py              # 运行全部分析（含LLM话题分类）
    python main.py --skip-llm   # 跳过LLM分类，仅基于缓存做可视化
"""

import argparse
import os
import sys

# 确保当前目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import load_all_data, load_config
import social_activity
import interaction
import topic_analysis
import fun_stats
import report_gen


def main():
    parser = argparse.ArgumentParser(description='个人社交分析可视化')
    parser.add_argument('--skip-llm', action='store_true',
                        help='跳过LLM话题分类（仅使用已有缓存）')
    args = parser.parse_args()

    print('=' * 50)
    print('个人社交分析可视化')
    print('=' * 50)

    # 加载配置
    me_name, contacts = load_config()
    print(f'\n当前用户: {me_name}')
    print(f'已知联系人: {len(contacts)} 人')

    # 加载数据
    print('\n正在加载数据...')
    df = load_all_data()
    print(f'加载完成: {len(df)} 个话题, {df["count"].sum()} 条消息')
    print(f'时间范围: {df["start_time"].min():%Y-%m-%d} ~ {df["end_time"].max():%Y-%m-%d}')
    print(f'涉及群聊: {", ".join(sorted(df["source_group"].unique()))}')

    # 模块1：社交活跃度
    social_activity.plot_all(df)

    # 模块2：互动排名
    interaction.plot_all(df)

    # 模块3：话题分析
    topic_categories = topic_analysis.plot_all(df, skip_llm=args.skip_llm)

    # 模块4：趣味分析
    fun_stats.plot_all(df)

    # 模块5：生成Markdown报告
    report_gen.generate_report(df, me_name, contacts, topic_categories)

    # 汇总
    res_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'res', 'personal_analytics')
    print('\n' + '=' * 50)
    print(f'所有图表已保存至: {res_dir}/')
    pngs = sorted([f for f in os.listdir(res_dir) if f.endswith('.png')])
    for f in pngs:
        print(f'  - {f}')
    print(f'\n共生成 {len(pngs)} 张图表')


if __name__ == '__main__':
    main()
