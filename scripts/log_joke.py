"""Write one joke from the issue form into data/jokes.json.

Reads the ISSUE_BODY and ISSUE environment variables. The issue number is the joke's id,
so editing an issue replaces its joke. On bad input it says why in Chinese (the workflow
posts that on the issue), exits with status 1 and leaves the file alone.
"""
import json
import os
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'data' / 'jokes.json'

# Labels in .github/ISSUE_TEMPLATE/joke.yml and the keys they are stored under
LABELS = {'段子': 'text', '出处': 'from', '标签': 'tag'}
LIMITS = {'text': 1000, 'from': 100, 'tag': 20}


class FormError(Exception):
    """The form was filled in wrong; the message goes back to the issue."""


def parse_body(body):
    """Return {key: value}. Only our own labels split the body, so a joke may contain other headings."""
    parts = re.split(rf'^### ({"|".join(LABELS)})[ \t]*$', body.replace('\r\n', '\n'), flags=re.MULTILINE)
    fields = dict.fromkeys(LABELS.values(), '')
    for label, value in zip(parts[1::2], parts[2::2]):
        value = value.strip()
        if value != '_No response_':
            # Only the joke itself keeps its line breaks
            fields[LABELS[label]] = value if label == '段子' else ' '.join(value.split())
    return fields


def log(body, issue, path):
    fields = parse_body(body)
    if not fields['text']:
        raise FormError('段子没有填。')
    for label, key in LABELS.items():
        if len(fields[key]) > LIMITS[key]:
            raise FormError(f'{label}太长了，最多 {LIMITS[key]} 个字。')
    try:
        jokes = json.loads(path.read_text(encoding='utf-8'))
    except ValueError:
        raise FormError(f'data/{path.name} 不是有效的 JSON，要先修好这个文件。') from None
    joke = {'id': issue, **{k: v for k, v in fields.items() if v}}
    if any(''.join(j['text'].split()) == ''.join(joke['text'].split()) for j in jokes if j['id'] != issue):
        raise FormError('这条已经收过了。')
    for i, old in enumerate(jokes):
        if old['id'] == issue:
            jokes[i] = joke
            break
    else:
        jokes.append(joke)
    rows = ',\n'.join('  ' + json.dumps(j, ensure_ascii=False) for j in jokes)
    path.write_bytes(f'[\n{rows}\n]\n'.encode('utf-8'))


if __name__ == '__main__':
    try:
        log(os.environ['ISSUE_BODY'], os.environ['ISSUE'], DATA)
    except FormError as e:
        sys.exit(str(e))
