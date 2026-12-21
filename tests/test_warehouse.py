from civicpulse.loader import connect
from conftest import docket


def test_fact_dimensions_daily_grain_and_zero_days(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        assert con.execute('SELECT count(*), count(DISTINCT docket_no) FROM fact_complaints').fetchone() == (4, 4)
        assert con.execute('SELECT count(*) FROM fact_complaints f LEFT JOIN dim_category d USING(category) WHERE d.category IS NULL').fetchone()[0] == 0
        assert con.execute('SELECT count(*) FROM fact_complaints f LEFT JOIN dim_subdivision d USING(subdivision) WHERE d.subdivision IS NULL').fetchone()[0] == 0
        assert con.execute("SELECT sum(opened), sum(closed), sum(end_of_day_backlog) FROM daily_complaints WHERE date='2025-11-02'").fetchone() == (1, 2, 1)
        assert con.execute("SELECT sum(opened), sum(closed) FROM daily_complaints WHERE date='2025-11-03'").fetchone() == (0, 0)
        assert con.execute('SELECT min(end_of_day_backlog) FROM daily_complaints').fetchone()[0] >= 0


def test_agriculture_and_missing_classification_do_not_inherit_urban_standard(workspace, approved_test_policy):
    workspace.ingest([docket(consumer='AG'), docket('VU2', subdivision='MAHAL')])
    workspace.build(approved_test_policy)
    with connect(workspace.output) as con:
        assert con.execute('SELECT count(*) FROM fact_complaints WHERE performance_eligible').fetchone()[0] == 0


def test_no_client_policy_keeps_compliance_unavailable(workspace):
    workspace.ingest([docket()])
    report = workspace.build()
    assert report['compliance_ready'] is False
    assert report['events']['available'] is False
    with connect(workspace.output) as con:
        assert con.execute('SELECT performance_eligible, within_standard FROM fact_complaints').fetchone() == (False, None)
