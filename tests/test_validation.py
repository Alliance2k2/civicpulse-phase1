"""Independent examples of each validation rule, using invented docket IDs."""
from datetime import datetime

import pytest

from civicpulse.config import Policy
from civicpulse.loader import connect
from civicpulse.validation import parse_timestamp
from conftest import docket


@pytest.mark.parametrize('text', ['01-11-2025 13:15', '01/11/25 01:15 PM', '2025-11-01T13:15:00'])
def test_three_timestamp_formats(text):
    assert parse_timestamp(text) == datetime(2025, 11, 1, 13, 15)


@pytest.mark.parametrize('text', ['31-02-2025 10:00', 'not a date', '2025-13-01T10:00:00'])
def test_impossible_or_unknown_timestamp_fails(text):
    with pytest.raises(ValueError):
        parse_timestamp(text)


@pytest.mark.parametrize('changes,reason', [
    ({'LOGGED_AT': ''}, 'INVALID_LOGGED_AT'),
    ({'CLOSED_AT': 'bad'}, 'INVALID_CLOSED_AT'),
    ({'CLOSED_AT': ''}, 'CLOSED_WITHOUT_TIME'),
    ({'CLOSED_AT': '2025-10-31T23:00:00'}, 'CLOSURE_BEFORE_LOGGING'),
    ({'STATUS': 'OPEN'}, 'OPEN_WITH_CLOSURE'),
    ({'NATURE': 'UNKNOWN'}, 'UNKNOWN_CATEGORY'),
    ({'SUBDIVISION': 'UNKNOWN'}, 'UNKNOWN_SUBDIVISION'),
    ({'STATUS': 'UNKNOWN'}, 'UNKNOWN_STATUS'),
    ({'CONS_CAT': 'UNKNOWN'}, 'UNKNOWN_CONSUMER_CATEGORY'),
    ({'FEEDER': 'bad'}, 'INVALID_FEEDER'),
    ({'DOCKET_NO': 'invalid'}, 'INVALID_KEY'),
    ({'DOCKET_NO': ''}, 'MISSING_KEY'),
    ({'LOGGED_AT': '2025-10-31T23:00:00'}, 'SOURCE_MONTH_MISMATCH'),
])
def test_invalid_rows_are_audited_and_excluded(workspace, changes, reason):
    workspace.ingest([docket() | changes])
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == 0
        assert reason in [r[0] for r in con.execute('SELECT reason_code FROM rejects').fetchall()]
        assert con.execute('SELECT count(*) FROM quality_audit').fetchone()[0] == 1


def test_scope_test_open_and_unallocated_are_distinguished(workspace):
    workspace.ingest([docket('VU1', category='BILLING'), docket('VU2', category='TEST'),
                      docket('VU3', closed='', status='OPEN', subdivision='')])
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT disposition, count(*) FROM quality_audit GROUP BY 1 ORDER BY 1').fetchall() == [
            ('ELIGIBLE', 1), ('OUT_OF_SCOPE', 1), ('TEST', 1)]
        assert con.execute('SELECT subdivision, closed_at FROM fact_complaints').fetchone() == ('Unallocated', None)


def test_proposed_aliases_need_opt_in_and_leave_audit(workspace):
    workspace.ingest([docket(category='No Supply', subdivision='Hingna', status='closed')])
    workspace.build()
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0] == 0
    workspace.build(Policy(provisional_aliases=True))
    with connect(workspace.output) as con:
        assert con.execute('SELECT category, subdivision, provisional FROM fact_complaints').fetchone() == ('NO SUPPLY', 'HINGNA', True)
        assert con.execute('SELECT count(*) FROM transformations').fetchone()[0] == 3
