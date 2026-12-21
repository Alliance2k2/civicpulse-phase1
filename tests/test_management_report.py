import json
from datetime import date

from pypdf import PdfReader

from civicpulse.management_report import create_report
from civicpulse.measures import Filters
from civicpulse.loader import connect


def test_pdf_uses_manual_values_and_preserves_reproducible_sources(analytical_workspace):
    with connect(analytical_workspace.output) as con:
        path=create_report(con,analytical_workspace.output,Filters(date(2025,11,1),date(2025,11,2)))
    text='\n'.join(p.extract_text() for p in PdfReader(path).pages)
    assert 'PROVISIONAL' in text
    assert '4.00 hours' in text
    assert '21.60 hours' in text
    assert 'clerk closure' in ' '.join(text.split()).lower()
    evidence=json.loads((path.parent/'management_findings_evidence.json').read_text())
    assert evidence['duration_sample_size']==3
    assert evidence['summary']['received']==4
    assert evidence['chart_count']==4
    assert len(evidence['charts'])<=6
    assert (path.parent/'management_findings.md').is_file()
