"""Historical cutoff reports and explicitly published, immutable statement files."""
import json
import re
from datetime import date
from pathlib import Path

from civicpulse.measures import assert_current, metadata


def month_bounds(month: str) -> tuple[date, date]:
    start = date.fromisoformat(month + '-01')
    end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, end


def monthly_statement(con, month: str, subdivision: str | None = None):
    """Received-month cohort, measured just before next month's midnight."""
    assert_current(con)
    start, end = month_bounds(month)
    frame = con.execute('''SELECT c.category AS nature,
        count(f.docket_no) AS received,
        count(f.docket_no) FILTER (WHERE f.performance_eligible AND f.closed_at < ? AND f.within_standard) AS redressed_within_standard,
        count(f.docket_no) FILTER (WHERE f.performance_eligible AND f.closed_at < ? AND f.within_standard IS FALSE) AS redressed_late,
        count(f.docket_no) FILTER (WHERE f.closed_at IS NULL OR f.closed_at >= ?) AS pending_at_month_end,
        count(f.docket_no) FILTER (WHERE f.performance_eligible) AS eligible_received,
        count(f.docket_no) FILTER (WHERE NOT f.performance_eligible) AS performance_unavailable
        FROM dim_category c LEFT JOIN fact_complaints f ON f.category = c.category
          AND f.opened_at >= ? AND f.opened_at < ? AND (? IS NULL OR f.subdivision=?)
          GROUP BY c.category ORDER BY c.category''',
        [end, end, end, start, end, subdivision, subdivision]).df()
    meta = metadata(con)
    available = meta['compliance_ready'] and meta['policy'].get('percentage_denominator') == 'received'
    frame['percent_within_standard'] = [
        round(100 * row.redressed_within_standard / row.eligible_received, 2)
        if available and row.eligible_received and not row.performance_unavailable else None
        for row in frame.itertuples()]
    if not meta['compliance_ready']:
        frame['redressed_within_standard'] = None
        frame['redressed_late'] = None
    return frame


def weekly_position(con, start: date, end: date):
    """Inclusive dates; all historical dockets contribute to carried backlog."""
    from datetime import timedelta
    assert_current(con)
    if end < start:
        raise ValueError('Invalid weekly interval')
    cutoff = end + timedelta(days=1)
    frame = con.execute('''SELECT s.subdivision,
        count(f.docket_no) FILTER (WHERE f.opened_at < ? AND (f.closed_at IS NULL OR f.closed_at >= ?)) AS brought_forward,
        count(f.docket_no) FILTER (WHERE f.opened_at >= ? AND f.opened_at < ?) AS logged,
        count(f.docket_no) FILTER (WHERE f.closed_at >= ? AND f.closed_at < ?) AS closed,
        count(f.docket_no) FILTER (WHERE f.opened_at < ? AND (f.closed_at IS NULL OR f.closed_at >= ?)) AS pending,
        count(f.docket_no) FILTER (WHERE f.performance_eligible AND f.opened_at < ? AND (f.closed_at IS NULL OR f.closed_at >= ?)
             AND date_diff('second', f.opened_at, ?)/3600.0 > f.target_hours) AS beyond_standard
        FROM dim_subdivision s LEFT JOIN fact_complaints f USING(subdivision)
        GROUP BY s.subdivision ORDER BY s.subdivision''',
        [start, start, start, cutoff, start, cutoff, cutoff, cutoff, cutoff, cutoff, cutoff]).df()
    if not (frame['pending'] == frame['brought_forward'] + frame['logged'] - frame['closed']).all():
        raise AssertionError('Weekly report does not reconcile')
    meta = metadata(con)
    if not meta['compliance_ready']:
        frame['beyond_standard'] = None
    if meta['events']['available']:
        events = dict(con.execute('SELECT subdivision, count(*) FROM fact_feeder_events '
                                 'WHERE opened_at >= ? AND opened_at < ? GROUP BY subdivision', [start, cutoff]).fetchall())
        frame['feeder_events_in_week'] = frame['subdivision'].map(events).fillna(0).astype(int)
    else:
        frame['feeder_events_in_week'] = None
    return frame


def printable_report(frame, kind: str, period: str, *, synthetic: bool=False) -> str:
    """Printable official column order, escaped values and explicit draft status."""
    from html import escape
    import pandas as pd
    if kind=='monthly':
        columns={'nature':'Nature of complaint','received':'Received',
            'redressed_within_standard':'Within std.','redressed_late':'Late',
            'pending_at_month_end':'Pending','percent_within_standard':'% within std.'}
        title='STANDARDS OF PERFORMANCE: MONTHLY STATEMENT'
    elif kind=='weekly':
        columns={'subdivision':'Subdivision','brought_forward':'Brought fwd','logged':'Logged',
                 'closed':'Closed','pending':'Pending','beyond_standard':'Beyond std.'}
        title='WEEKLY DOCKET POSITION'
    else:
        raise ValueError('Unknown official report kind')
    safe=frame[list(columns)].copy()
    for col in safe.columns:
        if col in ('nature','subdivision'):continue
        safe[col]=safe[col].map(lambda value: 'Unavailable' if pd.isna(value) else
            f'{value:.2f}' if col=='percent_within_standard' else f'{int(value):,}')
    safe=safe.rename(columns=columns)
    if kind=='weekly':safe['Remarks']='Feeder-event list requires approved grouping; see event analysis.'
    notice='SYNTHETIC DEMONSTRATION — fictional observations and assumptions.' if synthetic else 'PRIVATE CLIENT DRAFT — not approved for regulatory submission.'
    return f'''<!doctype html><html><head><meta charset="utf-8"><title>{title}</title>
        <style>body{{font:14px Arial;color:#172338;margin:36px}}h1,h2{{text-align:center}}
        table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #738096;padding:10px;text-align:right}}
        th:first-child,td:first-child{{text-align:left}}@media print{{button{{display:none}}}}</style></head>
        <body><h1>VIDARBHA URJA VITARAN LIMITED</h1><h2>{title}</h2>
        <p>{escape(notice)}</p><p>Reporting period: {escape(period)}</p>
        <p>Unavailable cells are not zero. Historical cutoffs and denominators require client approval.</p>
        {safe.to_html(index=False,escape=True,border=0)}
        <p>Prepared by: __________ Checked by: __________ Approved by: __________</p>
        <p>Monthly statements use the received-month cohort. No signatures or approvals are implied.</p>
        <button onclick="window.print()">Print report</button></body></html>'''


def publish_statement(con, output: Path, month: str, revision: str = 'v1') -> Path:
    """Publish an explicit local snapshot; later loads never overwrite it."""
    month_bounds(month)
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', revision):
        raise ValueError('Invalid statement revision')
    folder = output / 'reports'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'statement_{month}_{revision}.json'
    if path.exists():
        return path
    meta = metadata(con)
    frame = monthly_statement(con, month)
    document = {'month': month, 'revision': revision,
                'status': 'PROVISIONAL' if not meta['compliance_ready'] else 'REQUIRES_CLIENT_REVIEW',
                'date_basis': 'received-month cohort, as of next month midnight (exclusive)',
                'build': meta, 'rows': json.loads(frame.to_json(orient='records'))}
    # Exclusive create prevents an accidental overwrite or a concurrent writer.
    with path.open('x', encoding='utf-8') as handle:
        json.dump(document, handle, indent=2)
        handle.write('\n')
    return path


def export_layouts(con, output: Path) -> None:
    """Render actual figures in the two supplied layouts, marked as drafts."""
    from datetime import timedelta
    folder = output / 'reports'
    folder.mkdir(parents=True, exist_ok=True)
    meta = metadata(con)
    style = '''<style>body{font:16px Arial,sans-serif;color:#172f50;max-width:1200px;margin:40px auto}
    h1,h2{text-align:center}table{border-collapse:collapse;width:100%;margin:24px 0}
    th,td{border:1px solid #aab6c5;padding:12px;text-align:right}th:first-child,td:first-child{text-align:left}
    .draft{padding:16px;background:#fff3d6;border:1px solid #d99424}footer{margin-top:50px}</style>'''
    def save(filename, title, period, frame, note):
        html = ('<!doctype html><html><head><meta charset="utf-8">' + style + '</head><body>'
                '<h1>VIDARBHA URJA VITARAN LIMITED</h1><h2>' + title + '</h2><p>' + period + '</p>'
                '<div class="draft">DRAFT — client validation pending. Blank regulatory fields are unavailable.</div>'
                + frame.astype(object).where(frame.notna(), '—').to_html(
                    index=False, escape=True, na_rep='—', float_format=lambda n: f'{n:.2f}')
                + '<p>' + note + '</p><footer>Prepared by __________ &nbsp; Checked by __________ '
                '&nbsp; Approved by __________</footer></body></html>')
        (folder / filename).write_text(html, encoding='utf-8')
    for month, _ in meta['source_versions']:
        statement = monthly_statement(con, month)
        statement.to_csv(folder / f'draft_statement_{month}.csv', index=False)
        display = statement[['nature', 'received', 'redressed_within_standard', 'redressed_late',
                             'pending_at_month_end', 'percent_within_standard']].copy()
        display.columns = ['Nature of complaint', 'Received', 'Within std.', 'Late', 'Pending', '% within std.']
        save(f'draft_statement_{month}.html', 'STANDARDS OF PERFORMANCE: MONTHLY STATEMENT',
             f'Month: {month}', display,
             'Received-month cohort, as of month end. Two-decimal percentages require confirmed denominator and eligibility.')
    _, end = month_bounds(meta['source_versions'][-1][0])
    start = end - timedelta(days=7)
    weekly = weekly_position(con, start, end - timedelta(days=1))
    weekly.to_csv(folder / 'draft_weekly_position.csv', index=False)
    weekly.columns = ['Subdivision', 'Brought fwd', 'Logged', 'Closed', 'Pending', 'Beyond std.', 'Remarks: feeder events']
    save('draft_weekly_position.html', 'WEEKLY DOCKET POSITION',
         f'Week ending: {end - timedelta(days=1)}', weekly,
         'Feeder faults are shown only when an event rule has been selected. Carried + logged - closed = pending.')
