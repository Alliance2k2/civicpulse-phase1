"""Hand-counted dashboard diagnostics and escaped official layouts."""
from datetime import date
from dataclasses import replace

import pytest

from civicpulse.loader import connect
from civicpulse.config import Policy
from civicpulse.measures import (Filters, previous_period_change, subdivision_diagnostics,
                                event_diagnostics)
from civicpulse.quality_metrics import quality_metrics
from civicpulse.reports import monthly_statement, weekly_position, printable_report
from conftest import docket


def test_equal_period_growth_and_unavailable_denominators(workspace):
    workspace.ingest([docket('VU1',opened='2025-11-29T00:00:00',closed='2025-11-29T04:00:00'),
                      docket('VU2',opened='2025-11-30T00:00:00',closed='',status='OPEN')])
    workspace.ingest([docket('VU3',opened='2025-12-01T00:00:00',closed='2025-12-01T04:00:00'),
                      docket('VU4',opened='2025-12-02T00:00:00',closed='2025-12-02T04:00:00'),
                      docket('VU5',opened='2025-12-02T01:00:00',closed='2025-12-02T05:00:00')],'2025_12')
    workspace.build()
    with connect(workspace.output) as con:
        f=Filters(date(2025,12,1),date(2025,12,2))
        change=previous_period_change(con,f)
        assert change['percent']==50 and change['previous_received']==2
        assert change['start']=='2025-11-29' and change['end']=='2025-11-30'
        assert previous_period_change(con,replace(f,category='METER'))['percent'] is None
        assert not previous_period_change(con,Filters(date(2025,11,1),date(2025,11,2)))['available']


def test_subdivision_diagnostics_include_zero_rows_and_exact_breach_denominator(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        frame=subdivision_diagnostics(con,Filters(date(2025,11,1),date(2025,11,30)))
        assert len(frame)==15
        h=frame.set_index('subdivision').loc['HINGNA']
        assert h['received']==2 and h['closed']==2 and h['late_closed']==1
        assert h['late_closed_percent']==50 and h['percent_within_standard']==50
        assert h['median_closure_hours']==14 and h['p90_closure_hours']==pytest.approx(23.6)
        assert h['min_target_hours']==24 and h['max_target_hours']==24
        assert frame.set_index('subdivision').loc['DHARAMPETH','open_backlog']==1
        assert frame.set_index('subdivision').loc['Unallocated','received']==0


def test_unapproved_regulatory_diagnostics_are_unavailable(workspace):
    workspace.ingest([docket()]);workspace.build()
    with connect(workspace.output) as con:
        frame=subdivision_diagnostics(con,Filters(date(2025,11,1),date(2025,11,30)))
        for column in ('late_closed','late_closed_percent','percent_within_standard','min_target_hours','max_target_hours'):
            assert frame[column].isna().all()


def test_events_keep_missing_feeders_unassigned_and_unconfirmed_duration_unavailable(workspace):
    workspace.ingest([docket('VU1'),docket('VU2',opened='2025-11-01T00:10:00',closed='2025-11-01T04:10:00'),
                      docket('VU3',feeder='')])
    workspace.build(Policy(event_window='anchored'))
    with connect(workspace.output) as con:
        result=event_diagnostics(con,Filters(date(2025,11,1),date(2025,11,30)))
        assert result['coverage']['received']==3 and result['coverage']['no_supply_missing_feeder']==1
        assert result['summary']['received']==1
        assert result['summary']['median_closure_hours'] is None
        assert result['impact'].iloc[0]['dockets']==2
        assert dict(zip(result['feeders']['feeder'],result['feeders']['dockets']))=={'F-DHA-01':2,'UNASSIGNED':1}


def test_quality_scope_completeness_and_joined_key_are_unambiguous(workspace):
    row=docket('VU1',subdivision='',feeder='',consumer='')
    workspace.ingest([row,row,docket('VU2',category='TEST'),docket('VU3',closed='')])
    workspace.build()
    with connect(workspace.output) as con:
        q=quality_metrics(con)
        assert q['runs']['rows_read'].sum()==4
        assert q['runs']['rows_loaded'].sum()==3
        assert q['scope'].set_index('scope_classification').loc['TEST','rows']==1
        assert q['classes']['rows'].sum()==4
        missing=q['completeness'].set_index('field')
        assert missing.loc['FEEDER','missing_percent']==50
        assert missing.loc['CLOSED_AT','missing_percent']==25
        assert 'CONSUMER_NAME' not in set(missing.index)
        assert quality_metrics(con,'2025-12')['runs'].empty


def test_printable_layouts_preserve_official_columns_and_escape_text(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        monthly=monthly_statement(con,'2025-11')
        weekly=weekly_position(con,date(2025,11,1),date(2025,11,7))
    html=printable_report(monthly,'monthly','<unsafe>',synthetic=True)
    assert 'SYNTHETIC DEMONSTRATION' in html and '&lt;unsafe&gt;' in html
    assert '<unsafe>' not in html and 'Within std.' in html and 'Pending' in html
    assert '50.00' in html
    assert 'Remarks' in printable_report(weekly,'weekly','Week ending 7 November')
    with pytest.raises(ValueError):printable_report(monthly,'unknown','period')
