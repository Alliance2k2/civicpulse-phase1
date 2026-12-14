"""PII-free ingestion; semantic business validation is a later pipeline step."""
import csv
import hashlib
import json
import re
import time
from pathlib import Path
import duckdb
import pandas as pd
import pandera.pandas as pa

FIELDS = ['DOCKET_NO', 'LOGGED_AT', 'CLOSED_AT', 'NATURE', 'SUBDIVISION',
          'STATUS', 'FEEDER', 'CONS_CAT']
MONTHS = ['2025-11', '2025-12'] + [f'2026-{m:02}' for m in range(1, 11)]
SCHEMA = pa.DataFrameSchema({c: pa.Column(str) for c in FIELDS}, strict=True)


def monthly_files(root):
    return [root / f'VUVL_dockets_{m.replace("-", "_")}.csv' for m in MONTHS]


def connect(output):
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(output / 'civicpulse.duckdb'))
    con.execute('CREATE TABLE IF NOT EXISTS source_rows (month VARCHAR, row_no BIGINT, '
                + ', '.join(f'{c} VARCHAR' for c in FIELDS) + ', PRIMARY KEY(month, row_no))')
    con.execute('CREATE TABLE IF NOT EXISTS run_log (month VARCHAR PRIMARY KEY, file VARCHAR, '
                'sha256 VARCHAR, rows_read BIGINT, rows_loaded BIGINT, rows_set_aside BIGINT, '
                'seconds DOUBLE)')
    return con


def rebuild(con):
    # Channel is not identity: the same complaint in two modes is one docket.
    # Conflicting analytical fields quarantine the whole key; no guessed winner.
    cols = ', '.join(FIELDS)
    con.execute(f'CREATE OR REPLACE TEMP TABLE variants AS SELECT DISTINCT {cols} '
                "FROM source_rows WHERE trim(DOCKET_NO) <> ''")
    con.execute('CREATE OR REPLACE TABLE conflicts AS SELECT DOCKET_NO FROM variants '
                'GROUP BY DOCKET_NO HAVING count(*) > 1')
    con.execute('CREATE TABLE IF NOT EXISTS complaints ('
                + ', '.join(f'{c} VARCHAR' for c in FIELDS) + ', PRIMARY KEY(DOCKET_NO))')
    con.execute('DELETE FROM complaints')
    con.execute('INSERT INTO complaints SELECT * FROM variants '
                'WHERE DOCKET_NO NOT IN (SELECT DOCKET_NO FROM conflicts)')
    con.execute('''CREATE OR REPLACE TABLE row_audit AS
        SELECT month, row_no, DOCKET_NO,
          CASE WHEN trim(DOCKET_NO) = '' THEN 'MISSING_KEY'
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
    for table in ['complaints', 'row_audit', 'run_log']:
        target = str((output / f'{table}.parquet').resolve()).replace("'", "''")
        con.execute(f"COPY (SELECT * FROM {table} ORDER BY 1, 2) TO '{target}' (FORMAT PARQUET)")
    con.execute('SELECT * FROM run_log ORDER BY month').df().to_csv(output / 'run_log.csv', index=False)


def load(path, output):
    start = time.perf_counter()
    match = re.fullmatch(r'VUVL_dockets_(\d{4})_(\d{2})\.csv', path.name)
    if not match:
        raise ValueError('Expected monthly filename VUVL_dockets_YYYY_MM.csv')
    month = '-'.join(match.groups())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    con = connect(output)
    try:
        prior = con.execute('SELECT sha256 FROM run_log WHERE month=?', [month]).fetchall()
        if prior and prior[0][0] == digest:
            return
        with path.open(encoding='utf-8-sig', newline='') as source:
            reader = csv.DictReader(source)
            if not set(FIELDS).issubset(reader.fieldnames or []):
                raise ValueError('Missing required columns')
            rows = []
            for row in reader:
                if None in row or any(row.get(c) is None for c in FIELDS):
                    raise ValueError('Malformed CSV row; month not replaced')
                rows.append({c: row[c] for c in FIELDS})
        frame = SCHEMA.validate(pd.DataFrame(rows, columns=FIELDS))
        frame.insert(0, 'row_no', range(1, len(frame) + 1))
        frame.insert(0, 'month', month)
        con.register('incoming', frame)
        con.execute('BEGIN')
        try:
            con.execute('DELETE FROM source_rows WHERE month=?', [month])
            con.execute('INSERT INTO source_rows SELECT * FROM incoming')
            con.execute('DELETE FROM run_log WHERE month=?', [month])
            con.execute('INSERT INTO run_log VALUES (?, ?, ?, ?, 0, 0, ?)',
                        [month, path.name, digest, len(rows), time.perf_counter() - start])
            rebuild(con)
            con.execute('UPDATE run_log SET seconds=? WHERE month=?',
                        [time.perf_counter() - start, month])
            con.execute('COMMIT')
        except Exception:
            con.execute('ROLLBACK')
            raise
        export(con, output)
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
    files = monthly_files(root)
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
              'repeat_load_identical': True, **expected}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
