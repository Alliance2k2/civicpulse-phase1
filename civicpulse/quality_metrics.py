"""Central aggregate-only quality queries; source months differ from receipt dates."""
from civicpulse.loader import FIELDS


def quality_metrics(con,month: str | None=None) -> dict:
    where,params=('WHERE month=?',[month]) if month else ('',[])
    result={}
    queries={
        'runs':f'SELECT month,rows_read,rows_loaded,rows_set_aside FROM run_log {where} ORDER BY month',
        'quality':f'SELECT * FROM data_quality_summary {where} ORDER BY month,disposition',
        'reasons':f'SELECT month,reason_code,count(*) AS rows FROM rejects {where} GROUP BY ALL ORDER BY 1,2',
        'ingestion':f'SELECT reason,count(*) AS rows FROM row_audit {where} GROUP BY 1 ORDER BY 1',
        'scope':f'SELECT scope_classification,count(*) AS rows FROM quality_audit {where} GROUP BY 1 ORDER BY 1',
    }
    for name,query in queries.items():result[name]=con.execute(query,params).df()
    available={r[0] for r in con.execute('SHOW TABLES').fetchall()}
    if 'quality_flags' in available:
        result['classes']=con.execute(f'SELECT classification,count(*) AS rows FROM quality_flags {where} GROUP BY 1 ORDER BY 1',params).df()
        result['warnings']=con.execute(f'''SELECT warning,count(*) AS rows FROM
            (SELECT unnest(string_split(warnings,'|')) AS warning FROM quality_flags {where})
            WHERE warning<>'' GROUP BY 1 ORDER BY rows DESC,warning''',params).df()
    else:
        result['classes']=None
        result['warnings']=None
    fields=', '.join(f'''count(*) FILTER (WHERE s."{c}" IS NULL OR regexp_full_match(s."{c}",'\\s*')) AS "{c}"''' for c in FIELDS)
    completeness=con.execute(f'''SELECT s.month,count(*) AS denominator,{fields}
        FROM source_rows s JOIN row_audit USING(month,row_no)
        WHERE reason<>'MALFORMED_CSV_ROW' {'AND month=?' if month else ''}
        GROUP BY 1 ORDER BY 1''',params).df()
    result['completeness']=completeness.melt(id_vars=['month','denominator'],var_name='field',value_name='missing')
    result['completeness']['missing_percent']=[100*r.missing/r.denominator if r.denominator else None
        for r in result['completeness'].itertuples()]
    result['mapping']=con.execute('SELECT * FROM validation_mapping_audit').df() if 'validation_mapping_audit' in available else None
    result['transformations']=con.execute(f'SELECT rule,provisional,count(*) AS rows FROM transformations {where} GROUP BY ALL ORDER BY 1',params).df()
    return result
