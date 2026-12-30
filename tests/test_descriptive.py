"""Hand-counted cohorts and coverage, with no invented client classifications."""
from datetime import date

import pytest

from civicpulse.loader import connect
from civicpulse.measures import Filters, coverage, monthly_statistics, summary
from conftest import docket


def test_monthly_quantiles_respect_cutoff_filters_and_observed_sample(workspace):
    workspace.ingest([docket('VU1'),docket('VU2',closed='2025-11-01T08:00:00'),
        docket('VU3',closed='2025-12-01T00:00:00'),
        docket('VU4',closed='',status='OPEN',subdivision='',feeder='')])
    workspace.build()
    f=Filters(date(2025,11,1),date(2025,11,30))
    with connect(workspace.output) as con:
        row=monthly_statistics(con,f).iloc[0]
        assert row['month']=='2025-11' and row['area']=='UNKNOWN'
        assert row['received']==4 and row['closed']==2
        assert row['median_closure_hours']==6
        assert row['p90_closure_hours']==pytest.approx(7.6)
        c=coverage(con,f)
        assert c=={'received':4,'unknown_area':4,'unallocated':1,'no_supply':4,
                   'no_supply_missing_feeder':1,'observed_closures':2,'not_closed_at_cutoff':2}
        assert summary(con,f)['median_closure_hours']==row['median_closure_hours']
        assert coverage(con,Filters(f.start,f.end,subdivision='Unallocated'))['received']==1
        assert monthly_statistics(con,Filters(f.start,f.end,category='METER')).empty


def test_empty_coverage_and_open_only_duration_are_explicit(workspace):
    workspace.ingest([docket(closed='',status='OPEN')])
    workspace.build()
    with connect(workspace.output) as con:
        f=Filters(date(2025,11,1),date(2025,11,30))
        assert monthly_statistics(con,f)['median_closure_hours'].isna().all()
        assert coverage(con,Filters(f.start,f.end,area='RURAL'))['received']==0
        assert coverage(con,f)['observed_closures']==0
