"""Deterministic fictional inputs; never reads or copies client raw files."""
import csv
import io
import json
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

from civicpulse.config import Policy
from civicpulse.loader import FIELDS, MONTHS, load
from civicpulse.validation import CATEGORIES

GENERATOR = 'civicpulse-synthetic-v1'
TARGETS = {'NO SUPPLY':(4,24),'LINE SNAPPED':(6,18),'TRANSFORMER':(12,36),
           'VOLTAGE':(8,16),'METER':(10,20),'STREET LIGHT':(12,24)}


def example_months() -> dict[str,list[dict]]:
    """Invent documented examples, including duplicates and quality/scope cases."""
    result = {}
    for index, month in enumerate(MONTHS):
        start = datetime.fromisoformat(month+'-01T08:00:00')
        rows = []
        def row(key, opened, closed, category, subdivision, feeder):
            return dict(zip(FIELDS,(f'VU{900000000000+index*1000+key}',
                opened.isoformat(timespec='seconds'),closed.isoformat(timespec='seconds') if closed else '',
                category,subdivision,'CLOSED' if closed else 'OPEN',feeder,'RES')))
        for area_index,(subdivision,feeder) in enumerate((('DHARAMPETH','F-DHA-01'),('HINGNA','F-HIN-01'))):
            for category_index,category in enumerate(CATEGORIES):
                for case in range(2+index%3):
                    opened = start+timedelta(days=category_index*3,minutes=case*10)
                    hours = TARGETS[category][area_index]*(.5+.7*((index+case)%3))
                    closed = None if case%3==2 else opened+timedelta(hours=hours)
                    rows.append(row(area_index*100+category_index*10+case,opened,closed,category,subdivision,feeder))
        rows.append(rows[0].copy())
        rows.append(row(800,start,start+timedelta(hours=1),'BILLING','DHARAMPETH','F-DHA-01'))
        rows.append(row(801,start,start+timedelta(hours=1),'TEST','DHARAMPETH','F-DHA-01'))
        invalid = row(802,start,start+timedelta(hours=1),'NO SUPPLY','HINGNA','F-HIN-01')
        invalid['LOGGED_AT'] = 'invalid-synthetic-timestamp'
        rows.append(invalid)
        rows.append(row(803,start+timedelta(days=22),start+timedelta(days=22,hours=2),
                        'NO SUPPLY','','F-DHA-01'))
        result[month] = rows
    return result


def assert_generated_inputs(con) -> None:
    """A demo flag cannot turn arbitrary client source rows into a public demo."""
    expected = []
    for month,rows in example_months().items():
        expected.extend((month,number,*(row[field] for field in FIELDS)) for number,row in enumerate(rows,1))
    actual = con.execute('SELECT * FROM source_rows ORDER BY month,row_no').fetchall()
    if actual != sorted(expected,key=lambda r:(r[0],r[1])):
        raise ValueError('Refused: source rows do not match the fictional demonstration generator')


def assert_demo_database(database: Path) -> None:
    """Refuse client databases before an unauthenticated entry point can render."""
    with duckdb.connect(str(database),read_only=True) as con:
        report = json.loads(con.execute('SELECT report_json FROM build_metadata').fetchone()[0])
        if not report['policy'].get('demonstration',False):
            raise ValueError('Refused: warehouse is not marked as a synthetic demonstration')
        assert_generated_inputs(con)
        allowed = {row['DOCKET_NO'] for rows in example_months().values() for row in rows}
        ids = {r[0] for r in con.execute('SELECT docket_no FROM fact_complaints').fetchall()}
        if not ids or not ids.issubset(allowed):
            raise ValueError('Refused: analytical identifiers do not belong to the fictional dataset')


def create_demo(output: Path) -> Path:
    """Create only in a separate empty location; verify and reuse completed demos."""
    output = output.resolve()
    database = output/'civicpulse.duckdb'
    if database.exists():
        assert_demo_database(database)
        return database
    raw = output/'synthetic_inputs'
    raw.mkdir(parents=True,exist_ok=True)
    def write(path, content):
        payload = content.encode('utf-8')
        if path.exists() and path.read_bytes()!=payload:
            raise ValueError('Refused to overwrite an existing input file')
        if not path.exists():
            path.write_bytes(payload)
    for month,rows in example_months().items():
        text = io.StringIO(newline='')
        writer = csv.DictWriter(text,fieldnames=FIELDS,lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
        path = raw/f'VUVL_dockets_{month.replace("-","_")}.csv'
        write(path,text.getvalue())
        load(path,output)
    target = raw/'VUVL_dockets_targets.csv'
    write(target,'NATURE,URBAN_HRS,RURAL_HRS\n'+''.join(f'{c},{a},{b}\n' for c,(a,b) in TARGETS.items()))
    shutdown = raw/'synthetic_shutdowns.csv'
    write(shutdown,'feeder,start_at,end_at\nF-DHA-01,2025-11-01T08:00:00,2025-11-01T09:00:00\n')
    policy = Policy(demonstration=True,area_mapping={'DHARAMPETH':'URBAN','HINGNA':'RURAL'},
                    closure_is_restoration=True,shutdowns_complete=True,event_window='anchored',
                    event_restored_fraction=.5,approval_reference='SYNTHETIC-DEMO-ONLY',percentage_denominator='received')
    from civicpulse.warehouse import build
    build(output,target,policy,shutdown)
    assert_demo_database(database)
    (output/'demo_manifest.json').write_text(json.dumps({
        'generator':GENERATOR,'dataset_kind':'SYNTHETIC_ONLY','client_data_read':False,
        'assessor_acceptance':'NOT CONFIRMED','source_rows':sum(map(len,example_months().values())),
        'notice':'Fictional observations and assumptions; not private client analysis or an approval.'},indent=2)+'\n',encoding='utf-8')
    return database
