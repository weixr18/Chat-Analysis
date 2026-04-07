import os, json, re, sys
from collections import defaultdict
import pandas as pd
import yaml
from fix_uid import fix_uids_for_group

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.join(SCRIPT_DIR, '..')
DATA_ROOT = os.path.join(PROJECT_ROOT, 'data')


def load_config(config_path):
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    assert 'me' in config and 'wxid' in config['me'], "config must have me.wxid"
    assert 'groups' in config and len(config['groups']) > 0, "config must list groups"
    return config


def build_user_mapping(chat):
    """复现 gen_user_id_list() 的逻辑，同时建立 u_id -> wxid 映射。

    gen_user_id_list() 读 messages.csv，对 NickName 列做 unique() (保留首次出现顺序)，
    然后 enumerate() 建立 NickName -> u_id 映射。
    这里额外记录每个 NickName 首次出现时的 Sender(wxid)。
    """
    csv_path = os.path.join(DATA_ROOT, chat, 'cleaned', 'messages.csv')
    df = pd.read_csv(csv_path)

    # 与 gen_user_id_list() 一致：unique() 保留首次出现顺序
    all_nicknames = df['NickName'].unique()
    nickname_to_uid = {name: i for i, name in enumerate(all_nicknames)}

    # 遍历 CSV，记录每个 NickName 首次出现时的 Sender
    u_id_to_wxid = {}
    u_id_to_nickname = {}
    seen = set()
    for _, row in df.iterrows():
        nick = row['NickName']
        if nick not in seen:
            seen.add(nick)
            uid = nickname_to_uid[nick]
            u_id_to_wxid[uid] = row['Sender']
            u_id_to_nickname[uid] = nick

    return u_id_to_wxid, u_id_to_nickname


def resolve_nicknames(u_id_to_wxid, u_id_to_nickname, config):
    """根据 config 中的 contacts 列表解析每个 u_id 的显示名称。"""
    contacts_config = {c['wxid']: c['nickname'] for c in config.get('contacts', [])}

    u_id_to_display = {}
    for uid, wxid in u_id_to_wxid.items():
        if wxid in contacts_config:
            u_id_to_display[uid] = contacts_config[wxid]
        else:
            u_id_to_display[uid] = u_id_to_nickname[uid]
    return u_id_to_display


def load_llm_output(chat):
    """加载 data/{chat}/llm/output/ 下所有 .txt 文件中的 topic 数据。"""
    output_dir = os.path.join(DATA_ROOT, chat, 'llm', 'output')
    if not os.path.isdir(output_dir):
        print(f"  [WARN] output dir not found: {output_dir}")
        return []

    all_topics = []
    for filename in sorted(os.listdir(output_dir)):
        if not filename.endswith('.txt'):
            continue
        file_path = os.path.join(output_dir, filename)
        with open(file_path, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
                all_topics.extend(data)
            except json.JSONDecodeError as e:
                print(f"  [WARN] JSON decode error in {file_path}: {e}")
                continue
    return all_topics


def parse_msg(msg_str):
    """解析 'u:N c:...' 格式的消息字符串，返回 (u_id, content)。"""
    match = re.match(r'u:(\d+)\s+c:(.*)', msg_str, re.DOTALL)
    if match:
        return int(match.group(1)), match.group(2)
    return None, msg_str


def filter_and_transform(topics, my_uid, u_id_to_display, source_group):
    """过滤包含 my_uid 的 topic，并将 u:N 替换为 nickname。"""
    my_uid_prefix = f'u:{my_uid} '
    result = []

    for topic in topics:
        msgs = topic.get('msgs', [])
        # 检查是否包含"我"的消息
        if not any(m.startswith(my_uid_prefix) for m in msgs):
            continue

        transformed_msgs = []
        for m in msgs:
            uid, content = parse_msg(m)
            if uid is not None and uid in u_id_to_display:
                transformed_msgs.append(f'{u_id_to_display[uid]}: {content}')
            else:
                transformed_msgs.append(m)

        result.append({
            'Topic': topic.get('Topic', ''),
            'StartTime': topic.get('StartTime', ''),
            'EndTime': topic.get('EndTime', ''),
            'Count': len(transformed_msgs),
            'SourceGroup': source_group,
            'msgs': transformed_msgs,
        })

    return result


def process_group(chat, config):
    """处理单个群组，返回包含"我"的所有 topic 列表。"""
    print(f"\nProcessing group: {chat}")

    # 检查 LLM output 是否存在
    output_dir = os.path.join(DATA_ROOT, chat, 'llm', 'output')
    if not os.path.isdir(output_dir) or len(os.listdir(output_dir)) == 0:
        print(f"  [SKIP] No LLM output for {chat}")
        return []

    # Step 1: 重建 u_id 映射
    u_id_to_wxid, u_id_to_nickname = build_user_mapping(chat)
    print(f"  Users in mapping: {len(u_id_to_wxid)}")

    # Step 2: 找到"我"的 u_id
    my_wxid = config['me']['wxid']
    my_uid = None
    for uid, wxid in u_id_to_wxid.items():
        if wxid == my_wxid:
            my_uid = uid
            break
    if my_uid is None:
        print(f"  [SKIP] 'me' (wxid={my_wxid}) not found in {chat}")
        return []
    print(f"  'me' u_id = {my_uid}")

    # Step 3: 解析 nickname
    u_id_to_display = resolve_nicknames(u_id_to_wxid, u_id_to_nickname, config)

    # Step 4: 加载 LLM output 并修复 u_id
    all_topics = fix_uids_for_group(chat)
    print(f"  Total topics loaded: {len(all_topics)}")

    # Step 5: 过滤和转换
    personal_topics = filter_and_transform(all_topics, my_uid, u_id_to_display, chat)
    print(f"  Topics with 'me': {len(personal_topics)}")

    return personal_topics


def split_by_month(topics):
    """按 StartTime 的年月分组。"""
    monthly = defaultdict(list)
    for t in topics:
        month = t.get('StartTime', '')[:7]  # "YYYY-MM"
        if month:
            monthly[month].append(t)
    return dict(monthly)


def write_monthly(topics, out_dir):
    """将 topics 按月拆分写入 out_dir/{YYYY-MM}.json。"""
    os.makedirs(out_dir, exist_ok=True)
    monthly = split_by_month(topics)
    for month, month_topics in sorted(monthly.items()):
        out_path = os.path.join(out_dir, f'{month}.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(month_topics, f, ensure_ascii=False, indent=2)
    return len(monthly)


def main():
    config_path = os.path.join(SCRIPT_DIR, 'config.yaml')
    config = load_config(config_path)

    groups = config.get('groups', [])
    print(f"Groups to process: {groups}")

    all_personal = []
    for chat in groups:
        personal = process_group(chat, config)

        # 写每群的按月输出
        out_dir = os.path.join(PROJECT_ROOT, 'res', 'personal_dataset', chat)
        n_months = write_monthly(personal, out_dir)
        print(f"  Written: {out_dir}/ ({len(personal)} topics, {n_months} monthly files)")

        all_personal.extend(personal)

    # 按时间排序，写合并的按月输出
    all_personal.sort(key=lambda t: t.get('StartTime', ''))
    combined_dir = os.path.join(PROJECT_ROOT, 'res', 'personal_dataset', '_combined')
    n_months = write_monthly(all_personal, combined_dir)

    print(f"\nDone! Total personal topics: {len(all_personal)}")
    print(f"Combined output: {combined_dir}/ ({n_months} monthly files)")


if __name__ == '__main__':
    main()
