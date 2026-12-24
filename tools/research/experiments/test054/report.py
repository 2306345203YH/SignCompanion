"""Check the isolated-word subset of verify054 and render the split report."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'verify054/windows.jsonl'
GROUPS = dict(variant='同词动作变体', context='词义有歧义', unclear='动作不清')
LOCK = {
    'cases.csv': 'e810582d797840a89cbd6809409bc5c137662f730ed990339a3d21c2ddd7b466',
    'review.csv': 'b41f42470771aa41d7e036a2086332c52d76988b2efe3316bdc855574a2fa19d',
    'windows.jsonl': '9ff2b5bd44219de4931aaced12d2844b6332605fcefc80d66ef9bb8a86faf32b'
}


def locked(name):
    data = (HERE/name).read_bytes()
    assert sha256(data).hexdigest() == LOCK[name], name
    return data.decode('utf8').splitlines()


def load():
    records = map(json.loads, SOURCE.read_bytes().splitlines())
    header = next(records)
    for name in ('before', 'after', 'previous_model', 'model'):
        assert re.fullmatch('[0-9a-f]{64}', header[name]), name
    rows = [r for r in records if r['kind'] == 'independent']
    by_key = {r['key']: r for r in rows}
    assert len(by_key) == len(rows) == 39
    ordered = []
    for c, g, w in zip(csv.DictReader(locked('cases.csv')), csv.DictReader(locked('review.csv')),
                       map(json.loads, locked('windows.jsonl')), strict=True):
        key = c['key']
        assert key == g['key'] == w['key']
        if g['group'] == 'overlap':
            assert key not in by_key
            continue
        r = by_key.pop(key)
        assert r['group'] == g['group'] and r['target'] == c['action'], key
        assert r['sha256'] == w['input_sha256'] and r['n'] == w['frames'], key
        for name in ('before', 'predict'):
            assert r[name] is None or re.fullmatch('[0-9]{4}', r[name]), key
        ordered.append(dict(r, label=c['label']))
    assert not by_key
    return header, ordered


def direct(r, field):
    if r[field] is None:
        return '未确认'
    return '命中' if r[field] == r['target'] else '误答'


def result(value):
    return '未确认' if value is None else value


def render(header, rows):
    main = [r for r in rows if r['group'] == 'match']
    targets = {r['target'] for r in main}
    lines = [
        '# 新录像的孤立词复测', '',
        f'共核对 {len(rows)} 段 CSL-Lex 录像、{sum(r["n"] for r in rows):,} 帧。'
        f'其中 {len(main)} 段的动作和词义与示范相符，覆盖 {len(targets)} 个动作编号。'
        '来源没有提供表演者编号，无法确认跨人独立性。', '',
        '## 动作和词义相符', '',
        '| 版本 | 直接命中 | 明确误答 | 未确认 | 命中率 |',
        '|---|---:|---:|---:|---:|'
    ]
    for title, field in [('原版', 'before'), ('复测版', 'predict')]:
        counts = Counter(direct(r, field) for r in main)
        lines.append(f'| {title} | {counts["命中"]} | {counts["误答"]} | {counts["未确认"]} | '
                     f'{counts["命中"] / len(main):.1%} |')
    changed = sum(r['before'] != r['predict'] for r in main)
    comparison = f'有 {changed} 段的直接结果发生变化。' if changed else '两版逐条直接结果相同。'
    lines.extend([
        '', comparison + '相似示范、候选和局部提示都按未确认计。'
        '“开车”和“方向盘”共用 2776，编号命中不能说明区分了词义。', '',
        '| 录像 | 来源词 | 目标编号 | 原版 | 复测版 | 复测版双候选 |',
        '|---|---|---|---|---|---|'
    ])
    for r in main:
        pair = '、'.join(r['Comparison']) if r['Comparison'] else '无'
        lines.append(f'| {r["key"]} | {r["label"]} | {r["target"]} | {result(r["before"])} | '
                     f'{result(r["predict"])} | {pair} |')
    lines.extend([
        '', '## 其他录像', '',
        '下列录像仅记录返回情况，不判对错，也不计入词外误报。另有两段疑似重复，已在回放前排除。', '',
        '| 分组 | 录像数 | 原版直接返回 | 复测版直接返回 | 复测版未确认 | 其中有双候选 |',
        '|---|---:|---:|---:|---:|---:|'
    ])
    for code, title in GROUPS.items():
        group = [r for r in rows if r['group'] == code]
        before = sum(r['before'] is not None for r in group)
        after = sum(r['predict'] is not None for r in group)
        pairs = sum(r['predict'] is None and bool(r['Comparison']) for r in group)
        lines.append(f'| {title} | {len(group)} | {before} | {after} | {len(group)-after} | {pairs} |')
    lines.extend([
        '', '## 复核', '',
        '版本取自[回放文件](../verify054/windows.jsonl)首行。下表记录识别器和模型文件的 SHA-256。', '',
        '| 版本 | 识别器 | 模型 |', '|---|---|---|',
        f'| 原版 | `{header["before"]}` | `{header["previous_model"]}` |',
        f'| 复测版 | `{header["after"]}` | `{header["model"]}` |', '',
        '按[取样协议](protocol.md)对照[样本](cases.csv)、[分组](review.csv)和[输入摘要](windows.jsonl)。'
        '脚本只统计 independent 记录，不训练或调整模型。', '',
        '在项目根目录运行 [windows.py](../verify054/windows.py) 可重新执行 C# 回放。'
        '回放文件更新后运行以下命令生成本报告，加 `--check` 可只核对结果。', '',
        '```powershell', 'python -B -X utf8 tools/research/experiments/test054/report.py', '```', ''
    ])
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    text = render(*load())
    output = HERE/'README.md'
    if args.check:
        assert output.read_text('utf8') == text, 'README.md does not match the current replay'
    else:
        output.write_text(text, encoding='utf8', newline='\n')
    print('39 independent windows checked')
