import pytest

from civicpulse.config import Policy
from civicpulse.loader import connect
from conftest import docket


@pytest.mark.parametrize('window,expected', [('anchored', 2), ('successive', 1)])
def test_window_interpretations_are_explicit_and_missing_feeder_is_not_grouped(workspace, window, expected):
    workspace.ingest([docket('VU1', '2025-11-01T00:00:00'),
                      docket('VU2', '2025-11-01T00:20:00'),
                      docket('VU3', '2025-11-01T00:40:00'),
                      docket('VU4', feeder='')])
    workspace.build(Policy(event_window=window))
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM fact_feeder_events').fetchone()[0] == expected
        assert con.execute("SELECT count(*) FROM docket_events WHERE reason='MISSING_FEEDER' AND event_id IS NULL").fetchone()[0] == 1
        assert con.execute('SELECT count(*) FROM fact_feeder_events WHERE closed_at IS NOT NULL').fetchone()[0] == 0
        first = con.execute('SELECT event_id FROM fact_feeder_events ORDER BY 1').fetchall()
    workspace.build(Policy(event_window=window))
    with connect(workspace.output) as con:
        assert con.execute('SELECT event_id FROM fact_feeder_events ORDER BY 1').fetchall() == first


def test_thirty_minute_boundary_and_cross_day_restoration_fraction(workspace):
    workspace.ingest([docket('VU1', '2025-11-01T23:50:00', '2025-11-02T01:00:00'),
                      docket('VU2', '2025-11-02T00:20:00', '2025-11-02T02:00:00'),
                      docket('VU3', '2025-11-02T00:21:00', '2025-11-02T03:00:00')])
    workspace.build(Policy(event_window='anchored', event_restored_fraction=.5))
    with connect(workspace.output) as con:
        rows = con.execute('SELECT dockets, closure_hours FROM fact_feeder_events ORDER BY opened_at').fetchall()
        assert rows[0][0] == 2
        assert rows[0][1] == pytest.approx(70 / 60)
        assert rows[1][0] == 1
