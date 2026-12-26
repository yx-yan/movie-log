"""Write one entry from the English issue form into data/english.json.

Reads the issue body from the ISSUE_BODY environment variable and prints the entry's date.
On bad input it says why in Chinese (the workflow posts that on the issue), exits with
status 1 and leaves the file alone.
"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data' / 'english.json'
FIRST, LAST = date(2026, 12, 26), date(2027, 12, 31)
SINGAPORE = timezone(timedelta(hours=8))  # no daylight saving

# Labels in .github/ISSUE_TEMPLATE/english.yml and the ids of their fields
LABELS = {'日期': 'date', '题目': 'topic', '一句英文总结': 'line', '时长（分钟）': 'min', 'YouTube 链接': 'yt'}

YOUTUBE = re.compile(
    r'(?:https?://)?(?:youtu\.be/|(?:www\.|m\.)?youtube(?:-nocookie)?\.com/'
    r'(?:watch\?(?:[^#\s]*&)?v=|shorts/|live/|embed/))([\w-]{11})(?![\w-])', re.ASCII | re.IGNORECASE)


class FormError(Exception):
    """The form was filled in wrong; the message goes back to the issue."""


def parse_body(body):
    """Return {field id: value}; headings other than our five labels are dropped."""
    parts = re.split(r'^### (.+?)[ \t]*$', body.replace('\r\n', '\n'), flags=re.MULTILINE)
    fields = dict.fromkeys(LABELS.values(), '')
    for label, value in zip(parts[1::2], parts[2::2]):
        if label in LABELS and value.strip() != '_No response_':
            fields[LABELS[label]] = ' '.join(value.split())
    return fields


def make_entry(fields, today):
    """Check the fields and return the entry to store."""
    raw = fields['date']
    try:
        # fromisoformat alone also takes 20270105 and 2027-W01-2
        day = date.fromisoformat(raw) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw, re.ASCII) else None
    except ValueError:
        day = None
    if not day:
        raise FormError(f'日期“{raw}”无效，要写成 2027-01-05 这样。' if raw else '日期没有填。')
    if not FIRST <= day <= LAST:
        raise FormError(f'日期 {day} 超出范围，只能是 {FIRST} 到 {LAST}。')
    if day > today:
        raise FormError(f'日期 {day} 还没到，新加坡今天是 {today}。')

    if not fields['topic']:
        raise FormError('题目没有填。')
    entry = {'date': raw, 'topic': fields['topic'][:120].rstrip()}
    if fields['line']:
        entry['line'] = fields['line'][:300].rstrip()

    raw = fields['min'] or '3'
    minutes = float(raw) if re.fullmatch(r'\d+(\.\d+)?', raw) else 0
    if not 0.5 <= minutes <= 60:
        raise FormError(f'时长“{raw}”不对，要填 0.5 到 60 之间的数字。')
    entry['min'] = int(minutes) if minutes.is_integer() else minutes

    if fields['yt']:
        video = YOUTUBE.match(fields['yt'])
        if not video:
            raise FormError(f'YouTube 链接“{fields["yt"]}”认不出来，要像 https://youtu.be/dQw4w9WgXcQ 这样。')
        entry['yt'] = video[1]
    return entry


def dump(entries):
    """One entry per line, like data/plan.json."""
    rows = ['  { ' + ', '.join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in e.items()) + ' }'
            for e in entries]
    return '[\n' + ',\n'.join(rows) + '\n]\n' if rows else '[]\n'


def log(body, today, path):
    """Add the entry in body to the file, replacing any entry of the same day."""
    entry = make_entry(parse_body(body), today)
    try:
        entries = json.loads(path.read_text(encoding='utf-8'))
    except ValueError:
        raise FormError(f'data/{path.name} 不是有效的 JSON，要先修好这个文件。') from None
    entries = [e for e in entries if e['date'] != entry['date']] + [entry]
    entries.sort(key=lambda e: e['date'])
    path.write_bytes(dump(entries).encode('utf-8'))
    return entry


if __name__ == '__main__':
    try:
        print(log(os.environ.get('ISSUE_BODY', ''), datetime.now(SINGAPORE).date(), DATA)['date'])
    except FormError as e:
        sys.exit(str(e))
