"""Write one entry from the fitness issue form into data/fitness.json.

Reads the issue body from the ISSUE_BODY environment variable and prints the entry's date.
On bad input it says why in Chinese (the workflow posts that on the issue), exits with
status 1 and leaves the file alone.
"""
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from log_english import SINGAPORE, FormError, dump

DATA = Path(__file__).resolve().parent.parent / 'data' / 'fitness.json'
FIRST = date(2026, 12, 26)
GROUPS = {
    '胸': ('上胸', '中胸', '下胸'), '背': ('斜方', '背阔', '中背', '下背'), '腿': ('前腿', '后腿', '臀部', '小腿'),
    '肩': ('前束', '中束', '后束'), '手臂': ('二头', '三头', '小臂'), '核心': ('腹肌', '侧腹'), '有氧': ('有氧',),
}
PARTS = tuple(p for parts in GROUPS.values() for p in parts)

# Labels in .github/ISSUE_TEMPLATE/fitness.yml and the ids of their fields
LABELS = {'日期': 'date', '练了哪里': 'parts'}


def parse_body(body):
    """Return {field id: value}; other headings are dropped."""
    pieces = re.split(r'^### (.+?)[ \t]*$', body.replace('\r\n', '\n'), flags=re.MULTILINE)
    fields = dict.fromkeys(LABELS.values(), '')
    for label, value in zip(pieces[1::2], pieces[2::2]):
        if label in LABELS and value.strip() != '_No response_':
            fields[LABELS[label]] = ' '.join(value.split())
    return fields


def make_entry(fields, today):
    """Check the fields and return the entry to store."""
    raw = fields['date']
    try:
        day = date.fromisoformat(raw) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw, re.ASCII) else None
    except ValueError:
        day = None
    if not day:
        raise FormError(f'日期“{raw}”无效，要写成 2027-01-05 这样。' if raw else '日期没有填。')
    if day < FIRST:
        raise FormError(f'日期 {day} 太早了，从 {FIRST} 开始记。')
    if day > today:
        raise FormError(f'日期 {day} 还没到。')

    words = [w for w in re.split(r'[\s,，、+/]+', fields['parts']) if w]
    if not words:
        raise FormError('练了哪里没有填。')
    # A group such as 胸 stands for all its parts
    words = [p for w in words for p in GROUPS.get(w, (w,))]
    unknown = [w for w in words if w not in PARTS]
    if unknown:
        raise FormError(f'不认识“{"、".join(unknown)}”，只能从{"、".join(PARTS)}里选，也可以写{"、".join(GROUPS)}。')
    return {'date': day.isoformat(), 'parts': [p for p in PARTS if p in words]}


def log(body, today, path):
    """Add the entry in body to the file, replacing any entry of the same day."""
    entry = make_entry(parse_body(body), today)
    try:
        entries = json.loads(path.read_text(encoding='utf-8'))
    except ValueError:
        raise FormError(f'data/{path.name} 不是有效的 JSON，要先修好这个文件。') from None
    entries = sorted([e for e in entries if e['date'] != entry['date']] + [entry], key=lambda e: e['date'])
    path.write_bytes(dump(entries).encode('utf-8'))
    return entry


if __name__ == '__main__':
    try:
        print(log(os.environ.get('ISSUE_BODY', ''), datetime.now(SINGAPORE).date(), DATA)['date'])
    except FormError as e:
        sys.exit(str(e))
