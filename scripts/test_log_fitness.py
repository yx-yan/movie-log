"""Tests for log_fitness.py. Run: python3 scripts/test_log_fitness.py"""
import json
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

import log_fitness

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2027, 2, 10)


def body(date='2027-01-05', text='胸 三头'):
    """The issue body GitHub makes from the form."""
    return f'### 日期\n\n{date}\n\n### 练了什么\n\n{text}'


class LogFitnessTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'fitness.json'
        self.path.write_text('[]\n', encoding='utf-8')

    def log(self, text):
        return log_fitness.log(text, TODAY, self.path)

    def refuses(self, text, reason):
        before = self.path.read_bytes()
        with self.assertRaisesRegex(log_fitness.FormError, reason):
            self.log(text)
        self.assertEqual(self.path.read_bytes(), before)

    def test_saves_the_text_as_written(self):
        self.log(body(text='胸，卧推 60kg\r\n跑步 "5 km"'))
        self.assertEqual(self.path.read_text(encoding='utf-8'),
                         '[\n  { "date": "2027-01-05", "text": "胸，卧推 60kg 跑步 \\"5 km\\"" }\n]\n')

    def test_same_day_is_replaced_and_days_are_sorted(self):
        for day, text in (('2027-01-06', '腿'), ('2027-01-05', '胸'), ('2027-01-06', '跑步')):
            self.log(body(day, text))
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')),
                         [{'date': '2027-01-05', 'text': '胸'}, {'date': '2027-01-06', 'text': '跑步'}])

    def test_bad_input(self):
        self.refuses(body(date='2027-02-30'), '无效')
        self.refuses(body(date='_No response_'), '没有填')
        self.refuses(body(date='2027-02-11'), '还没到')
        self.refuses(body(date='2026-12-01'), '太早')
        self.refuses(body(text='_No response_'), '没有填')
        self.refuses(body(text='练' * 61), '太长')

    def test_bad_file_is_left_alone(self):
        self.path.write_text('oops', encoding='utf-8')
        self.refuses(body(), 'JSON')

    def test_labels_match_the_form(self):
        form = (ROOT / '.github/ISSUE_TEMPLATE/fitness.yml').read_text(encoding='utf-8')
        self.assertEqual(dict(zip(re.findall(r'^      label: (.+)$', form, re.M), re.findall(r'^    id: (.+)$', form, re.M))), log_fitness.LABELS)


if __name__ == '__main__':
    unittest.main()
