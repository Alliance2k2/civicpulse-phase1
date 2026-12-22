"""Generate an honest management report and three aggregate-only local charts."""
import json
from datetime import date
from pathlib import Path

import plotly.express as px

from civicpulse.measures import Filters, duration_distribution, metadata, rankings, summary, trend


def findings(con, output: Path) -> Path:
    filters = Filters(date(2025, 11, 1), date(2026, 10, 31))
    values = summary(con, filters)
    meta = metadata(con)
    folder = output / 'reports'
    folder.mkdir(parents=True, exist_ok=True)
    daily = trend(con, filters)
    daily['month'] = daily['date'].dt.strftime('%Y-%m')
    monthly = daily.groupby('month', as_index=False)['opened'].sum()
    ranking = rankings(con, filters)
    durations = duration_distribution(con, filters)
    charts = {
        'monthly_volume.html': px.bar(monthly, x='month', y='opened', title='Valid in-scope complaint volume'),
        'closure_distribution.html': px.histogram(durations, x='closure_hours', nbins=40, title='Clerk closure duration (hours)'),
        'subdivision_duration.html': px.bar(ranking, x='subdivision', y='median_closure_hours', title='Median clerk closure duration by subdivision'),
    }
    for name, chart in charts.items():
        chart.write_html(folder / name, include_plotlyjs=True, full_html=True)
    (folder / 'findings_evidence.json').write_text(json.dumps({
        'filters': {'start': str(filters.start), 'end': str(filters.end)}, 'summary': values,
        'build_id': meta['build_id'], 'rankings': json.loads(ranking.to_json(orient='records'))}, indent=2) + '\n', encoding='utf-8')
    median = 'unavailable' if values['median_closure_hours'] is None else f"{values['median_closure_hours']:.2f} hours"
    p90 = 'unavailable' if values['p90_closure_hours'] is None else f"{values['p90_closure_hours']:.2f} hours"
    report = f'''# CivicPulse management findings — provisional

Period: November 2025 through October 2026. Build: `{meta['build_id']}`.

## Answer to the client's question

The current evidence cannot establish whether rural consumers exceed their
applicable restoration standard, which rural subdivisions are most affected,
or whether the urban-rural compliance gap is widening. No confirmed area
classifications, restoration-time interpretation or complete planned-shutdown
list were supplied. Closure time is a clerk timestamp, not confirmed restoration.
These are missing inputs, not evidence of equal performance or zero breaches.

## What can be measured

The current policy retains **{values['received']:,}** valid, in-scope dockets;
**{values['closed']:,}** in that received cohort closed before November 2026.
Median clerk closure duration is **{median}**, and P90 is **{p90}**.
End-of-October backlog is **{values['open_backlog']:,}** dockets from loaded,
valid in-scope records. These figures exclude failed validation, duplicate
dispositions, TEST records and out-of-scope categories. They are not full raw
source totals. Proposed alias mappings enabled: **{meta['policy']['provisional_aliases']}**.

Closure-duration rankings are in `findings_evidence.json`; they cannot identify
the subdivisions with the worst regulatory performance. Complaint composition,
missing data and multiple dockets per feeder fault affect comparisons. No causal
claims or independence-based significance tests are made.

## Three charts

1. [Monthly complaint volume](monthly_volume.html).
2. [Clerk closure duration distribution](closure_distribution.html).
3. [Subdivision median closure duration](subdivision_duration.html).

## Three recommendations

1. Obtain the confirmed classifications, event rules, shutdown list, denominator
   definition and restoration-time interpretation before regulatory submission.
2. Review category/subdivision spellings, negative durations and August month
   mismatches with the data owner; approve traceable rules instead of editing raw files.
3. Compare the three independent review queries and a chosen storm day/month
   against hand calculations, then complete the client dashboard walkthrough.

## Reproduction

Run `python -m civicpulse review` and `python -m civicpulse findings` against the
same build. Review SQL is in `sql/06_review_queries.sql`; raw profiling is in
`data/profile.json`, and eligibility/disposition counts are in the warehouse.
No client approval or final regulatory conclusion is claimed.
'''
    path = folder / 'findings_report.md'
    path.write_text(report, encoding='utf-8')
    from civicpulse.management_report import create_report
    create_report(con, output, filters)
    return path
