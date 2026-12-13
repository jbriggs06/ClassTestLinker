"""Synthetic regression tests: no third-party dataset, Java execution, or API access."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from class_test_linker import run, basename_class, focal_usage_signals


class StaticAnalysisSmokeTests(unittest.TestCase):
    def test_sample_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'output.csv'
            run(str(ROOT / 'examples'), str(output), 'human')
            with output.open(newline='', encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            row = rows[0]
            self.assertEqual(row['focal_class_simple'], 'Calculator')
            self.assertEqual(row['test_source'], 'human')
            self.assertEqual(int(row['assertion_count']), 1)
            self.assertEqual(int(row['count_assertEquals']), 1)
            self.assertEqual(row['mentions_focal_token'], 'True')
            self.assertEqual(row['uses_focal_constructor'], 'True')
            self.assertEqual(row['has_conditional_logic'], 'False')

    def test_recursive_json_discovery_and_source_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'input' / 'nested'
            data.mkdir(parents=True)
            payload = json.loads((ROOT / 'examples/sample.json').read_text(encoding='utf-8'))
            (data / 'one.json').write_text(json.dumps(payload), encoding='utf-8')
            output = Path(tmp) / 'observations.csv'
            run(str(data.parent), str(output), 'llm_zero')
            with output.open(newline='', encoding='utf-8') as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['test_source'], 'llm_zero')
            self.assertEqual(rows[0]['sample_json'], 'one.json')

    def test_cli_creates_nested_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'nested' / 'demo.csv'
            result = subprocess.run(
                [sys.executable, str(ROOT / 'class_test_linker.py'),
                 str(ROOT / 'examples'), str(dest), 'human'],
                cwd=str(ROOT), capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(dest.is_file())

    def test_small_utilities(self):
        self.assertEqual(basename_class('src/demo/Calculator.java'), 'Calculator')
        mentions, constructor, member = focal_usage_signals(
            'Calculator x = new Calculator(); Calculator.staticCall();', 'Calculator'
        )
        self.assertTrue(all([mentions, constructor, member]))


if __name__ == '__main__':
    unittest.main()
