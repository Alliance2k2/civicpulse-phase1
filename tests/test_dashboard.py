from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_pages_render_with_synthetic_data(analytical_workspace, monkeypatch):
    monkeypatch.setenv('CIVICPULSE_DB', str((analytical_workspace.output / 'civicpulse.duckdb').resolve()))
    app = AppTest.from_file(str(Path('dashboard/app.py').resolve()), default_timeout=30).run()
    assert not app.exception
    for page in ['Subdivision performance', 'Feeder-event analysis', 'Regulatory compliance', 'Data quality', 'Official reports']:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
