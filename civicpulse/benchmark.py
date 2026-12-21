"""Measure uncached aggregate-query latency; this is not a browser/network SLA."""
import json
import statistics
import time
from datetime import date
from pathlib import Path

from civicpulse.measures import Filters, duration_distribution, rankings, summary, trend


def benchmark(con, output: Path) -> dict:
    cases = [Filters(date(2025, 11, 1), date(2026, 10, 31))]
    cases += [Filters(date(2025, 11, 1), date(2026, 10, 31), subdivision=r[0])
              for r in con.execute('SELECT subdivision FROM dim_subdivision ORDER BY 1').fetchall()]
    cases += [Filters(date(2025, 11, 1), date(2026, 10, 31), category=r[0])
              for r in con.execute('SELECT category FROM dim_category ORDER BY 1').fetchall()]
    timings = []
    for filters in cases:
        start = time.perf_counter()
        summary(con, filters)
        trend(con, filters)
        rankings(con, filters)
        rankings(con, filters, 'area')
        duration_distribution(con, filters)
        timings.append(time.perf_counter() - start)
    report = {'scope': 'uncached Python aggregate-query bundle; excludes browser rendering and network',
              'cases': len(cases), 'max_seconds': max(timings), 'median_seconds': statistics.median(timings),
              'all_below_two_seconds': max(timings) < 2, 'seconds': timings}
    (output / 'performance.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
