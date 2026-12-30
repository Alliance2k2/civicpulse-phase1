"""PII-free ingestion; semantic business validation is a later pipeline step."""
import csv
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import duckdb
import pandas as pd
import pandera.pandas as pa

FIELDS = ['DOCKET_NO', 'LOGGED_AT', 'CLOSED_AT', 'NATURE', 'SUBDIVISION',
          'STATUS', 'FEEDER', 'CONS_CAT']
MONTHS = ['2025-11', '2025-12'] + [f'2026-{m:02}' for m in range(1, 11)]
SCHEMA = pa.DataFrameSchema({c: pa.Column(str) for c in FIELDS}, strict=True)


MONTHLY_NAME = re.compile(r'VUVL_dockets_(\d{4})_(\d{2})\.csv')


def source_month(path: Path) -> str:
    """Read a valid calendar month from a monthly export filename."""
    match = MONTHLY_NAME.fullmatch(path.name)
    if not match:
        raise ValueError('Expected monthly filename VUVL_dockets_YYYY_MM.csv')
    year, month = map(int, match.groups())
    if not 1 <= year <= 9999 or not 1 <= month <= 12:
        raise ValueError('Invalid calendar month in source filename')
    return f'{year:04}-{month:02}'


def monthly_files(root: Path) -> list[Path]:
    """Discover docket exports, excluding targets and unrelated reference files."""
    if not root.is_dir():
        raise FileNotFoundError('Monthly input directory does not exist')
    files = sorted(p for p in root.iterdir() if p.is_file() and MONTHLY_NAME.fullmatch(p.name))
    for path in files:
        source_month(path)
    if not files:
        raise ValueError('No monthly docket CSV files found')
    return files


class SourceVersionError(ValueError):
    """A changed monthly export requires an explicit, auditable approval."""


def connect(output):
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(output / 'civicpulse.duckdb'))
    con.execute('CREATE TABLE IF NOT EXISTS source_rows (month VARCHAR, row_no BIGINT, '
                + ', '.join(f'{c} VARCHAR' for c in FIELDS) + ', PRIMARY KEY(month, row_no))')
    con.execute('CREATE TABLE IF NOT EXISTS run_log (month VARCHAR PRIMARY KEY, file VARCHAR, '
                'sha256 VARCHAR, rows_read BIGINT, rows_loaded BIGINT, rows_set_aside BIGINT, '
                'seconds DOUBLE)')
    con.execute('''CREATE TABLE IF NOT EXISTS structural_rejects (
        month VARCHAR, row_no BIGINT, start_line BIGINT, end_line BIGINT,
        reason VARCHAR, PRIMARY KEY(month, row_no))''')
    con.execute('''CREATE TABLE IF NOT EXISTS load_attempts (
        run_id VARCHAR PRIMARY KEY, started_at TIMESTAMPTZ, finished_at TIMESTAMPTZ,
        month VARCHAR, file VARCHAR, sha256 VARCHAR, status VARCHAR,
        rows_read BIGINT, rows_loaded BIGINT, rows_set_aside BIGINT,
        seconds DOUBLE, error_code VARCHAR, approval_reference VARCHAR)''')
    con.execute('''CREATE TABLE IF NOT EXISTS source_versions (
        month VARCHAR, sha256 VARCHAR, replaced_sha256 VARCHAR,
        approval_reference VARCHAR, run_id VARCHAR, accepted_at TIMESTAMPTZ,
        PRIMARY KEY (month, sha256))''')
    # Legacy summaries establish known current bytes, not invented approval history.
    con.execute('''INSERT INTO source_versions
        SELECT month, sha256, NULL, NULL, NULL, NULL FROM run_log
        ON CONFLICT DO NOTHING''')
    return con


def rebuild(con):
    # Channel is not identity: the same complaint in two modes is one docket.
    # Conflicting analytical fields quarantine the whole key; no guessed winner.
    cols = ', '.join(FIELDS)
    con.execute(f'CREATE OR REPLACE TEMP TABLE variants AS SELECT DISTINCT {cols} '
                "FROM source_rows WHERE trim(DOCKET_NO) <> '' AND (month,row_no) NOT IN "
                "(SELECT month,row_no FROM structural_rejects)")
    con.execute('CREATE OR REPLACE TABLE conflicts AS SELECT DOCKET_NO FROM variants '
                'GROUP BY DOCKET_NO HAVING count(*) > 1')
    con.execute('CREATE TABLE IF NOT EXISTS complaints ('
                + ', '.join(f'{c} VARCHAR' for c in FIELDS) + ', PRIMARY KEY(DOCKET_NO))')
    con.execute('DELETE FROM complaints')
    con.execute('INSERT INTO complaints SELECT * FROM variants '
                'WHERE DOCKET_NO NOT IN (SELECT DOCKET_NO FROM conflicts)')
    con.execute('''CREATE OR REPLACE TABLE row_audit AS
        SELECT month, row_no, DOCKET_NO,
          CASE WHEN (month,row_no) IN (SELECT month,row_no FROM structural_rejects)
                    THEN 'MALFORMED_CSV_ROW'
               WHEN trim(DOCKET_NO) = '' THEN 'MISSING_KEY'
               WHEN DOCKET_NO IN (SELECT DOCKET_NO FROM conflicts) THEN 'CONFLICTING_DUPLICATE'
               WHEN row_number() OVER (PARTITION BY DOCKET_NO ORDER BY month, row_no) > 1
                    THEN 'DUPLICATE_DOCKET'
               ELSE 'LOADED' END AS reason
        FROM source_rows''')
    con.execute('''UPDATE run_log SET
        rows_loaded = (SELECT count(*) FROM row_audit a
                       WHERE a.month = run_log.month AND reason = 'LOADED'),
        rows_set_aside = (SELECT count(*) FROM row_audit a
                         WHERE a.month = run_log.month AND reason <> 'LOADED')''')


def export(con, output):
    for table in ['complaints', 'row_audit', 'run_log', 'load_attempts', 'source_versions']:
        target = str((output / f'{table}.parquet').resolve()).replace("'", "''")
        con.execute(f"COPY (SELECT * FROM {table} ORDER BY 1, 2) TO '{target}' (FORMAT PARQUET)")
    con.execute('SELECT * FROM run_log ORDER BY month').df().to_csv(output / 'run_log.csv', index=False)
    con.execute('SELECT * FROM load_attempts ORDER BY started_at, run_id').df().to_csv(
        output / 'load_attempts.csv', index=False)


def load(path: Path, output: Path, *, expected_sha256: str | None = None,
         approval_reference: str | None = None, quarantine_malformed: bool = False) -> str:
    """Load one source version; return its attempt ID.

    Changed files require the current checksum and an approval reference. This
    is an operator gate, not a claim that the client has approved reconciliation.
    Previously superseded versions cannot be replayed over current data.
    """
    start = time.perf_counter()
    con = connect(output)
    run_id = uuid4().hex
    month = None
    committed = False
    rows_seen = 0
    con.execute('INSERT INTO load_attempts (run_id, started_at, status) VALUES (?, ?, ?)',
                [run_id, datetime.now(timezone.utc), 'STARTED'])

    def finish(status: str, error_code: str | None = None) -> None:
        counts = con.execute('SELECT rows_read, rows_loaded, rows_set_aside FROM run_log '
                             'WHERE month=?', [month]).fetchone()
        if status not in ('LOADED', 'UNCHANGED', 'EXPORT_FAILED'):
            # Failed loads committed no input rows; never copy a previous version's counts.
            counts = (rows_seen, 0, rows_seen)
        con.execute('''UPDATE load_attempts SET finished_at=?, status=?, rows_read=?,
            rows_loaded=?, rows_set_aside=?, seconds=?, error_code=? WHERE run_id=?''',
            [datetime.now(timezone.utc), status, *(counts or (0, 0, 0)),
             time.perf_counter() - start, error_code, run_id])

    try:
        month = source_month(path)
        # Approval IDs are references, never free-text descriptions or raw payloads.
        if approval_reference is not None and not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', approval_reference):
            raise ValueError('Approval reference must be an opaque ID of 1-80 letters, digits, _ or -')
        con.execute('UPDATE load_attempts SET month=?, file=?, approval_reference=? WHERE run_id=?',
                    [month, path.name, approval_reference, run_id])
        # Parse exactly the bytes that were hashed; avoid a changed-file race.
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        con.execute('UPDATE load_attempts SET sha256=? WHERE run_id=?', [digest, run_id])
        prior = con.execute('SELECT sha256 FROM run_log WHERE month=?', [month]).fetchall()
        if prior and prior[0][0] == digest:
            committed = True
            finish('UNCHANGED')
            export(con, output)
            return run_id
        if prior:
            known = con.execute('SELECT 1 FROM source_versions WHERE month=? AND sha256=?',
                                [month, digest]).fetchone()
            if known:
                raise SourceVersionError('Superseded source version cannot replace current data')
            if expected_sha256 != prior[0][0] or not approval_reference:
                raise SourceVersionError('Changed month requires its current SHA-256 and approval reference')
        from civicpulse.csv_records import read_records
        _, parsed = read_records(payload, quarantine_malformed)
        rows_seen = len(parsed)
        rows = [{c: row[c] for c in FIELDS} for _, _, _, row, _ in parsed]
        frame = SCHEMA.validate(pd.DataFrame(rows, columns=FIELDS, dtype=str))
        frame.insert(0, 'row_no', range(1, len(frame) + 1))
        frame.insert(0, 'month', month)
        con.register('incoming', frame)
        con.execute('BEGIN')
        try:
            current = con.execute('SELECT sha256 FROM run_log WHERE month=?', [month]).fetchall()
            if current != prior:
                raise SourceVersionError('Current source changed during loading; review and retry')
            con.execute('DELETE FROM source_rows WHERE month=?', [month])
            con.execute('DELETE FROM structural_rejects WHERE month=?', [month])
            structural = [(month, n, start_line, end_line, 'MALFORMED_CSV_ROW')
                          for n, start_line, end_line, _, bad in parsed if bad]
            if structural:
                con.executemany('INSERT INTO structural_rejects VALUES (?, ?, ?, ?, ?)', structural)
            con.execute('INSERT INTO source_rows SELECT * FROM incoming')
            con.execute('DELETE FROM run_log WHERE month=?', [month])
            con.execute('INSERT INTO run_log VALUES (?, ?, ?, ?, 0, 0, ?)',
                        [month, path.name, digest, len(rows), time.perf_counter() - start])
            if prior:
                # Register legacy versions too, so old pre-migration files cannot overwrite corrections.
                con.execute('INSERT INTO source_versions VALUES (?, ?, NULL, NULL, NULL, ?) '
                            'ON CONFLICT DO NOTHING', [month, prior[0][0], datetime.now(timezone.utc)])
            con.execute('INSERT INTO source_versions VALUES (?, ?, ?, ?, ?, ?)',
                        [month, digest, prior[0][0] if prior else None,
                         approval_reference, run_id, datetime.now(timezone.utc)])
            rebuild(con)
            con.execute('UPDATE run_log SET seconds=? WHERE month=?',
                        [time.perf_counter() - start, month])
            finish('LOADED')
            con.execute('COMMIT')
            committed = True
        except BaseException:
            con.execute('ROLLBACK')
            raise
        export(con, output)
        return run_id
    except BaseException as error:
        # Exception text can contain source values; only fixed codes reach the audit.
        from civicpulse.csv_records import CSVStructureError
        rows_seen = getattr(error, 'records_seen', rows_seen)
        code = ('SOURCE_VERSION_REJECTED' if isinstance(error, SourceVersionError)
                else 'CSV_STRUCTURE_FAILED' if isinstance(error, (CSVStructureError, csv.Error))
                else 'CSV_ENCODING_FAILED' if isinstance(error, UnicodeError)
                else 'INTERRUPTED' if isinstance(error, KeyboardInterrupt)
                else 'INPUT_NOT_FOUND' if isinstance(error, FileNotFoundError)
                else 'LOAD_FAILED')
        finish('EXPORT_FAILED' if committed else 'FAILED', code)
        raise
    finally:
        con.close()


def snapshot(output):
    con = connect(output)
    try:
        rows = con.execute('SELECT * FROM complaints ORDER BY DOCKET_NO').fetchall()
        return {'dockets': len(rows), 'content_sha256': hashlib.sha256(
            json.dumps(rows).encode()).hexdigest(),
            'months': con.execute('SELECT month, rows_read, rows_loaded, rows_set_aside '
                                  'FROM run_log ORDER BY month').fetchall(),
            'duplicate_keys': con.execute('SELECT DOCKET_NO FROM complaints GROUP BY DOCKET_NO '
                                          'HAVING count(*) > 1').fetchall(),
            'reasons': con.execute('SELECT reason, count(*) FROM row_audit GROUP BY reason '
                                   'ORDER BY reason').fetchall()}
    finally:
        con.close()


def verify(root, output):
    from uuid import uuid4
    # This acceptance check deliberately covers the supplied baseline, even when
    # new months have been added to dynamic discovery.
    files = [root / f'VUVL_dockets_{m.replace("-", "_")}.csv' for m in MONTHS]
    tmp = output / 'checks' / uuid4().hex
    tmp.mkdir(parents=True)
    forward, reverse = Path(tmp) / 'forward', Path(tmp) / 'reverse'
    for path in files[:2]:
        load(path, forward)
    assert len(snapshot(forward)['months']) == 2
    for path in files[2:]:
        load(path, forward)
    for path in reversed(files):
        load(path, reverse)
    expected = snapshot(forward)
    assert expected == snapshot(reverse), 'Order changes final data'
    import random
    shuffled = files.copy()
    random.Random(2026).shuffle(shuffled)
    randomized = Path(tmp) / 'randomized'
    for path in shuffled:
        load(path, randomized)
    assert snapshot(randomized) == expected, 'Random order changes final data'
    for path in files:
        load(path, forward)
    assert snapshot(forward) == expected, 'Repeat load changes data'
    assert len(expected['months']) == 12
    assert sum(m[1] for m in expected['months']) == 36518
    assert all(m[1] == m[2] + m[3] for m in expected['months'])
    assert not expected['duplicate_keys']
    for path in files:
        load(path, output)
    assert snapshot(output) == expected
    report = {'passed': True, 'forward_reverse_identical': True,
              'random_order_identical': True,
              'repeat_load_identical': True, **expected}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
