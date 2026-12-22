from pathlib import Path

import duckdb
import pytest
from streamlit.testing.v1 import AppTest

from civicpulse.config import Policy
from civicpulse.demo import create_demo, assert_demo_database
from conftest import docket


def test_demo_is_fictional_repeat_safe_and_reconciled(workspace,monkeypatch):
    database = create_demo(workspace.root/'demo')
    assert_demo_database(database)
    with duckdb.connect(str(database),read_only=True) as con:
        assert con.execute('SELECT sum(rows_read),sum(rows_loaded+rows_set_aside) FROM run_log').fetchone() == (492,492)
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == 444
        before = con.execute('SELECT * FROM fact_complaints ORDER BY docket_no').fetchall()
    assert create_demo(workspace.root/'demo') == database
    with duckdb.connect(str(database),read_only=True) as con:
        assert con.execute('SELECT * FROM fact_complaints ORDER BY docket_no').fetchall() == before
    monkeypatch.setenv('CIVICPULSE_DEMO_DIR',str(database.parent))
    monkeypatch.setenv('CIVICPULSE_DB','unused-client-path')
    app = AppTest.from_file(str(Path('dashboard/public_demo.py').resolve()),default_timeout=45).run()
    assert not app.exception
    assert {widget.label:widget.value for widget in app.metric}['Received'] == '444'
    assert any('SYNTHETIC DEMONSTRATION' in warning.value for warning in app.warning)


def test_demo_refuses_existing_client_database_and_a_false_demo_flag(workspace):
    workspace.ingest([docket()])
    workspace.build()
    with pytest.raises(ValueError):
        create_demo(workspace.output)
    with pytest.raises(ValueError):
        workspace.build(Policy(demonstration=True))


def test_public_entrypoint_does_not_display_client_metrics(workspace,monkeypatch):
    workspace.ingest([docket()])
    workspace.build()
    monkeypatch.setenv('CIVICPULSE_DEMO_DIR',str(workspace.output))
    app = AppTest.from_file(str(Path('dashboard/public_demo.py').resolve()),default_timeout=45).run()
    assert not app.exception
    assert len(app.metric) == 0
    assert any('refuses client' in error.value for error in app.error)
