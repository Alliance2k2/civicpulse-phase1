"""Record real independent review queries and compare them to shared measures."""
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path

from civicpulse.measures import Filters, summary, metadata


def review(con, output: Path) -> dict:
    sql_path = Path(__file__).resolve().parents[1] / 'sql' / '06_review_queries.sql'
    # Strip SQL comments before splitting, since documentation may contain semicolons.
    sql = '\n'.join(line for line in sql_path.read_text(encoding='utf-8').splitlines()
                    if not line.lstrip().startswith('--'))
    statements = [s.strip() for s in sql.split(';') if s.strip()]
    started = time.perf_counter()
    shared = summary(con, Filters(date(2025, 11, 1), date(2026, 10, 31)))
    names = ('received', 'median_closure_hours', 'p90_closure_hours')
    figures = []
    for name, query in zip(names, statements[:3]):
        value = con.execute(query).fetchone()[0]
        expected = shared[name]
        if value != expected:
            raise AssertionError('Independent review query differs from shared measure')
        figures.append({'measure': name, 'query': query, 'result': value,
                        'matches_shared_measure': True, 'source_table': 'fact_complaints',
                        'brd': 'R11' if name == 'received' else 'R12 (closure proxy)'})
    report = {'executed_at': datetime.now(timezone.utc).isoformat(),
              'filters': {'start': '2025-11-01', 'end': '2026-10-31', 'mode': 'dockets',
                          'category': 'all', 'subdivision': 'all'},
              'figures': figures, 'seconds': time.perf_counter() - started,
              'client_approved': False, 'build_id': metadata(con)['build_id']}
    (output / 'review_figures.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
