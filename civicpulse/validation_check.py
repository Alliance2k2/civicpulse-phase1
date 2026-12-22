"""Revalidate safely in memory without replacing a published warehouse."""
import json
from pathlib import Path

import duckdb

from civicpulse.config import Policy
from civicpulse.validation import validate


def check(output: Path, policy: Policy) -> dict:
    database = output/'civicpulse.duckdb'
    with duckdb.connect(str(database),read_only=True) as source:
        with duckdb.connect() as isolated:
            for table in ('source_rows','row_audit','run_log'):
                frame = source.execute(f'SELECT * FROM {table}').df()
                isolated.register('_input',frame)
                isolated.execute(f'CREATE TABLE {table} AS SELECT * FROM _input')
                isolated.unregister('_input')
            if not isolated.execute('SELECT count(*) FROM run_log').fetchone()[0]:
                raise ValueError('Load at least one monthly file before validation')
            result = validate(isolated,policy)
            result['classifications'] = isolated.execute(
                'SELECT classification, count(*) FROM quality_flags GROUP BY 1 ORDER BY 1').fetchall()
            result['reconciliation'] = isolated.execute('''SELECT month, rows_read,
                rows_loaded, rows_set_aside, rows_read=rows_loaded+rows_set_aside AS reconciled
                FROM run_log ORDER BY month''').fetchall()
    result['scope'] = 'In-memory validation; existing facts, quality tables and build metadata are unchanged'
    result['has_exclusions'] = result['eligible'] != result['source_rows']
    (output/'validation_report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
