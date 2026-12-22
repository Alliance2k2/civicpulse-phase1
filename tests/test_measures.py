from datetime import date

import pytest

from civicpulse.loader import connect, load
from civicpulse.measures import Filters, breaches, compliance_trend, rankings, summary, trend
from conftest import docket


def test_manual_duration_percentile_and_backlog(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        first = summary(con, Filters(date(2025, 11, 1), date(2025, 11, 1)))
        assert first['received'] == 3
        assert first['closed'] == 1
        assert first['open_backlog'] == 2
        assert first['median_backlog_age_hours'] == 22.5
        assert first['pending_beyond_standard'] == 1
        both = summary(con, Filters(date(2025, 11, 1), date(2025, 11, 2)))
        assert both['median_closure_hours'] == 4
        assert both['p90_closure_hours'] == pytest.approx(21.6)
        assert both['within_standard'] == 2
        assert both['late_closed'] == 1
        assert both['percent_within_standard'] == 50
        assert both['open_backlog'] == 1
        assert trend(con, Filters(date(2025, 11, 1), date(2025, 11, 2)))[['opened', 'closed', 'backlog']].values.tolist() == [[3, 1, 2], [1, 2, 1]]
        f = Filters(date(2025, 11, 1), date(2025, 11, 2))
        assert set(breaches(con, f)['reference']) == {'VU2', 'VU3'}
        rates = compliance_trend(con, f).set_index('area')
        assert rates.loc['URBAN', 'percent_within_standard'] == 50
        assert rates.loc['RURAL', 'percent_within_standard'] == 50


def test_empty_and_injection_like_filter_is_safe(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        result = summary(con, Filters(date(2025, 11, 1), date(2025, 11, 2), category="'; DROP TABLE fact_complaints; --"))
        assert result['received'] == 0
        assert result['median_closure_hours'] is None
        assert result['percent_within_standard'] is None
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == 4


def test_backlog_includes_earlier_cohorts(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        f = Filters(date(2025, 11, 2), date(2025, 11, 2))
        result = summary(con, f)
        assert result['received'] == 1
        assert result['open_in_cohort'] == 0
        assert result['open_backlog'] == 1
        assert trend(con, f)['backlog'].tolist() == [1]


def test_stale_warehouse_cannot_serve_measures(analytical_workspace):
    path = analytical_workspace.source([docket('VU5', opened='2025-12-01T00:00:00', closed='', status='OPEN')], '2025_12')
    load(path, analytical_workspace.output)
    with connect(analytical_workspace.output) as con:
        with pytest.raises(ValueError, match='stale'):
            summary(con, Filters(date(2025, 11, 1), date(2025, 12, 31)))
