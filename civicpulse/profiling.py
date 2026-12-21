"""Aggregate-only profiling; names, contact values and raw rows never leave memory."""
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from civicpulse.loader import FIELDS, monthly_files
from civicpulse.validation import (AREA_ALIASES, CATEGORIES, CATEGORY_ALIASES,
                                  OUT_OF_SCOPE, SUBDIVISIONS, parse_timestamp)


def profile(root: Path, output: Path) -> dict:
    aggregate = {'months': [], 'raw_rows': 0}
    variants = defaultdict(set)
    raw_rows = Counter()
    value_counts = {c: Counter() for c in ('NATURE', 'SUBDIVISION', 'STATUS', 'CONS_CAT')}
    safe_values = {'NATURE': set(CATEGORIES + OUT_OF_SCOPE + ('TEST',)) | set(CATEGORY_ALIASES),
                   'SUBDIVISION': set(SUBDIVISIONS) | set(AREA_ALIASES) | {''},
                   'STATUS': {'OPEN', 'CLOSED', 'IN PROGRESS', 'open', 'closed', 'in progress'},
                   'CONS_CAT': {'RES', 'COM', 'IND', 'AG', ''}}
    for path in monthly_files(root):
        stats = Counter()
        missing = Counter()
        timestamp_formats = Counter()
        with path.open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle)
            columns = reader.fieldnames
            for row in reader:
                stats['rows'] += 1
                if None in row or any(row.get(c) is None for c in FIELDS):
                    stats['malformed'] += 1
                    continue
                for col in columns:
                    missing[col] += row[col] == ''
                for col, values in safe_values.items():
                    value_counts[col][row[col] if row[col] in values else 'UNRECOGNIZED_VALUE'] += 1
                raw_rows[tuple(row[c] for c in columns)] += 1
                variants[row['DOCKET_NO']].add(tuple(row[c] for c in FIELDS))
                for col in ('LOGGED_AT', 'CLOSED_AT'):
                    try:
                        parsed = parse_timestamp(row[col])
                    except ValueError:
                        stats[f'invalid_{col.lower()}'] += 1
                        parsed = None
                    if col == 'LOGGED_AT' and parsed:
                        if parsed.strftime('%Y_%m') != path.stem[-7:]:
                            stats['logged_month_mismatch'] += 1
                        fmt = 'ISO' if 'T' in row[col] else '12-hour slash' if '/' in row[col] else '24-hour day-first'
                        timestamp_formats[fmt] += 1
                try:
                    opened, closed = parse_timestamp(row['LOGGED_AT']), parse_timestamp(row['CLOSED_AT'])
                    if opened and closed and closed < opened:
                        stats['closure_before_logging'] += 1
                except ValueError:
                    pass
                if CATEGORY_ALIASES.get(row['NATURE'], row['NATURE']) == 'NO SUPPLY':
                    stats['candidate_no_supply'] += 1
                    stats['candidate_no_supply_missing_feeder'] += not bool(row['FEEDER'])
        aggregate['raw_rows'] += stats['rows']
        aggregate['months'].append({'file': path.name, 'columns': columns, 'encoding': 'UTF-8 (BOM accepted)',
                                    'delimiter': ',', **dict(stats), 'missing': dict(missing),
                                    'timestamp_formats': dict(timestamp_formats)})
    aggregate['value_counts'] = {k: dict(sorted(v.items())) for k, v in value_counts.items()}
    aggregate['unique_docket_keys'] = len(variants)
    aggregate['conflicting_analytical_keys'] = sum(len(v) > 1 for v in variants.values())
    aggregate['exact_raw_duplicate_extra_rows'] = sum(n-1 for n in raw_rows.values())
    aggregate['notes'] = ['Candidate category mappings are profiling groupings, not approved transformations.',
                          'No names, contact values or complete source rows are exported.']
    output.mkdir(parents=True, exist_ok=True)
    (output / 'profile.json').write_text(json.dumps(aggregate, indent=2) + '\n', encoding='utf-8')
    return aggregate
