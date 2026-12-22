import pytest

from civicpulse.loader import connect
from civicpulse.standards import targets
from conftest import docket


def test_targets_read_file_and_reject_contradictory_no_supply(workspace):
    assert len(targets(workspace.targets)) == 12
    workspace.targets.write_text(workspace.targets.read_text().replace('NO SUPPLY,4,24', 'NO SUPPLY,8,24'))
    with pytest.raises(ValueError):
        targets(workspace.targets)


def test_shutdown_match_is_feeder_specific_start_inclusive_end_exclusive(workspace, approved_test_policy):
    workspace.shutdowns.write_text('feeder,start_at,end_at\nF-DHA-01,2025-11-01T00:00:00,2025-11-01T01:00:00\n')
    workspace.ingest([docket(), docket('VU2', '2025-11-01T01:00:00'), docket('VU3', feeder='F-HIN-01')])
    workspace.build(approved_test_policy)
    with connect(workspace.output) as con:
        assert con.execute('SELECT docket_no, planned_shutdown, performance_eligible FROM fact_complaints ORDER BY 1').fetchall() == [
            ('VU1', True, False), ('VU2', False, True), ('VU3', False, True)]
