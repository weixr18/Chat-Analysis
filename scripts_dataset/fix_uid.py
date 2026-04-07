"""
修复 LLM 幻觉导致的 u_id 映射错误。

问题：LLM 输出中 u:xx 的数字与 input 中不一致（如 input u:59 → output u:57）。
方案：通过消息内容匹配，两阶段修复：
  第一阶段：内容唯一匹配修正
  第二阶段：同一 txt 内关联消歧
"""

import os, re, json
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.join(SCRIPT_DIR, '..')
DATA_ROOT = os.path.join(PROJECT_ROOT, 'data')


# ==================== 解析函数 ====================


def parse_input_line(line):
    """解析 input 行 → (uid, content, time_offset, msg_id)"""
    # 格式: u:2 c:"内容" t:0 id:0
    match = re.match(r'u:(\d+)\s+c:"(.*)"\s+t:(\d+)\s+id:(\d+)', line.strip())
    if match:
        return int(match.group(1)), match.group(2), int(match.group(3)), int(match.group(4))
    return None


def parse_output_msg(msg_str):
    """解析 output msg → (uid, content)
    output 格式: u:57 c:哈哈 意料之中  (注意 content 没有引号)
    """
    match = re.match(r'u:(\d+)\s+c:(.*)', msg_str.strip(), re.DOTALL)
    if match:
        return int(match.group(1)), match.group(2)
    return None, msg_str


def make_content_key(content, prefix_len=80):
    """生成用于匹配的 content key，取前 prefix_len 个字符"""
    return content[:prefix_len]


# ==================== Input 映射构建 ====================


def build_input_mapping(chat, month):
    """从 input 文件构建 content 映射。

    返回:
        content_to_uid: {content_key: uid}  — 唯一匹配
        content_to_uids: {content_key: [uid, ...]}  — 有歧义（多人都发过相同内容）
    """
    input_path = os.path.join(DATA_ROOT, chat, 'llm', 'input', f'{month}.txt')
    if not os.path.exists(input_path):
        return {}, {}

    key_uids = defaultdict(list)
    with open(input_path, 'r', encoding='utf-8') as f:
        for line in f:
            parsed = parse_input_line(line)
            if parsed is None:
                continue
            uid, content, _, _ = parsed
            key = make_content_key(content)
            key_uids[key].append(uid)

    content_to_uid = {}
    content_to_uids = {}
    for key, uids in key_uids.items():
        unique_uids = list(dict.fromkeys(uids))
        if len(unique_uids) == 1:
            content_to_uid[key] = unique_uids[0]
        else:
            content_to_uids[key] = unique_uids

    return content_to_uid, content_to_uids


# ==================== 第一阶段：内容匹配 ====================


def stage1_process_file(chat, month, content_to_uid, content_to_uids):
    """处理单个 output 文件，第一阶段修正。

    返回:
        topics: 修正后的 topics 列表
        ambiguous_items: [{wrong_uid, content, candidates}, ...]
        raw_fix_map: {wrong_uid: correct_uid}  — 本次文件中所有确定的修正映射
        stats: {total, fixed, ambiguous, not_found}
    """
    output_path = os.path.join(DATA_ROOT, chat, 'llm', 'output', f'{month}.txt')
    if not os.path.exists(output_path):
        return [], [], {}, {'total': 0, 'fixed': 0, 'ambiguous': 0, 'not_found': 0}

    with open(output_path, 'r', encoding='utf-8') as f:
        try:
            topics = json.load(f)
        except json.JSONDecodeError:
            print(f"  [WARN] JSON decode error in {output_path}")
            return [], [], {}, {'total': 0, 'fixed': 0, 'ambiguous': 0, 'not_found': 0}

    ambiguous_items = []
    raw_fix_map = {}  # wrong_uid → correct_uid (确定的修正)
    stats = {'total': 0, 'fixed': 0, 'ambiguous': 0, 'not_found': 0}

    for topic in topics:
        new_msgs = []
        for msg_str in topic.get('msgs', []):
            stats['total'] += 1
            wrong_uid, content = parse_output_msg(msg_str)
            if wrong_uid is None:
                new_msgs.append(msg_str)
                continue

            key = make_content_key(content)
            if key in content_to_uid:
                correct_uid = content_to_uid[key]
                if correct_uid != wrong_uid:
                    stats['fixed'] += 1
                    raw_fix_map[wrong_uid] = correct_uid
                new_msgs.append(f'u:{correct_uid} c:{content}')
            elif key in content_to_uids:
                stats['ambiguous'] += 1
                ambiguous_items.append({
                    'wrong_uid': wrong_uid,
                    'content': content,
                    'candidates': content_to_uids[key],
                })
                new_msgs.append(msg_str)  # 暂保留原值
            else:
                stats['not_found'] += 1
                new_msgs.append(msg_str)

        topic['msgs'] = new_msgs

    return topics, ambiguous_items, raw_fix_map, stats


# ==================== 第二阶段：关联消歧 ====================


def stage2_disambiguate_file(ambiguous_items, raw_fix_map):
    """第二阶段：利用同一文件中其他已确定的修正来消歧。

    逻辑：如果同一 output txt 中，u:57 的其他消息都修正为 input 的 u:59，
    那么 ambiguous 的 u:57 也应该是 u:59。

    参数:
        ambiguous_items: 第一阶段产生的歧义条目
        raw_fix_map: 第一阶段确定的 {wrong_uid: correct_uid} 映射
        content_to_uid, content_to_uids: input 映射

    返回:
        resolved_map: {content_key: resolved_uid}  — 已消歧的内容→uid映射
        unresolved_count: 仍未解决的数量
    """
    if not ambiguous_items:
        return {}, 0

    # 按 wrong_uid 分组
    grouped = defaultdict(list)
    for item in ambiguous_items:
        grouped[item['wrong_uid']].append(item)

    resolved_map = {}
    unresolved = 0

    for wrong_uid, items in grouped.items():
        # 策略1：如果该 wrong_uid 在其他消息中已经确定修正为某个 correct_uid
        if wrong_uid in raw_fix_map:
            correct_uid = raw_fix_map[wrong_uid]
            for item in items:
                key = make_content_key(item['content'])
                if correct_uid in item['candidates']:
                    resolved_map[key] = correct_uid
                else:
                    # 确定的 correct_uid 不在 candidates 中，仍有歧义
                    unresolved += 1
            continue

        # 策略2：统计 candidates 的出现频率，取最高者
        candidate_counts = defaultdict(int)
        for item in items:
            for c in item['candidates']:
                candidate_counts[c] += 1

        if len(candidate_counts) == 1:
            # 只有一个 candidate，直接用
            uid = list(candidate_counts.keys())[0]
            for item in items:
                resolved_map[make_content_key(item['content'])] = uid
        elif candidate_counts:
            # 多个 candidate，取频率最高的
            best_uid = max(candidate_counts, key=candidate_counts.get)
            for item in items:
                resolved_map[make_content_key(item['content'])] = best_uid
        else:
            unresolved += len(items)

    return resolved_map, unresolved


def apply_resolved_map(topics, resolved_map):
    """将第二阶段的消歧结果应用到 topics 的 msgs 中。"""
    for topic in topics:
        new_msgs = []
        for msg_str in topic.get('msgs', []):
            uid, content = parse_output_msg(msg_str)
            if uid is None:
                new_msgs.append(msg_str)
                continue
            key = make_content_key(content)
            if key in resolved_map:
                new_msgs.append(f'u:{resolved_map[key]} c:{content}')
            else:
                new_msgs.append(msg_str)
        topic['msgs'] = new_msgs


# ==================== 主入口 ====================


def fix_uids_for_group(chat):
    """对一个群组执行两阶段 u_id 修复，返回修正后的 all_topics 列表。"""
    print(f"\n[fix_uid] Processing group: {chat}")

    output_dir = os.path.join(DATA_ROOT, chat, 'llm', 'output')
    if not os.path.isdir(output_dir):
        print("  No output directory found")
        return []

    all_topics = []
    total_stats = {'total': 0, 'fixed': 0, 'ambiguous': 0, 'not_found': 0}
    total_stage2_resolved = 0
    total_stage2_unresolved = 0

    for filename in sorted(os.listdir(output_dir)):
        if not filename.endswith('.txt'):
            continue
        month = filename[:-4]

        # 构建 input 映射
        content_to_uid, content_to_uids = build_input_mapping(chat, month)

        # 第一阶段
        topics, ambiguous_items, raw_fix_map, stats = stage1_process_file(
            chat, month, content_to_uid, content_to_uids)
        for k in total_stats:
            total_stats[k] += stats[k]

        # 第二阶段
        resolved_map, unresolved = stage2_disambiguate_file(
            ambiguous_items, raw_fix_map)
        total_stage2_resolved += len(resolved_map)
        total_stage2_unresolved += unresolved

        # 应用第二阶段修正
        apply_resolved_map(topics, resolved_map)

        all_topics.extend(topics)

    print(f"  Stage 1: total={total_stats['total']}, fixed={total_stats['fixed']}, "
          f"ambiguous={total_stats['ambiguous']}, not_found={total_stats['not_found']}")
    print(f"  Stage 2: resolved={total_stage2_resolved}, unresolved={total_stage2_unresolved}")

    return all_topics
