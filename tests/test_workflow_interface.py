import json

import duckdb

from civicpulse.__main__ import main
from civicpulse.measures import metadata
from pipeline.__main__ import main as workflow
from conftest import docket


def test_validate_executes_rules_without_changing_existing_warehouse(analytical_workspace):
    output = analytical_workspace.output
    with duckdb.connect(str(output/'civicpulse.duckdb'),read_only=True) as con:
        before = metadata(con)
        facts = con.execute('SELECT * FROM fact_complaints ORDER BY docket_no').fetchall()
    assert workflow(['validate','--output-dir',str(output)]) == 0
    result = json.loads((output/'validation_report.json').read_text())
    assert result['source_rows'] == 4 and result['eligible'] == 4
    with duckdb.connect(str(output/'civicpulse.duckdb'),read_only=True) as con:
        assert metadata(con) == before
        assert con.execute('SELECT * FROM fact_complaints ORDER BY docket_no').fetchall() == facts


def test_workflow_ingest_and_warehouse_delegate_existing_cli(workspace):
    workspace.source([docket()])
    args = ['--input-dir',str(workspace.root),'--output-dir',str(workspace.output)]
    assert workflow(['ingest',*args]) == 0
    assert workflow(['warehouse',*args]) == 0
    with duckdb.connect(str(workspace.output/'civicpulse.duckdb'),read_only=True) as con:
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == 1
        assert con.execute('SELECT sum(rows_read-rows_loaded-rows_set_aside) FROM run_log').fetchone()[0] == 0


def test_validation_missing_database_is_a_failure(workspace):
    assert main(['validate','--output-dir',str(workspace.root/'missing')]) == 1
