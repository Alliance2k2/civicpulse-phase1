"""Reproduce the private R4-R7 evidence independently of the shared warehouse.

Run: python -m civicpulse.quality_report --input-dir data/raw
"""
import argparse
import hashlib
import json
import platform
from pathlib import Path

from civicpulse.config import Policy
from civicpulse.loader import connect, load, monthly_files
from civicpulse.profiling import profile
from civicpulse.validation import REASONS, validate

QUERIES = {
    'reconciliation': '''SELECT month, rows_read, rows_loaded, rows_set_aside,
        rows_read=rows_loaded+rows_set_aside AS reconciled FROM run_log ORDER BY month''',
    'dispositions': '''SELECT month, disposition, count(*) AS rows
        FROM quality_audit GROUP BY ALL ORDER BY 1,2''',
    'classifications': '''SELECT month, classification, count(*) AS rows
        FROM quality_flags GROUP BY ALL ORDER BY 1,2''',
    'scope': '''SELECT month, scope_classification, count(*) AS rows
        FROM quality_audit GROUP BY ALL ORDER BY 1,2''',
    'reasons': '''SELECT month, reason_code, count(*) AS rows
        FROM rejects GROUP BY ALL ORDER BY 1,2''',
    'warnings': '''SELECT month, warning, count(*) AS rows FROM
        (SELECT month, unnest(string_split(warnings, '|')) AS warning FROM quality_flags)
        WHERE warning <> '' GROUP BY ALL ORDER BY 1,2''',
    'examples': '''SELECT month, reason_code, source_file, source_row FROM rejects
        QUALIFY row_number() OVER (PARTITION BY month, reason_code ORDER BY source_row) <= 2
        ORDER BY month, reason_code, source_row''',
    'eligible': '''SELECT source_month AS month, count(*) AS eligible,
        count(*) FILTER (WHERE subdivision='Unallocated') AS unallocated,
        count(*) FILTER (WHERE feeder IS NULL) AS missing_feeder,
        count(*) FILTER (WHERE consumer_category IS NULL) AS missing_consumer_category
        FROM validated_complaints GROUP BY 1 ORDER BY 1''',
}


def generate(root: Path, output: Path) -> dict:
    private_root = Path(__file__).resolve().parents[1] / 'data'
    if not output.resolve().is_relative_to(private_root.resolve()):
        raise ValueError('Client quality reports must be under the ignored data directory')
    output.mkdir(parents=True, exist_ok=True)
    paths = monthly_files(root)
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    profiling = profile(root, output)
    workspace = output/'evidence_database'
    for path in paths:
        load(path, workspace, quarantine_malformed=True)
    with connect(workspace) as con:
        result = validate(con, Policy())
        first = con.execute('SELECT * FROM quality_audit ORDER BY month,row_no').fetchall()
        validate(con, Policy())
        assert first == con.execute('SELECT * FROM quality_audit ORDER BY month,row_no').fetchall()
        tables = {}
        for name, query in QUERIES.items():
            frame = con.execute(query).df()
            frame.to_csv(output/f'{name}.csv', index=False)
            tables[name] = json.loads(frame.to_json(orient='records'))
        assert all(row['reconciled'] for row in tables['reconciliation'])
        assert result['source_rows'] == profiling['raw_rows']
        assert sum(r['rows'] for r in tables['classifications']) == result['source_rows']
    assert before == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    evidence = {'schema_version': '1.0', 'author': 'Irigenera Alliance',
        'responsibility': 'Proposed validation and quality checks; pending team confirmation',
        'python_version': platform.python_version(), 'policy': Policy().to_dict(),
        'raw_checksums': before, 'raw_unchanged': True, 'deterministic_validation': True,
        'validation': result, 'tables': tables,
        'source_code_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(__file__).parent.glob('*.py')},
        'scope': 'All discovered monthly exports, strict canonical policy; no client mappings approved'}
    (output/'evidence.json').write_text(json.dumps(evidence, indent=2)+'\n', encoding='utf-8')
    (output/'queries.sql').write_text('\n\n'.join('-- '+n+'\n'+q+';' for n,q in QUERIES.items())+'\n', encoding='utf-8')
    render(output, profiling, evidence)
    generated = ['profile.json', 'monthly_profile.csv', 'completeness.csv', 'evidence.json',
                 'queries.sql', 'data_quality_report.md', 'data_quality_report.pdf']
    generated += [name+'.csv' for name in QUERIES]
    artifacts = {name: hashlib.sha256((output/name).read_bytes()).hexdigest() for name in generated}
    (output/'artifact_checksums.json').write_text(json.dumps(artifacts, indent=2)+'\n', encoding='utf-8')
    return evidence


def render(output: Path, profiling: dict, evidence: dict):
    """Render fixed text and safe aggregates; never raw source values."""
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape
    styles = getSampleStyleSheet()
    styles['BodyText'].alignment = TA_LEFT
    story, md = [], []

    def text(content, heading=False):
        md.append(('## ' if heading else '')+content+'\n')
        story.append(Paragraph(escape(content), styles['Heading2' if heading else 'BodyText']))
        story.append(Spacer(1, 7))

    def table(headers, rows):
        md.extend(['| '+' | '.join(map(str,headers))+' |', '| '+' | '.join(['---']*len(headers))+' |'])
        md.extend('| '+' | '.join(map(str,row))+' |' for row in rows)
        md.append('')
        cells = [[Paragraph(escape(str(c)),styles['BodyText']) for c in row] for row in [headers]+rows]
        t=Table(cells, colWidths=[500/len(headers)]*len(headers), repeatRows=1, hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#E5EDF7')),
            ('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),0.25,colors.lightgrey),
            ('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.extend([t,Spacer(1,10)])

    text('CivicPulse: private data quality and validation report', True)
    text('Prepared by Irigenera Alliance. Proposed validation responsibility remains pending team confirmation. Provisional engineering evidence; client decisions and acceptance remain outstanding.')
    text('1. Dataset overview', True)
    text(f"{len(profiling['months'])} monthly files; {profiling['raw_rows']:,} source records. Source checksums are in evidence.json. Raw bytes were unchanged. Consumer names and contact values are never exported.")
    text('2. Validation methodology', True)
    text('Independent raw-file profiling precedes strict-policy validation in a separate evidence database. CSV structure, key identity, canonical values, timestamp parsing and ordering, status consistency and source month are checked. Conflicting keys are all quarantined; no winner is guessed. Profiling counts are raw-row counts; reasons overlap. Missing fields mean empty or whitespace-only in profiling. Blank subdivision remains Unallocated under the BRD.')
    text('3. Monthly record counts and ingestion reconciliation', True)
    table(['Month','Read','Loaded','Set aside','Reconciled'], [[r[k] for k in ['month','rows_read','rows_loaded','rows_set_aside','reconciled']] for r in evidence['tables']['reconciliation']])
    text('Loaded here means ingestion retention, not analytical eligibility. Rows excluded later by validation remain ingested and traceable. A failed file transaction is not an accepted monthly partition.')
    text('4. Data completeness', True)
    columns = ['LOGGED_AT','CLOSED_AT','SUBDIVISION','FEEDER','CONS_CAT']
    table(['Month']+columns,[[m['month']]+[m['missing'].get(c,0) for c in columns] for m in profiling['months']])
    text('Counts for every source column and month, with denominators, are in completeness.csv. Blank closure is expected for open dockets. Missing feeder limits event grouping; missing consumer classification prevents confident agricultural classification, without automatically invalidating an otherwise valid docket.')
    text('5. Duplicate analysis', True)
    table(['Metric','Count'], [[k,profiling[k]] for k in ['unique_docket_keys','exact_raw_duplicate_extra_rows','conflicting_analytical_keys','conflicting_analytical_rows','equivalent_docket_extra_rows']])
    text('Exact duplicates compare all columns in memory. Equivalent dockets compare eight analytical fields, ignoring channel and personal fields. These metrics overlap and must not be added together. Monthly conflicting-key rows include all occurrences of global conflicts.')
    text('6. Validation failures by reason', True)
    totals = {}
    for row in evidence['tables']['reasons']:
        totals[row['reason_code']] = totals.get(row['reason_code'],0)+row['rows']
    table(['Reason','Occurrences'],sorted(totals.items()))
    text('Monthly reason counts are in reasons.csv. examples.csv gives at most two filename/row references per reason per month; no docket identifier or raw payload is copied. Descriptions follow the versioned validation.REASONS catalogue. Reject IDs hash checksum, logical source row and reason.')
    text('7. Analytical eligibility', True)
    text(f"Strict-policy eligible dockets: {evidence['validation']['eligible']:,}. These are operational inputs, not proof that restoration or regulatory compliance is known.")
    totals = {}
    for row in evidence['tables']['classifications']:
        totals[row['classification']] = totals.get(row['classification'],0)+row['rows']
    table(['Primary classification','Source rows'],sorted(totals.items()))
    scope_totals = {}
    for row in evidence['tables']['scope']:
        scope_totals[row['scope_classification']] = scope_totals.get(row['scope_classification'],0)+row['rows']
    table(['Independent scope (including invalid/duplicate rows)','Source rows'],sorted(scope_totals.items()))
    text('Primary classifications partition the input. Scope, warnings and clarification flags remain separate and may overlap. TEST and billing/new connection are excluded from measures. Conflicts, duplicates and unresolved source-month discrepancies are also excluded. Missing subdivision alone is eligible as Unallocated. See eligible.csv and warnings.csv for monthly coverage.')
    text('8. August 2026 anomalies', True)
    august = next((m for m in profiling['months'] if m['month']=='2026-08'),None)
    if august:
        table(['Check','Value'], [[k,august.get(k,0)] for k in ['rows','logged_month_mismatch','invalid_logged_at','invalid_closed_at','closure_before_logging']])
        table(['Logging format','Rows'],sorted(august['timestamp_formats'].items()))
        table(['Logged-month offset from source month','Rows'],sorted(august['logged_month_offsets'].items()))
    text('Compare monthly_profile.csv and the daily distributions in profile.json. A format change or month mismatch does not establish a clock shift. No timestamp adjustment is applied. The client must explain the export and confirm any correction rule/version.')
    text('9. Outstanding client decisions', True)
    text('Approve category/subdivision spellings with a version and external approval reference; clarify August timestamps; define authoritative conflicting/reopened docket handling; confirm restoration meaning, mixed and agricultural classifications, missing-feeder handling, event window/restoration and planned-shutdown completeness. No approved registry was supplied. Proposed mappings remain separate and exploratory.')
    text('10. Recommendations', True)
    text('1. Review monthly reason counts and source references with the client and sign off explicit mappings and correction rules. 2. Assign ownership for August anomalies and conflicting keys; retain quarantine until decisions are recorded. 3. Provide downstream developers with strict eligible records, coverage warnings and source lineage, and review the opt-in malformed-row policy before operational use.')
    text('Reproduction and limitations', True)
    text('Run python -m civicpulse.quality_report --input-dir data/raw --output-dir data/validation_quality. Replay queries.sql against evidence_database/civicpulse.duckdb. All report outputs stay in ignored data/. Statistical checks are reproducible; physical clean-machine execution and client acceptance are not established here. Broken quoting or encoding fails the complete file because safe record boundaries cannot be established.')
    (output/'data_quality_report.md').write_text('\n'.join(md)+'\n',encoding='utf-8')
    SimpleDocTemplate(str(output/'data_quality_report.pdf'),title='CivicPulse Private Data Quality Report',author='Irigenera Alliance',leftMargin=42,rightMargin=42).build(story)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir',type=Path,default=Path('data/raw'))
    parser.add_argument('--output-dir',type=Path,default=Path('data/validation_quality'))
    args=parser.parse_args()
    try:
        result=generate(args.input_dir,args.output_dir)
    except Exception as error:
        print(f'Quality evidence failed ({type(error).__name__}); no raw exception payload printed.')
        return 1
    print(f"Private quality evidence complete: {result['validation']['source_rows']} rows checked; see ignored output directory.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
