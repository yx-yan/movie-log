"""Tests for log_english.py. Run: python3 scripts/test_log_english.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

import log_english

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2027, 2, 10)
EMPTY = '_No response_'
ID = 'dQw4w9WgXcQ'


def body(date='2027-01-05', topic='A time something I built broke', line=EMPTY, min=EMPTY, yt=EMPTY):
    """The issue body GitHub makes from the form."""
    return '\n\n'.join(f'### {label}\n\n{value}' for label, value in
                       zip(log_english.LABELS, (date, topic, line, min, yt)))


class LogEnglishTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'english.json'
        self.path.write_text('[]\n', encoding='utf-8')

    def log(self, text):
        return log_english.log(text, TODAY, self.path)

    def saved(self):
        return json.loads(self.path.read_text(encoding='utf-8'))

    def refuses(self, text, reason):
        """The form is turned down with this reason and nothing is written."""
        before = self.path.read_bytes()
        with self.assertRaisesRegex(log_english.FormError, reason):
            self.log(text)
        self.assertEqual(self.path.read_bytes(), before)

    def test_full_form(self):
        self.log(body(line='I learned to test the failure path first.', min='4', yt=f'https://youtu.be/{ID}'))
        self.assertEqual(self.path.read_text(encoding='utf-8'), '''[
  { "date": "2027-01-05", "topic": "A time something I built broke", "line": "I learned to test the failure path first.", "min": 4, "yt": "dQw4w9WgXcQ" }
]
''')

    def test_only_date_and_topic(self):
        self.log(body())
        self.assertEqual(self.saved(), [{'date': '2027-01-05', 'topic': 'A time something I built broke', 'min': 3}])

    def test_crlf(self):
        text = body(line='One line.', min='5', yt=f'https://youtu.be/{ID}')
        self.assertEqual(self.log(text.replace('\n', '\r\n')), self.log(text))
        self.assertNotIn(b'\r', self.path.read_bytes())

    def test_quotes_and_script(self):
        line = '''He said "it's fine" \\ <script>alert(1)</script> & 你好'''
        self.log(body(line=line))
        self.assertEqual(self.saved()[0]['line'], line)

    def test_youtube_links(self):
        for link in (f'https://youtu.be/{ID}', f'https://youtu.be/{ID}?si=abc_DEF-123',
                     f'https://www.youtube.com/watch?v={ID}', f'https://m.youtube.com/watch?app=desktop&v={ID}&t=10s',
                     f'https://youtube.com/shorts/{ID}?feature=share', f'https://www.youtube.com/live/{ID}',
                     f'https://www.youtube.com/embed/{ID}', f'youtu.be/{ID}'):
            with self.subTest(link):
                self.assertEqual(self.log(body(yt=link))['yt'], ID)

    def test_unknown_youtube_links(self):
        for link in ('https://vimeo.com/123456789', 'https://youtu.be/short', f'https://youtu.be/{ID}x', ID,
                     'https://www.youtube.com/@someone', 'https://www.youtube.com/watch?list=PL1234567890',
                     f'https://example.com/?u=https://youtu.be/{ID}', 'https://[youtu.be'):
            with self.subTest(link):
                self.refuses(body(yt=link), 'YouTube 链接.*认不出来')

    def test_bad_dates(self):
        for day, reason in (('2027-02-30', '无效'), ('2027-1-5', '无效'), ('20270105', '无效'), ('昨天', '无效'),
                            (EMPTY, '没有填'), ('2026-12-25', '超出范围'), ('2028-01-01', '超出范围'),
                            ('2027-02-11', '还没到')):
            with self.subTest(day):
                self.refuses(body(date=day), f'日期.*{reason}')

    def test_first_day_and_today(self):
        self.log(body(date='2026-12-26'))
        self.log(body(date='2027-02-10'))
        self.assertEqual([e['date'] for e in self.saved()], ['2026-12-26', '2027-02-10'])

    def test_no_topic(self):
        self.refuses(body(topic=EMPTY), '题目没有填')
        self.refuses('', '日期没有填')

    def test_minutes(self):
        for text, saved in (('3.0', '3'), ('2.5', '2.5'), ('0.5', '0.5'), ('60', '60'), (EMPTY, '3')):
            with self.subTest(text):
                self.assertEqual(json.dumps(self.log(body(min=text))['min']), saved)

    def test_bad_minutes(self):
        for text in ('three', '三', '3 min', 'nan', '-3', '0', '0.4', '60.5', '9' * 400):
            with self.subTest(text):
                self.refuses(body(min=text), '时长.*不对')

    def test_same_day_twice(self):
        self.log(body(line='First take.', yt=f'https://youtu.be/{ID}'))
        self.log(body(topic='Another topic', min='2'))
        self.assertEqual(self.saved(), [{'date': '2027-01-05', 'topic': 'Another topic', 'min': 2}])

    def test_one_entry_per_line_in_date_order(self):
        days = ['2027-01-05', '2026-12-31', '2027-02-01']
        entries = [self.log(body(date=day)) for day in days]
        lines = self.path.read_text(encoding='utf-8').split('\n')
        self.assertEqual((lines[0], lines[-2:]), ('[', [']', '']))
        self.assertEqual([json.loads(row.rstrip(',')) for row in lines[1:-2]], sorted(entries, key=lambda e: e['date']))
        # The same writer reproduces data/plan.json, so the two files look alike
        plan = (ROOT / 'data' / 'plan.json').read_text(encoding='utf-8')
        self.assertEqual(log_english.dump(json.loads(plan)), plan)

    def test_long_text_is_cut_and_spaces_collapse(self):
        entry = self.log(body(topic='t' * 130, line='a  b\t c\n\nd ' + 'x' * 400))
        self.assertEqual(entry['topic'], 't' * 120)
        self.assertEqual((entry['line'][:8], len(entry['line'])), ('a b c d ', 300))

    def test_other_headings_are_dropped(self):
        entry = self.log(body(line='Mine.') + '\n\n### 备注\n\nnot for the page')
        self.assertEqual(entry, {'date': '2027-01-05', 'topic': 'A time something I built broke', 'line': 'Mine.', 'min': 3})

    def test_broken_data_file(self):
        self.path.write_text('[{,]', encoding='utf-8')
        self.refuses(body(), '不是有效的 JSON')

    def test_labels_match_the_form(self):
        form = (ROOT / '.github' / 'ISSUE_TEMPLATE' / 'english.yml').read_text(encoding='utf-8')
        fields = re.findall(r'id: (\w+)\n +attributes:\n +label: (.+)', form)
        self.assertEqual({label: name for name, label in fields}, log_english.LABELS)

    def test_command(self):
        """Run a copy the way the workflow does; the data file sits next to it."""
        root = self.path.parent
        (root / 'scripts').mkdir()
        (root / 'data').mkdir()
        script = shutil.copy(log_english.__file__, root / 'scripts')
        data = shutil.copy(self.path, root / 'data')

        def run(text):
            return subprocess.run([sys.executable, script], env={**os.environ, 'ISSUE_BODY': text, 'PYTHONUTF8': '1'},
                                  capture_output=True, encoding='utf-8')

        good = run(body(date='2026-12-26'))
        self.assertEqual((good.returncode, good.stdout, good.stderr), (0, '2026-12-26\n', ''))
        written = Path(data).read_text(encoding='utf-8')
        self.assertIn('"2026-12-26"', written)
        bad = run(body(date='2026-13-01'))
        self.assertEqual((bad.returncode, bad.stdout), (1, ''))
        self.assertEqual(bad.stderr, '日期“2026-13-01”无效，要写成 2027-01-05 这样。\n')
        self.assertEqual(Path(data).read_text(encoding='utf-8'), written)


if __name__ == '__main__':
    unittest.main()
