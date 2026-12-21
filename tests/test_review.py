from civicpulse.loader import connect
from civicpulse.review import review


def test_three_review_figures_equal_independent_manual_values(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        report = review(con, analytical_workspace.output)
        assert [r['result'] for r in report['figures']][:2] == [4, 4.0]
        assert round(report['figures'][2]['result'], 2) == 21.60
        assert not report['client_approved']
