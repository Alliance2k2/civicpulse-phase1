from datetime import date

from civicpulse.loader import connect
from civicpulse.reports import export_layouts, monthly_statement, publish_statement, weekly_position
from conftest import docket


def test_weekly_reconciliation_and_monthly_manual_calculation(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        weekly = weekly_position(con, date(2025, 11, 2), date(2025, 11, 2))
        assert weekly[['brought_forward', 'logged', 'closed', 'pending']].sum().tolist() == [2, 1, 2, 1]
        monthly = monthly_statement(con, '2025-11').set_index('nature')
        row = monthly.loc['NO SUPPLY']
        assert row['received'] == 4
        assert row['redressed_within_standard'] == 2
        assert row['redressed_late'] == 1
        assert row['pending_at_month_end'] == 1
        assert row['percent_within_standard'] == 50
        assert monthly.loc['METER', 'pending_at_month_end'] == 0
        assert monthly_statement(con, '2025-11', 'HINGNA')['received'].sum() == 2
        export_layouts(con, analytical_workspace.output)
        html = (analytical_workspace.output / 'reports' / 'draft_statement_2025-11.html').read_text(encoding='utf-8')
        assert '50.00' in html
        assert 'DRAFT' in html


def test_april_statement_and_published_snapshot_stay_identical_after_october(workspace):
    workspace.ingest([docket('VU1', '2026-04-01T00:00:00', '2026-04-01T04:00:00')], '2026_04')
    workspace.build()
    with connect(workspace.output) as con:
        before = monthly_statement(con, '2026-04')
        path = publish_statement(con, workspace.output, '2026-04')
        original_bytes = path.read_bytes()
    workspace.ingest([docket('VU2', '2026-10-01T00:00:00', '2026-10-01T04:00:00')], '2026_10')
    workspace.build()
    with connect(workspace.output) as con:
        after = monthly_statement(con, '2026-04')
        assert before.equals(after)
        assert publish_statement(con, workspace.output, '2026-04') == path
        assert path.read_bytes() == original_bytes
