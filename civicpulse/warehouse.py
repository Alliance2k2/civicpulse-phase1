"""Transactional analytical build from privacy-safe ingestion tables."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd

from civicpulse.config import Policy
from civicpulse.events import build_events
from civicpulse.loader import connect
from civicpulse.standards import shutdowns, targets
from civicpulse.validation import SUBDIVISIONS, validate

SQL_DIR = Path(__file__).resolve().parents[1] / 'sql'


def build(output: Path, targets_path: Path, policy: Policy | None = None,
          shutdowns_path: Path | None = None) -> dict:
    policy = policy or Policy()
    if set(policy.area_mapping) - set(SUBDIVISIONS):
        raise ValueError('Policy includes unknown subdivisions')
    target_frame = targets(targets_path)
    shutdown_frame = shutdowns(shutdowns_path)
    if policy.shutdowns_complete and shutdowns_path is None:
        raise ValueError('A complete shutdown declaration requires an explicit source file')
    con = connect(output)
    report = {'build_id': uuid4().hex, 'built_at': datetime.now(timezone.utc).isoformat(),
              'policy': policy.to_dict(), 'shutdown_source_present': shutdowns_path is not None,
              'compliance_ready': policy.compliance_ready}
    try:
        if not con.execute('SELECT count(*) FROM run_log').fetchone()[0]:
            raise ValueError('Load at least one monthly source before building analytics')
        if policy.demonstration:
            from civicpulse.demo import assert_generated_inputs
            assert_generated_inputs(con)
        con.execute('BEGIN')
        try:
            report['validation'] = validate(con, policy)
            con.execute('ALTER TABLE rejects ADD COLUMN build_id VARCHAR')
            con.execute('ALTER TABLE rejects ADD COLUMN rejected_at TIMESTAMPTZ')
            con.execute('UPDATE rejects SET build_id=?, rejected_at=?',
                        [report['build_id'], datetime.now(timezone.utc)])
            con.execute('''CREATE OR REPLACE TABLE source_record_audit AS
                SELECT l.file AS source_file, l.sha256 AS source_sha256, a.*,
                    q.disposition AS analytical_disposition, q.scope_classification,
                    q.reasons AS validation_reasons, q.provisional
                FROM row_audit a JOIN run_log l USING(month)
                JOIN quality_audit q USING(month, row_no)''')
            con.register('_targets', target_frame)
            con.register('_shutdowns', shutdown_frame)
            con.execute('''CREATE OR REPLACE TABLE planned_shutdowns AS SELECT feeder::VARCHAR AS feeder,
                start_at::TIMESTAMP AS start_at, end_at::TIMESTAMP AS end_at FROM _shutdowns''')
            subdivisions = pd.DataFrame([(s, policy.area_mapping.get(s, 'UNKNOWN'))
                                        for s in (*SUBDIVISIONS, 'Unallocated')], columns=['subdivision', 'area'])
            con.register('_subdivisions', subdivisions)
            con.execute('''CREATE OR REPLACE TABLE analysis_settings
                (compliance_ready BOOLEAN, agricultural_area VARCHAR)''')
            con.execute('INSERT INTO analysis_settings VALUES (?, ?)',
                        [policy.compliance_ready, policy.agricultural_area or 'UNKNOWN'])
            for filename in ('02_dimensions.sql', '01_schema.sql', '03_fact_complaints.sql', '04_daily_complaints.sql'):
                con.execute((SQL_DIR / filename).read_text(encoding='utf-8'))
            report['events'] = build_events(con, policy)
            report['source_versions'] = con.execute('SELECT month, sha256 FROM run_log ORDER BY month').fetchall()
            con.execute('CREATE OR REPLACE TABLE build_metadata (report_json VARCHAR)')
            con.execute('INSERT INTO build_metadata VALUES (?)', [json.dumps(report)])
            con.execute('COMMIT')
        except BaseException:
            con.execute('ROLLBACK')
            raise
        processed = output / 'processed'
        processed.mkdir(parents=True, exist_ok=True)
        tables = ['dim_category', 'dim_subdivision', 'dim_calendar', 'dim_targets', 'fact_complaints',
                  'daily_complaints', 'fact_feeder_events', 'docket_events', 'quality_audit',
                  'rejects', 'transformations', 'data_quality_summary', 'planned_shutdowns', 'source_record_audit']
        for table in tables:
            destination = str((processed / f'{table}.parquet').resolve()).replace("'", "''")
            con.execute(f"COPY (SELECT * FROM {table} ORDER BY 1) TO '{destination}' (FORMAT PARQUET)")
        (output / 'build_report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        return report
    finally:
        con.close()
