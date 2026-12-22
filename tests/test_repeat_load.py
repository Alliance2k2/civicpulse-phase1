"""Verify repeat loading with synthetic records, without client files."""
import csv
import unittest
from pathlib import Path
from uuid import uuid4

from civicpulse.loader import FIELDS, connect, load, snapshot


class RepeatLoadTests(unittest.TestCase):
    def test_same_month_twice_keeps_row_counts(self):
        root = Path(__file__).resolve().parents[1] / 'data' / 'tests' / uuid4().hex
        root.mkdir(parents=True)
        source = root / 'VUVL_dockets_2025_11.csv'
        row = dict.fromkeys(FIELDS, '') | {
            'DOCKET_NO': 'SYNTHETIC-001', 'LOGGED_AT': '2025-11-01T10:00:00',
            'CLOSED_AT': '2025-11-01T12:00:00', 'NATURE': 'NO SUPPLY',
            'SUBDIVISION': 'SYNTHETIC AREA', 'STATUS': 'CLOSED',
            'FEEDER': 'SYNTHETIC-F01', 'CONS_CAT': 'RES',
        }
        with source.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows([row, row, row | {'DOCKET_NO': 'SYNTHETIC-002'}])
        output = root / 'output'
        with self.subTest(month='2025-11'):

            def counts():
                con = connect(output)
                try:
                    return {
                        table: con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                        for table in ('source_rows', 'complaints', 'row_audit', 'run_log')
                    }
                finally:
                    con.close()

            load(source, output)
            first_counts = counts()
            first_snapshot = snapshot(output)
            self.assertEqual(first_counts['complaints'], 2)
            self.assertEqual(first_counts['run_log'], 1)

            load(source, output)
            second_counts = counts()
            print(f'\nFirst load:  {first_counts}', flush=True)
            print(f'Second load: {second_counts}', flush=True)
            self.assertEqual(first_counts, second_counts)
            self.assertEqual(first_snapshot, snapshot(output))
            print('PASS: repeat loading preserves row counts and docket content.', flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
