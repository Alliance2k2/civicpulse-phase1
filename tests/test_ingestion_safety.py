"""Synthetic regression checks for discovery, source versions and load attempts."""
import csv
import hashlib
import random
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from civicpulse.loader import FIELDS, SourceVersionError, connect, load, monthly_files, snapshot


class IngestionSafetyTests(unittest.TestCase):
    def setUp(self):
        self.root = Path('data/tests') / uuid4().hex
        self.root.mkdir(parents=True)
        self.output = self.root / 'output'

    def source(self, month='2025_11', key='SYNTHETIC-1', nature='NO SUPPLY'):
        path = self.root / f'VUVL_dockets_{month}.csv'
        row = dict.fromkeys(FIELDS, '') | {'DOCKET_NO': key, 'NATURE': nature}
        with path.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerow(row)
        return path

    def query(self, sql):
        con = connect(self.output)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def test_discovery_includes_new_month_and_excludes_references(self):
        november = self.source('2026_11')
        december = self.source('2026_12')
        (self.root / 'VUVL_dockets_targets.csv').write_text('reference')
        (self.root / 'unrelated.csv').write_text('reference')
        self.assertEqual(monthly_files(self.root), [november, december])

    def test_missing_empty_and_invalid_month_inputs_fail(self):
        with self.assertRaises(FileNotFoundError):
            monthly_files(self.root / 'missing')
        with self.assertRaises(ValueError):
            monthly_files(self.root)
        invalid = self.source('2026_13')
        with self.assertRaises(ValueError):
            monthly_files(self.root)
        with self.assertRaises(ValueError):
            load(invalid, self.output)
        self.assertEqual(self.query('SELECT status, file FROM load_attempts'), [('FAILED', None)])

    def test_repeat_has_new_attempt_but_identical_analytical_snapshot(self):
        path = self.source()
        first_id = load(path, self.output)
        before = snapshot(self.output)
        second_id = load(path, self.output)
        self.assertNotEqual(first_id, second_id)
        self.assertEqual(before, snapshot(self.output))
        self.assertEqual(self.query('SELECT status FROM load_attempts ORDER BY started_at'),
                         [('LOADED',), ('UNCHANGED',)])
        self.assertEqual(self.query('SELECT count(*) FROM load_attempts '
                                    'WHERE rows_read <> rows_loaded + rows_set_aside'), [(0,)])

    def test_legacy_summary_migration_preserves_unknown_approval_history(self):
        con = connect(self.output)
        con.execute("INSERT INTO run_log VALUES ('2025-11', 'VUVL_dockets_2025_11.csv', ?, 0, 0, 0, 0)", ['0' * 64])
        con.close()
        self.assertEqual(self.query('SELECT approval_reference, run_id, accepted_at FROM source_versions'),
                         [(None, None, None)])

    def test_changed_month_needs_approval_and_old_version_cannot_replay(self):
        path = self.source()
        original = path.read_bytes()
        old_hash = hashlib.sha256(original).hexdigest()
        load(path, self.output)
        self.source(nature='VOLTAGE')
        with self.assertRaises(SourceVersionError):
            load(path, self.output)
        with self.assertRaises(SourceVersionError):
            load(path, self.output, expected_sha256='wrong', approval_reference='SYNTHETIC-1')
        load(path, self.output, expected_sha256=old_hash, approval_reference='SYNTHETIC-1')
        corrected = snapshot(self.output)
        self.assertEqual(self.query('SELECT NATURE FROM complaints'), [('VOLTAGE',)])
        new_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        path.write_bytes(original)
        with self.assertRaises(SourceVersionError):
            load(path, self.output, expected_sha256=new_hash, approval_reference='SYNTHETIC-2')
        self.assertEqual(snapshot(self.output), corrected)
        self.assertEqual(self.query('SELECT count(*) FROM source_versions'), [(2,)])

    def test_transaction_failure_keeps_previous_content_and_records_failure(self):
        path = self.source()
        old_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        load(path, self.output)
        before = snapshot(self.output)
        self.source(nature='VOLTAGE')
        with patch('civicpulse.loader.rebuild', side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):
                load(path, self.output, expected_sha256=old_hash, approval_reference='SYNTHETIC-1')
        self.assertEqual(before, snapshot(self.output))
        self.assertEqual(self.query('SELECT status, error_code FROM load_attempts ORDER BY started_at')[-1],
                         ('FAILED', 'LOAD_FAILED'))
        self.assertEqual(self.query('SELECT count(*) FROM source_versions'), [(1,)])

    def test_export_failure_is_recoverable_by_identical_reload(self):
        path = self.source()
        with patch('civicpulse.loader.export', side_effect=OSError('synthetic export failure')):
            with self.assertRaises(OSError):
                load(path, self.output)
        self.assertEqual(self.query('SELECT status FROM load_attempts'), [('EXPORT_FAILED',)])
        before = snapshot(self.output)
        load(path, self.output)
        self.assertEqual(snapshot(self.output), before)
        self.assertTrue((self.output / 'complaints.parquet').exists())
        self.assertEqual(self.query('SELECT count(*) FROM load_attempts'), [(2,)])

    def test_random_order_and_repeat_all_preserve_conflicts_and_duplicates(self):
        files = [self.source('2025_11'), self.source('2025_12'),
                 self.source('2026_01', key='SYNTHETIC-2'),
                 self.source('2026_02', nature='VOLTAGE')]
        for path in files:
            load(path, self.output)
        expected = snapshot(self.output)
        random.Random(19).shuffle(files)
        alternate = self.root / 'randomized'
        for path in files:
            load(path, alternate)
        self.assertEqual(snapshot(alternate), expected)
        for path in files:
            load(path, alternate)
        self.assertEqual(snapshot(alternate), expected)
        self.assertFalse(expected['duplicate_keys'])

    def test_pii_columns_and_exception_text_never_reach_derived_tables(self):
        path = self.source()
        with path.open('w', encoding='utf-8', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS + ['CONSUMER_NAME', 'CONTACT'])
            writer.writeheader()
            writer.writerow(dict.fromkeys(FIELDS, '') | {
                'DOCKET_NO': 'SYNTHETIC-1', 'CONSUMER_NAME': 'SYNTHETIC-PRIVATE-NAME',
                'CONTACT': 'SYNTHETIC-PRIVATE-PHONE'})
        load(path, self.output)
        con = connect(self.output)
        try:
            tables = [r[0] for r in con.execute('SHOW TABLES').fetchall()]
            for table in tables:
                columns = [r[0] for r in con.execute(f'DESCRIBE {table}').fetchall()]
                self.assertNotIn('CONSUMER_NAME', columns)
                self.assertNotIn('CONTACT', columns)
                self.assertNotIn('SYNTHETIC-PRIVATE-', str(con.execute(f'SELECT * FROM {table}').fetchall()))
        finally:
            con.close()
