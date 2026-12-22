"""Independent, aggregate-only audit of every source record (no client values exported)."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from civicpulse.csv_records import read_records
from civicpulse.loader import FIELDS, monthly_files, source_month
from civicpulse.validation import (AREA_ALIASES, CATEGORIES, CATEGORY_ALIASES,
                                  OUT_OF_SCOPE, SUBDIVISIONS, parse_timestamp)


def profile(root: Path, output: Path) -> dict:
    aggregate = {'schema_version': '2.0', 'months': [], 'raw_rows': 0}
    variants, references = defaultdict(set), defaultdict(list)
    exact = Counter()
    value_counts = {c: Counter() for c in ('NATURE', 'SUBDIVISION', 'STATUS', 'CONS_CAT')}
    safe_values = {'NATURE': set(CATEGORIES + OUT_OF_SCOPE + ('TEST',)) | set(CATEGORY_ALIASES),
                   'SUBDIVISION': set(SUBDIVISIONS) | set(AREA_ALIASES) | {''},
                   'STATUS': {'OPEN', 'CLOSED', 'IN PROGRESS', 'open', 'closed', 'in progress'},
                   'CONS_CAT': {'RES', 'COM', 'IND', 'AG', ''}}
    known_columns = set(FIELDS) | {'MODE', 'CONSUMER_NAME', 'CONTACT'}
    for path in monthly_files(root):
        payload = path.read_bytes()
        columns, records = read_records(payload, quarantine_malformed=True)
        stats, missing, timestamp_formats = Counter(), Counter(), Counter()
        offsets, daily, local_exact = Counter(), Counter(), Counter()
        for _, _, _, row, malformed in records:
            stats['rows'] += 1
            if malformed:
                stats['malformed'] += 1
                continue
            for col in columns:
                label = col if col in known_columns else 'OTHER_COLUMN'
                missing[label] += not row[col].strip()
            for col, allowed in safe_values.items():
                value_counts[col][row[col] if row[col] in allowed else 'UNRECOGNIZED_VALUE'] += 1
            signature = tuple(row[c] for c in columns)
            exact[signature] += 1
            local_exact[signature] += 1
            key = row['DOCKET_NO']
            if key.strip():
                variants[key].add(tuple(row[c] for c in FIELDS))
                references[key].append(source_month(path))
            else:
                stats['missing_docket_keys'] += 1
            parsed = {}
            for col in ('LOGGED_AT', 'CLOSED_AT'):
                try:
                    parsed[col] = parse_timestamp(row[col])
                    if parsed[col] is None:
                        stats[f'missing_{col.lower()}'] += 1
                except ValueError:
                    stats[f'invalid_{col.lower()}'] += 1
                    parsed[col] = None
                if col == 'LOGGED_AT' and parsed[col]:
                    opened = parsed[col]
                    delta = (opened.year-int(source_month(path)[:4]))*12 + opened.month-int(source_month(path)[5:])
                    offsets[str(delta)] += 1
                    stats['logged_month_mismatch'] += delta != 0
                    daily[opened.strftime('%Y-%m-%d')] += 1
                    fmt = 'ISO' if 'T' in row[col] else '12-hour slash' if '/' in row[col] else '24-hour day-first'
                    timestamp_formats[fmt] += 1
            opened, closed = parsed['LOGGED_AT'], parsed['CLOSED_AT']
            stats['closure_before_logging'] += bool(opened and closed and closed < opened)
            stats['invalid_category'] += row['NATURE'] not in CATEGORIES + OUT_OF_SCOPE + ('TEST',)
            stats['unapproved_category_alias'] += row['NATURE'] in CATEGORY_ALIASES
            stats['invalid_subdivision'] += bool(row['SUBDIVISION'].strip()) and row['SUBDIVISION'] not in SUBDIVISIONS
            stats['missing_subdivision'] += not row['SUBDIVISION'].strip()
            stats['unapproved_subdivision_alias'] += row['SUBDIVISION'] in AREA_ALIASES
            stats['missing_feeder'] += not row['FEEDER'].strip()
            stats['invalid_feeder'] += bool(row['FEEDER'].strip()) and not bool(re.fullmatch(r'F-[A-Z]{3}-\d{2}', row['FEEDER']))
            stats['missing_consumer_classification'] += not row['CONS_CAT'].strip()
            stats['invalid_consumer_classification'] += bool(row['CONS_CAT'].strip()) and row['CONS_CAT'] not in ('RES', 'COM', 'IND', 'AG')
            stats['unknown_status'] += row['STATUS'] not in ('OPEN', 'CLOSED', 'IN PROGRESS')
            normalized_status = row['STATUS'].upper()
            stats['noncanonical_status_case'] += normalized_status in ('OPEN', 'CLOSED', 'IN PROGRESS') and normalized_status != row['STATUS']
            stats['unrecognized_status'] += normalized_status not in ('OPEN', 'CLOSED', 'IN PROGRESS')
            stats['closed_without_valid_time'] += normalized_status == 'CLOSED' and closed is None
            stats['nonclosed_with_closure'] += normalized_status in ('OPEN', 'IN PROGRESS') and bool(row['CLOSED_AT'])
            stats['test_records'] += row['NATURE'] == 'TEST'
            stats['out_of_scope_records'] += row['NATURE'] in OUT_OF_SCOPE
            if CATEGORY_ALIASES.get(row['NATURE'], row['NATURE']) == 'NO SUPPLY':
                stats['candidate_no_supply'] += 1
                stats['candidate_no_supply_missing_feeder'] += not bool(row['FEEDER'].strip())
        aggregate['raw_rows'] += stats['rows']
        aggregate['months'].append({'file': path.name, 'month': source_month(path),
            'sha256': hashlib.sha256(payload).hexdigest(),
            'columns': [c if c in known_columns else 'OTHER_COLUMN' for c in columns],
            'encoding': 'UTF-8 (BOM accepted)', 'delimiter': ',', **dict(stats),
            'exact_raw_duplicate_extra_rows_within_month': sum(n-1 for n in local_exact.values()),
            'missing': dict(missing), 'timestamp_formats': dict(timestamp_formats),
            'logged_month_offsets': dict(sorted(offsets.items())),
            'logged_daily_counts': dict(sorted(daily.items()))})
    conflicting = {key for key, values in variants.items() if len(values) > 1}
    for month in aggregate['months']:
        month['conflicting_key_rows'] = sum(references[k].count(month['month']) for k in conflicting)
    aggregate['value_counts'] = {k: dict(sorted(v.items())) for k, v in value_counts.items()}
    aggregate['unique_docket_keys'] = len(variants)
    aggregate['conflicting_analytical_keys'] = len(conflicting)
    aggregate['conflicting_analytical_rows'] = sum(len(references[k]) for k in conflicting)
    aggregate['equivalent_docket_extra_rows'] = sum(len(references[k])-1 for k in variants if k not in conflicting)
    aggregate['exact_raw_duplicate_extra_rows'] = sum(n-1 for n in exact.values())
    aggregate['notes'] = ['Candidate category mappings are profiling groupings, not approved transformations.',
        'Missing means empty or whitespace-only. Invalid timestamps count nonblank parse failures separately.',
        'Exact duplicates compare all source columns including channel and personal columns, only in memory.',
        'Conflicts compare the eight analytical fields for nonblank keys across all months.',
        'Invalid-value counts use strict canonical lists; overlap with other checks is intentional.',
        'Month offsets and format distributions are descriptive; no August date shift is inferred.',
        'No names, contact values, identifiers or complete source rows are exported.']
    output.mkdir(parents=True, exist_ok=True)
    (output / 'profile.json').write_text(json.dumps(aggregate, indent=2) + '\n', encoding='utf-8')
    # Flat tables for independent inspection and spreadsheet use.
    import pandas as pd
    scalar = [{k: v for k, v in month.items() if not isinstance(v, (dict, list))} for month in aggregate['months']]
    pd.DataFrame(scalar).fillna(0).to_csv(output/'monthly_profile.csv', index=False)
    pd.DataFrame([{'month': m['month'], 'column': c, 'missing': n,
                   'denominator': m['rows']-m.get('malformed', 0)}
                  for m in aggregate['months'] for c, n in m['missing'].items()]).to_csv(output/'completeness.csv', index=False)
    return aggregate
