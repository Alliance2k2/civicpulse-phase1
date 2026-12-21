"""Reference-file validation and planned-shutdown interval matching inputs."""
from pathlib import Path

import pandas as pd

from civicpulse.validation import CATEGORIES, parse_timestamp


def targets(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(frame.columns) != ['NATURE', 'URBAN_HRS', 'RURAL_HRS']:
        raise ValueError('Invalid targets schema')
    if set(frame['NATURE']) != set(CATEGORIES) or frame['NATURE'].duplicated().any():
        raise ValueError('Targets require each canonical category exactly once')
    result = []
    for row in frame.to_dict('records'):
        for area in ('URBAN', 'RURAL'):
            hours = float(row[f'{area}_HRS'])
            if not 0 < hours < float('inf'):
                raise ValueError('Target hours must be finite and positive')
            if row['NATURE'] == 'NO SUPPLY' and hours != (4 if area == 'URBAN' else 24):
                raise ValueError('No-supply targets contradict the BRD')
            result.append((row['NATURE'], area, hours))
    return pd.DataFrame(result, columns=['category', 'area', 'hours'])


def shutdowns(path: Path | None) -> pd.DataFrame:
    columns = ['feeder', 'start_at', 'end_at']
    if path is None:
        return pd.DataFrame(columns=columns)
    import re
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(frame.columns) != columns:
        raise ValueError('Shutdown columns must be feeder,start_at,end_at')
    rows = []
    for row in frame.to_dict('records'):
        if not re.fullmatch(r'F-[A-Z]{3}-\d{2}', row['feeder']):
            raise ValueError('Invalid shutdown feeder')
        start, end = parse_timestamp(row['start_at']), parse_timestamp(row['end_at'])
        if start is None or end is None or end <= start:
            raise ValueError('Invalid shutdown interval')
        rows.append((row['feeder'], start, end))
    return pd.DataFrame(rows, columns=columns)
