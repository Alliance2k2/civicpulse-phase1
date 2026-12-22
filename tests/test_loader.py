import csv
import hashlib
import unittest
from pathlib import Path
from uuid import uuid4
from civicpulse.loader import FIELDS, connect, load, snapshot


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path('data/tests') / uuid4().hex
        self.root.mkdir(parents=True)
        self.output = self.root / 'output'
        self.path = self.root / 'VUVL_dockets_2025_11.csv'

    def write(self, rows):
        with self.path.open('w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    def row(self, key='A', nature='NO SUPPLY'):
        return dict.fromkeys(FIELDS, '') | {'DOCKET_NO': key, 'NATURE': nature}

    def test_repeat_and_corrected_month_replaces_previous(self):
        self.write([self.row(), self.row()])
        load(self.path, self.output)
        before = snapshot(self.output)
        load(self.path, self.output)
        self.assertEqual(before, snapshot(self.output))
        self.assertEqual(before['dockets'], 1)
        self.write([self.row('B', 'VOLTAGE')])
        con = connect(self.output)
        previous = con.execute('SELECT sha256 FROM run_log').fetchone()[0]
        con.close()
        load(self.path, self.output, expected_sha256=previous, approval_reference='SYNTHETIC-APPROVAL')
        con = connect(self.output)
        self.assertEqual(con.execute('SELECT DOCKET_NO FROM complaints').fetchall(), [('B',)])
        con.close()
        self.assertEqual(len(snapshot(self.output)['months']), 1)

    def test_conflict_and_missing_key_are_accounted_for(self):
        self.write([self.row(), self.row(nature='VOLTAGE'), self.row('')])
        load(self.path, self.output)
        result = snapshot(self.output)
        self.assertEqual(result['dockets'], 0)
        self.assertEqual(dict(result['reasons']), {'CONFLICTING_DUPLICATE': 2, 'MISSING_KEY': 1})
        self.assertEqual(result['months'][0][1:], (3, 0, 3))

    def test_malformed_replacement_preserves_previous_month(self):
        self.write([self.row()])
        load(self.path, self.output)
        before = snapshot(self.output)
        previous = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.path.write_text('DOCKET_NO\nB\n')
        with self.assertRaises(ValueError):
            load(self.path, self.output, expected_sha256=previous, approval_reference='SYNTHETIC-APPROVAL')
        self.assertEqual(before, snapshot(self.output))


if __name__ == '__main__':
    unittest.main()
