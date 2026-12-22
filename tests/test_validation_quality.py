"""Independent synthetic acceptance checks for the R4-R7 contribution."""
import csv
import hashlib
import json
from unittest.mock import patch

import pytest

from civicpulse.config import Policy
from civicpulse.csv_records import read_records
from civicpulse.loader import FIELDS, connect, load, snapshot
from civicpulse.profiling import profile
from civicpulse.quality_report import generate
from civicpulse.validation import parse_timestamp, validate
from civicpulse.validation_check import check
from conftest import docket


@pytest.mark.parametrize('value', ['', '   ', '\t'])
def test_empty_or_whitespace_timestamp_is_missing_without_guessing_a_date(value):
    assert parse_timestamp(value) is None


def registry(status='proposed', /, **changes):
    return {'version':'synthetic-v1', 'status':status,
            'approval_reference':'SYNTHETIC-APPROVAL' if status=='approved' else None,
            'category':{'No Supply':'NO SUPPLY'},
            'subdivision':{'Hingna':'HINGNA'}} | changes


@pytest.mark.parametrize('status,opt_in,eligible,provisional', [
    ('proposed',False,0,None), ('proposed',True,1,True),
    ('approved',False,1,False),
])
def test_versioned_mappings_preserve_raw_and_separate_approval(workspace,status,opt_in,eligible,provisional):
    workspace.ingest([docket(category='No Supply',subdivision='Hingna')])
    policy=Policy(validation_mappings=registry(status),provisional_aliases=opt_in)
    workspace.build(policy)
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == eligible
        assert con.execute('SELECT NATURE,SUBDIVISION FROM source_rows').fetchone() == ('No Supply','Hingna')
        assert con.execute('SELECT version,status FROM validation_mapping_audit').fetchone() == ('synthetic-v1',status)
        if eligible:
            assert con.execute('SELECT provisional FROM fact_complaints').fetchone() == (provisional,)
            transformations=con.execute('SELECT rule,provisional FROM transformations').fetchall()
            assert len(transformations)==2
            assert all('synthetic-v1' in r[0] and r[1]==provisional for r in transformations)


@pytest.mark.parametrize('change', [
    {'approval_reference':None}, {'category':{'NO SUPPLY':'METER'}},
    {'subdivision':{'Hingna':'Invented'}}, {'version':'unsafe version'},
    {'status':'implicitly-approved'}, {'category':[]},
])
def test_approved_registry_rejects_missing_reference_or_invalid_rules(change):
    with pytest.raises(ValueError):
        Policy(validation_mappings=registry('approved',**change))


def malformed_source(workspace):
    path=workspace.source([docket()])
    with path.open('a',encoding='utf-8',newline='') as handle:
        handle.write('SYNTHETIC-PRIVATE-NAME,SYNTHETIC-PRIVATE-PHONE\n')
        csv.writer(handle).writerow(list(docket('VU2').values()))
    return path


def test_width_failure_quarantine_is_opt_in_private_traceable_and_repeat_safe(workspace):
    path=malformed_source(workspace)
    original=path.read_bytes()
    with pytest.raises(ValueError):
        load(path,workspace.output)
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM source_rows').fetchone()==(0,)
    load(path,workspace.output,quarantine_malformed=True)
    before=snapshot(workspace.output)
    load(path,workspace.output,quarantine_malformed=True)
    assert snapshot(workspace.output)==before
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT rows_read,rows_loaded,rows_set_aside FROM run_log').fetchone()==(3,2,1)
        assert con.execute('SELECT row_no,start_line,end_line FROM structural_rejects').fetchall()==[(2,3,3)]
        assert con.execute("SELECT reason_code,source_row,docket_reference FROM rejects WHERE reason_code='MALFORMED_CSV_ROW'").fetchall()==[('MALFORMED_CSV_ROW',2,None)]
        assert con.execute('SELECT count(*) FROM rejects').fetchone()==(1,)
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()==(2,)
        for (table,) in con.execute('SHOW TABLES').fetchall():
            assert 'SYNTHETIC-PRIVATE-' not in str(con.execute(f'SELECT * FROM "{table}"').fetchall())
    assert path.read_bytes()==original


def test_broken_quote_is_file_failure_even_in_quarantine_mode(workspace):
    path=workspace.ingest([docket()])
    before=snapshot(workspace.output)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    with path.open('a',encoding='utf-8') as handle:
        handle.write('"unterminated,SYNTHETIC-PRIVATE-PHONE\n')
    with pytest.raises(csv.Error):
        load(path,workspace.output,quarantine_malformed=True,
             expected_sha256=digest,approval_reference='SYNTHETIC')
    assert snapshot(workspace.output)==before
    with connect(workspace.output) as con:
        assert con.execute('SELECT status,error_code FROM load_attempts ORDER BY started_at DESC LIMIT 1').fetchone()==('FAILED','CSV_STRUCTURE_FAILED')
        assert con.execute('SELECT count(*) FROM structural_rejects').fetchone()==(0,)


def test_structural_quarantine_rolls_back_with_partition(workspace):
    path=malformed_source(workspace)
    with patch('civicpulse.loader.rebuild',side_effect=RuntimeError('synthetic')):
        with pytest.raises(RuntimeError):
            load(path,workspace.output,quarantine_malformed=True)
    with connect(workspace.output) as con:
        for table in ('source_rows','structural_rejects','run_log','source_versions'):
            assert con.execute(f'SELECT count(*) FROM {table}').fetchone()==(0,)


def test_multiline_record_has_correct_logical_and_physical_references():
    header=','.join(FIELDS)+'\n'
    row='VU1,"line1\nline2",,NO SUPPLY,DHARAMPETH,OPEN,,RES\n'
    _,rows=read_records((header+row+'too,few\n').encode(),True)
    assert [(r[0],r[1],r[2],r[4]) for r in rows]==[(1,2,3,False),(2,4,4,True)]


def test_conflicts_duplicates_scope_and_clarification_are_separate(workspace):
    workspace.ingest([docket('VU1'),docket('VU1'),docket('VU2'),docket('VU2',category='METER'),
        docket('VU3',category='TEST'),docket('VU4',category='BILLING'),
        docket('VU5',opened='2025-10-31T00:00:00'),docket('VU6',category='BAD')])
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT classification,count(*) FROM quality_flags GROUP BY 1 ORDER BY 1').fetchall()==[
            ('CLIENT_CLARIFICATION',1),('CONFLICTING',2),('DUPLICATE',1),('ELIGIBLE',1),('INVALID',1),('OUT_OF_SCOPE',1),('TEST',1)]
        assert con.execute('SELECT rows_read=rows_loaded+rows_set_aside FROM run_log').fetchone()==(True,)
        assert con.execute('SELECT count(*) FROM quality_flags').fetchone()==(8,)


@pytest.mark.parametrize('blank', ['', '   '])
def test_missing_fields_warn_without_dropping_unallocated(workspace, blank):
    workspace.ingest([docket(subdivision=blank,feeder=blank,consumer=blank)])
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT subdivision,feeder,consumer_category FROM fact_complaints').fetchone()==('Unallocated',None,None)
        warnings=con.execute('SELECT warnings FROM quality_flags').fetchone()[0]
        assert set(warnings.split('|'))=={'MISSING_SUBDIVISION','MISSING_FEEDER','MISSING_CONS_CAT'}


def test_validation_and_reject_identifiers_are_deterministic_and_check_is_isolated(workspace):
    workspace.ingest([docket('VU1',closed=''),docket('VU2',opened='impossible')])
    workspace.build()
    with connect(workspace.output) as con:
        before=con.execute('SELECT * FROM rejects ORDER BY reject_id').fetchall()
        first=con.execute('SELECT * FROM quality_audit ORDER BY month,row_no').fetchall()
        validate(con,Policy())
        assert con.execute('SELECT * FROM quality_audit ORDER BY month,row_no').fetchall()==first
        assert [r[0] for r in con.execute('SELECT * FROM rejects ORDER BY reject_id').fetchall()]==[r[0] for r in before]
        baseline=con.execute('SELECT * FROM build_metadata').fetchall()
    result=check(workspace.output,Policy(provisional_aliases=True))
    assert all(r[-1] for r in result['reconciliation'])
    with connect(workspace.output) as con:
        assert con.execute('SELECT * FROM build_metadata').fetchall()==baseline


def test_independent_profile_reports_completeness_conflicts_and_august_without_pii(workspace):
    rows=[docket('VU1',opened='2026-08-01T00:00:00',closed='2026-08-01T02:00:00'),
          docket('VU2',opened='bad',closed='',subdivision='',feeder='',consumer=''),
          docket('VU3',opened='2026-07-31T23:00:00',closed='2026-07-31T22:00:00',category='TEST')]
    rows.extend([rows[0],docket('VU1',category='METER')])
    path=workspace.source(rows,'2026_08')
    # Arbitrary categorical text must be masked, even in a private report.
    with path.open('a',encoding='utf-8',newline='') as handle:
        csv.writer(handle).writerow(list(docket('VU9',category='SYNTHETIC-PRIVATE-NAME').values()))
    report=profile(workspace.root,workspace.root/'profile')
    month=report['months'][0]
    assert report['raw_rows']==6
    assert report['exact_raw_duplicate_extra_rows']==1
    assert report['conflicting_analytical_keys']==1
    assert report['conflicting_analytical_rows']==3
    assert month['invalid_logged_at']==1
    assert month['closure_before_logging']==1
    assert month['missing']['CONS_CAT']==1
    assert month['logged_month_mismatch']==3
    assert 'SYNTHETIC-PRIVATE-NAME' not in json.dumps(report)
    assert profile(workspace.root,workspace.root/'profile')==report


def test_private_report_replays_queries_preserves_raw_and_has_no_personal_values(workspace):
    workspace.source([docket(),docket('VU2',category='TEST')])
    result=generate(workspace.root,workspace.root/'private_report')
    assert result['raw_unchanged'] and result['deterministic_validation']
    assert result['validation']['source_rows']==2
    assert (workspace.root/'private_report/data_quality_report.pdf').is_file()
    for path in (workspace.root/'private_report').glob('*.csv'):
        assert 'SYNTHETIC-PRIVATE' not in path.read_text()


def test_client_report_refuses_public_output_directory(workspace):
    with pytest.raises(ValueError):
        generate(workspace.root,workspace.root.parents[2]/'docs')
