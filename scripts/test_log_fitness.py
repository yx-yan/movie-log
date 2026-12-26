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


def body(date='2027-01-05', parts='上胸 二头'):
    """The issue body GitHub makes from the form."""
    return f'### 日期\n\n{date}\n\n### 练了哪里\n\n{parts}'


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

    def test_saves_in_a_fixed_order(self):
        self.log(body(parts='二头、上胸'))
        self.assertEqual(self.path.read_text(encoding='utf-8'), '[\n  { "date": "2027-01-05", "parts": ["上胸", "二头"] }\n]\n')

    def test_separators_repeats_and_crlf(self):
        for text in ('背阔 臀部', '背阔,臀部', '背阔，臀部 背阔', '背阔+臀部'):
            self.assertEqual(self.log(body(parts=text).replace('\n', '\r\n'))['parts'], ['背阔', '臀部'])

    def test_a_group_means_all_its_parts(self):
        self.assertEqual(self.log(body(parts='肩 前束 有氧'))['parts'], ['前束', '中束', '后束', '有氧'])

    def test_same_day_is_replaced_and_days_are_sorted(self):
        for day, parts in (('2027-01-06', '小腿'), ('2027-01-05', '中胸'), ('2027-01-06', '有氧')):
            self.log(body(day, parts))
        self.assertEqual(json.loads(self.path.read_text(encoding='utf-8')),
                         [{'date': '2027-01-05', 'parts': ['中胸']}, {'date': '2027-01-06', 'parts': ['有氧']}])

    def test_bad_input(self):
        self.refuses(body(date='2027-02-30'), '无效')
        self.refuses(body(date='_No response_'), '没有填')
        self.refuses(body(date='2027-02-11'), '还没到')
        self.refuses(body(date='2026-12-01'), '太早')
        self.refuses(body(parts='_No response_'), '没有填')
        self.refuses(body(parts='胸 脖子'), '不认识“脖子”')

    def test_bad_file_is_left_alone(self):
        self.path.write_text('oops', encoding='utf-8')
        self.refuses(body(), 'JSON')

    def test_labels_match_the_form(self):
        form = (ROOT / '.github/ISSUE_TEMPLATE/fitness.yml').read_text(encoding='utf-8')
        self.assertEqual(dict(zip(re.findall(r'^      label: (.+)$', form, re.M), re.findall(r'^    id: (.+)$', form, re.M))), log_fitness.LABELS)


if __name__ == '__main__':
    unittest.main()
