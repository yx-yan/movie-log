"""Tests for log_joke.py. Run: python3 scripts/test_log_joke.py"""
import json
import re
import tempfile
import unittest
from pathlib import Path

import log_joke

ROOT = Path(__file__).resolve().parent.parent


def body(text='第一行\n第二行', source='_No response_', tag='_No response_'):
    return f'### 段子\n\n{text}\n\n### 出处\n\n{source}\n\n### 标签\n\n{tag}'


class LogJokeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'jokes.json'
        self.path.write_text('[]\n', encoding='utf-8')

    def read(self):
        return json.loads(self.path.read_text(encoding='utf-8'))

    def test_adds_and_keeps_line_breaks(self):
        log_joke.log(body(tag='生活').replace('\n', '\r\n'), '30', self.path)
        self.assertEqual(self.read(), [{'id': '30', 'text': '第一行\n第二行', 'tag': '生活'}])

    def test_edit_replaces(self):
        log_joke.log(body('一'), '30', self.path)
        log_joke.log(body('二'), '31', self.path)
        log_joke.log(body('三'), '30', self.path)
        self.assertEqual([j['text'] for j in self.read()], ['三', '二'])

    def test_bad_input_leaves_file_alone(self):
        log_joke.log(body('一条 段子'), '30', self.path)
        before = self.path.read_bytes()
        for text in ('_No response_', '一条\n段子', '长' * 1001):
            with self.assertRaises(log_joke.FormError):
                log_joke.log(body(text), '31', self.path)
        self.assertEqual(self.path.read_bytes(), before)

    def test_other_headings_and_quotes_survive(self):
        text = '### 标题\n"引号" $(date) <b>'
        log_joke.log(body(text), '30', self.path)
        self.assertEqual(self.read()[0]['text'], text)

    def test_labels_match_form(self):
        form = (ROOT / '.github/ISSUE_TEMPLATE/joke.yml').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^      label: (.+)$', form, re.M), list(log_joke.LABELS))

    def test_data_file(self):
        jokes = json.loads(log_joke.DATA.read_text(encoding='utf-8'))
        self.assertEqual(len({j['id'] for j in jokes}), len(jokes))
        self.assertTrue(all(j['text'] for j in jokes))


if __name__ == '__main__':
    unittest.main()
