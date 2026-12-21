"""Check every retained source row without changing the client's raw files."""
import hashlib
import re
from datetime import datetime

import pandas as pd

from civicpulse.config import Policy

CATEGORIES = ('NO SUPPLY', 'LINE SNAPPED', 'TRANSFORMER', 'VOLTAGE', 'METER', 'STREET LIGHT')
OUT_OF_SCOPE = ('BILLING', 'NEW CONNECTION')
SUBDIVISIONS = ('BUTIBORI', 'DHARAMPETH', 'GANDHIBAGH', 'HINGNA', 'KAMPTEE', 'KATOL',
                'MAHAL', 'MANEWADA', 'NANDANVAN', 'SADAR', 'SAONER', 'SITABULDI',
                'TRIMURTI NAGAR', 'UMRED')
# Proposed mappings are opt-in and always recorded as provisional transformations.
CATEGORY_ALIASES = {'No Supply - Area': 'NO SUPPLY', 'NO SUPPLY (FOC)': 'NO SUPPLY',
                    'Supply failure': 'NO SUPPLY', 'No Supply': 'NO SUPPLY',
                    'LOW VOLTAGE': 'VOLTAGE', 'Voltage': 'VOLTAGE',
                    'Voltage fluctuation': 'VOLTAGE', 'METER FAULTY': 'METER', 'Meter': 'METER'}
AREA_ALIASES = {'KAMPTI': 'KAMPTEE', 'Kamptee': 'KAMPTEE', 'Hingna (R)': 'HINGNA',
                'Hingna': 'HINGNA', 'Dharampeth': 'DHARAMPETH', 'DHARAMPETH S/DN': 'DHARAMPETH'}
DATE_FORMATS = ('%d-%m-%Y %H:%M', '%d/%m/%y %I:%M %p', '%Y-%m-%dT%H:%M:%S')

REASONS = {
    'MISSING_KEY': 'Docket identifier is missing.',
    'INVALID_KEY': 'Docket identifier does not match the supplied VU identifier format.',
    'CONFLICTING_DUPLICATE': 'Analytical fields disagree for the same docket.',
    'DUPLICATE_DOCKET': 'Equivalent docket already retained once.',
    'INVALID_LOGGED_AT': 'Logging timestamp is missing, impossible or unsupported.',
    'INVALID_CLOSED_AT': 'Nonblank closure timestamp is impossible or unsupported.',
    'CLOSED_WITHOUT_TIME': 'Closed status requires a valid closure timestamp.',
    'CLOSURE_BEFORE_LOGGING': 'Closure is earlier than logging.',
    'OPEN_WITH_CLOSURE': 'Nonclosed status has a closure timestamp; review reopening history.',
    'UNKNOWN_CATEGORY': 'Category is not canonical; no approved mapping applied.',
    'UNKNOWN_SUBDIVISION': 'Nonblank subdivision is not canonical.',
    'UNKNOWN_STATUS': 'Status is not canonical.',
    'UNKNOWN_CONSUMER_CATEGORY': 'Nonblank consumer classification is unrecognized.',
    'INVALID_FEEDER': 'Nonblank feeder does not match the supplied feeder-code format.',
    'SOURCE_MONTH_MISMATCH': 'Logged month differs from filename; no date shift was applied.',
    'TEST_RECORD': 'TEST record is not a genuine docket.',
    'OUT_OF_SCOPE': 'Billing or new connection is valid but outside analytical scope.',
}


def parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    raise ValueError('Unsupported or impossible timestamp')


def validate(con, policy: Policy) -> dict:
    """Build row-level quality dispositions, rejects and privacy-safe valid records."""
    rows = con.execute('''SELECT s.*, a.reason AS ingestion_reason, l.file,
        l.sha256 FROM source_rows s JOIN row_audit a USING(month, row_no)
        JOIN run_log l USING(month) ORDER BY month, row_no''').df()
    records, audits, rejects, transformations = [], [], [], []
    for row in rows.to_dict('records'):
        reasons = []
        if row['ingestion_reason'] != 'LOADED':
            reasons.append(row['ingestion_reason'])
        if row['DOCKET_NO'] and not re.fullmatch(r'VU\d{1,30}', row['DOCKET_NO']):
            reasons.append('INVALID_KEY')
        nature, subdivision, status = row['NATURE'], row['SUBDIVISION'], row['STATUS']
        mapped = []
        if policy.provisional_aliases:
            for field, original, canonical in (
                ('NATURE', nature, CATEGORY_ALIASES.get(nature, nature)),
                ('SUBDIVISION', subdivision, AREA_ALIASES.get(subdivision, subdivision)),
                ('STATUS', status, status.upper()),
            ):
                if canonical != original:
                    mapped.append(field)
                    transformations.append((row['month'], row['row_no'], field, 'PROPOSED_ALIAS', True))
                if field == 'NATURE':
                    nature = canonical
                elif field == 'SUBDIVISION':
                    subdivision = canonical
                else:
                    status = canonical
        if nature not in CATEGORIES + OUT_OF_SCOPE + ('TEST',):
            reasons.append('UNKNOWN_CATEGORY')
        if subdivision and subdivision not in SUBDIVISIONS:
            reasons.append('UNKNOWN_SUBDIVISION')
        subdivision = subdivision or 'Unallocated'
        if status not in ('OPEN', 'CLOSED', 'IN PROGRESS'):
            reasons.append('UNKNOWN_STATUS')
        if row['CONS_CAT'] not in ('', 'RES', 'COM', 'IND', 'AG'):
            reasons.append('UNKNOWN_CONSUMER_CATEGORY')
        if row['FEEDER'] and not re.fullmatch(r'F-[A-Z]{3}-\d{2}', row['FEEDER']):
            reasons.append('INVALID_FEEDER')
        opened = closed = None
        try:
            opened = parse_timestamp(row['LOGGED_AT'])
            if opened is None:
                reasons.append('INVALID_LOGGED_AT')
        except ValueError:
            reasons.append('INVALID_LOGGED_AT')
        try:
            closed = parse_timestamp(row['CLOSED_AT'])
        except ValueError:
            reasons.append('INVALID_CLOSED_AT')
        if status == 'CLOSED' and closed is None:
            reasons.append('CLOSED_WITHOUT_TIME')
        if status in ('OPEN', 'IN PROGRESS') and row['CLOSED_AT']:
            reasons.append('OPEN_WITH_CLOSURE')
        if opened and closed and closed < opened:
            reasons.append('CLOSURE_BEFORE_LOGGING')
        if opened and opened.strftime('%Y-%m') != row['month']:
            reasons.append('SOURCE_MONTH_MISMATCH')
        disposition = 'INVALID' if reasons else ('TEST' if nature == 'TEST' else
                       'OUT_OF_SCOPE' if nature in OUT_OF_SCOPE else 'ELIGIBLE')
        if row['ingestion_reason'] != 'LOADED':
            disposition = 'INGESTION_REJECTED'
        scope = ('TEST' if nature == 'TEST' else 'OUT_OF_SCOPE' if nature in OUT_OF_SCOPE
                 else 'IN_SCOPE' if nature in CATEGORIES else 'UNKNOWN')
        if scope in ('TEST', 'OUT_OF_SCOPE'):
            reasons.append('TEST_RECORD' if scope == 'TEST' else 'OUT_OF_SCOPE')
        audits.append((row['month'], row['row_no'], disposition, '|'.join(reasons), bool(mapped), scope))
        for reason in dict.fromkeys(reasons):
            reference = row['DOCKET_NO'] if re.fullmatch(r'VU\d{1,30}', row['DOCKET_NO']) else None
            reject_id = hashlib.sha256(f"{row['sha256']}:{row['row_no']}:{reason}".encode()).hexdigest()
            rejects.append((reject_id, row['month'], row['file'], row['row_no'], reference,
                            reason, REASONS[reason], disposition))
        if disposition == 'ELIGIBLE':
            records.append((row['DOCKET_NO'], row['month'], row['row_no'], opened, closed,
                            nature, subdivision, status, row['FEEDER'] or None,
                            row['CONS_CAT'] or None, bool(mapped)))

    def install(name, values, columns, types):
        frame = pd.DataFrame(values, columns=columns.split())
        con.register('_validation_frame', frame)
        selections = ', '.join(f'CAST({c} AS {t}) AS {c}' for c, t in zip(columns.split(), types.split(',')))
        con.execute(f'CREATE OR REPLACE TABLE {name} AS SELECT {selections} FROM _validation_frame')
        con.unregister('_validation_frame')

    install('validated_complaints', records,
            'docket_no source_month source_row opened_at closed_at category subdivision status feeder consumer_category provisional',
            'VARCHAR,VARCHAR,BIGINT,TIMESTAMP,TIMESTAMP,VARCHAR,VARCHAR,VARCHAR,VARCHAR,VARCHAR,BOOLEAN')
    install('quality_audit', audits, 'month row_no disposition reasons provisional scope_classification',
            'VARCHAR,BIGINT,VARCHAR,VARCHAR,BOOLEAN,VARCHAR')
    install('rejects', rejects, 'reject_id month source_file source_row docket_reference reason_code reason_description disposition',
            'VARCHAR,VARCHAR,VARCHAR,BIGINT,VARCHAR,VARCHAR,VARCHAR,VARCHAR')
    install('transformations', transformations, 'month row_no field rule provisional',
            'VARCHAR,BIGINT,VARCHAR,VARCHAR,BOOLEAN')
    con.execute('''CREATE OR REPLACE TABLE data_quality_summary AS
        SELECT month, disposition, count(*) AS rows FROM quality_audit GROUP BY ALL''')
    return {'source_rows': len(rows), 'eligible': len(records),
            'dispositions': con.execute('SELECT disposition, count(*) FROM quality_audit GROUP BY 1 ORDER BY 1').fetchall()}
