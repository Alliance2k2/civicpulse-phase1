"""Explicitly selected feeder grouping; no missing-feeder or restoration guesses."""
import hashlib
import math
from pathlib import Path

import pandas as pd

from civicpulse.config import Policy


def build_events(con, policy: Policy) -> dict:
    con.execute((Path(__file__).resolve().parents[1] / 'sql' / '05_feeder_events.sql').read_text(encoding='utf-8'))
    source = con.execute("SELECT * FROM fact_complaints WHERE category='NO SUPPLY' ORDER BY feeder, opened_at, docket_no").df()
    if not policy.event_window:
        con.execute("INSERT INTO docket_events SELECT docket_no, NULL, 'WINDOW_RULE_UNRESOLVED' "
                    "FROM fact_complaints WHERE category='NO SUPPLY'")
        return {'available': False, 'reason': 'Event window rule requires explicit selection.'}
    missing = source[source['feeder'].isna()]
    for row in missing.to_dict('records'):
        con.execute('INSERT INTO docket_events VALUES (?, NULL, ?)', [row['docket_no'], 'MISSING_FEEDER'])
    events, mappings = [], []
    for feeder, frame in source[source['feeder'].notna()].groupby('feeder', sort=True):
        groups = []
        for row in frame.to_dict('records'):
            if not groups:
                groups.append([row])
                continue
            anchor = groups[-1][0 if policy.event_window == 'anchored' else -1]['opened_at']
            if (row['opened_at'] - anchor).total_seconds() <= 1800:
                groups[-1].append(row)
            else:
                groups.append([row])
        for members in groups:
            keys = sorted(r['docket_no'] for r in members)
            event_id = 'EV-' + hashlib.sha256(('|'.join(keys)).encode()).hexdigest()[:24]
            opened = min(r['opened_at'] for r in members)
            closures = sorted(r['closed_at'] for r in members if pd.notna(r['closed_at']))
            closed = None
            if policy.event_restored_fraction is not None:
                needed = math.ceil(policy.event_restored_fraction * len(members))
                if len(closures) >= needed:
                    closed = closures[needed - 1]
            subdivisions = set(r['subdivision'] for r in members)
            areas = set(r['area'] for r in members)
            limits = set(float(r['target_hours']) for r in members if pd.notna(r['target_hours']))
            target = next(iter(limits)) if len(limits) == 1 and all(pd.notna(r['target_hours']) for r in members) else None
            eligible = bool(target and policy.approval_reference and policy.event_restored_fraction
                            and all(r['performance_eligible'] for r in members))
            events.append((event_id, opened, closed, 'NO SUPPLY',
                           next(iter(subdivisions)) if len(subdivisions) == 1 else 'Multiple',
                           next(iter(areas)) if len(areas) == 1 else 'UNKNOWN', feeder,
                           len(members), (closed - opened).total_seconds() / 3600 if closed else None,
                           target, eligible, any(r['planned_shutdown'] for r in members),
                           not bool(policy.approval_reference),
                           (closed - opened).total_seconds() / 3600 <= target if eligible and closed else None))
            mappings.extend((key, event_id, 'GROUPED') for key in keys)
    if events:
        con.executemany('INSERT INTO fact_feeder_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', events)
    if mappings:
        con.executemany('INSERT INTO docket_events VALUES (?, ?, ?)', mappings)
    return {'available': True, 'events': len(events), 'unassigned_missing_feeder': len(missing),
            'provisional': not bool(policy.approval_reference), 'window': policy.event_window,
            'restored_fraction': policy.event_restored_fraction}
