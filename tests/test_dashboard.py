from pathlib import Path
from datetime import date

from streamlit.testing.v1 import AppTest
from civicpulse.config import Policy
from conftest import docket


def test_dashboard_pages_render_with_synthetic_data(analytical_workspace, monkeypatch):
    monkeypatch.setenv('CIVICPULSE_DB', str((analytical_workspace.output / 'civicpulse.duckdb').resolve()))
    app = AppTest.from_file(str(Path('dashboard/app.py').resolve()), default_timeout=30).run()
    assert not app.exception
    for page in ['Subdivision performance', 'Feeder-event analysis', 'Regulatory compliance', 'Data quality', 'Official reports']:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page


def test_filter_kpis_and_source_quality_have_explicit_distinct_scopes(analytical_workspace,monkeypatch):
    monkeypatch.setenv('CIVICPULSE_DB',str((analytical_workspace.output/'civicpulse.duckdb').resolve()))
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=45).run()
    next(w for w in app.sidebar.selectbox if w.label=='Subdivision').set_value('HINGNA')
    next(w for w in app.sidebar.selectbox if w.label=='Area classification').set_value('RURAL')
    app.run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Received']=='2'
    app.sidebar.radio[0].set_value('Data quality').run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Source records']=='4'
    assert any('independently of date/category/subdivision/area' in w.value for w in app.caption)
    assert any('reconciles' in w.value for w in app.success)


def test_overview_sections_dates_and_reset_use_the_same_validated_cohort(analytical_workspace,monkeypatch):
    monkeypatch.setenv('CIVICPULSE_DB',str((analytical_workspace.output/'civicpulse.duckdb').resolve()))
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=45).run()
    for panel in ['Mix & subdivisions','Duration & areas']:
        app.segmented_control[0].set_value(panel).run()
        assert not app.exception
        assert {w.label:w.value for w in app.metric}['Received']=='4'
    app.sidebar.date_input[0].set_value((date(2025,11,1),date(2025,11,1))).run()
    values={w.label:w.value for w in app.metric}
    assert values['Received']=='3' and values['Closed in received cohort']=='1'
    assert values['Median closure duration · hours']=='4.00'
    app.sidebar.button[0].click().run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Received']=='4'


def test_unresolved_rules_and_empty_filters_do_not_create_zero_compliance(workspace,monkeypatch):
    workspace.ingest([docket()]);workspace.build()
    monkeypatch.setenv('CIVICPULSE_DB',str((workspace.output/'civicpulse.duckdb').resolve()))
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=45).run()
    assert {w.label:w.value for w in app.metric}['Within standard']=='—'
    next(w for w in app.sidebar.selectbox if w.label=='Analysis unit').set_value('events').run()
    assert not app.exception and len(app.metric)==0
    assert any('unavailable' in w.value for w in app.info)
    app.sidebar.button[0].click().run()
    next(w for w in app.sidebar.selectbox if w.label=='Complaint category').set_value('METER').run()
    assert not app.exception
    values={w.label:w.value for w in app.metric}
    assert values['Received']=='0' and values['Median closure duration · hours']=='—'


def test_event_mode_and_independent_official_reports_are_consistent(workspace,monkeypatch):
    workspace.ingest([docket('VU1'),docket('VU2',opened='2025-11-01T00:10:00'),docket('VU3',feeder='')])
    workspace.build(Policy(event_window='anchored'))
    monkeypatch.setenv('CIVICPULSE_DB',str((workspace.output/'civicpulse.duckdb').resolve()))
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=45).run()
    next(w for w in app.sidebar.selectbox if w.label=='Analysis unit').set_value('events').run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Received']=='1'
    app.sidebar.radio[0].set_value('Feeder-event analysis').run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Missing feeder code']=='1'
    app.sidebar.radio[0].set_value('Official reports').run()
    assert not app.exception
    assert app.dataframe[0].value['received'].sum()==3
    assert any(w.proto.label=='Download printable monthly layout' for w in app.get('download_button'))


def test_zero_row_source_has_a_clear_quality_empty_state(workspace,monkeypatch):
    workspace.ingest([]);workspace.build()
    monkeypatch.setenv('CIVICPULSE_DB',str((workspace.output/'civicpulse.duckdb').resolve()))
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=45).run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Received']=='0'
    app.sidebar.radio[0].set_value('Data quality').run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Source records']=='0'
    assert any('No structurally readable source cells' in w.value for w in app.info)
