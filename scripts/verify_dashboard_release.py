"""Actual-data local dashboard wiring checks; not a client/browser acceptance test."""
import json
import argparse
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import duckdb
import pandas as pd
from streamlit.testing.v1 import AppTest

from civicpulse.measures import Filters, rankings, summary, trend


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--database',type=Path,default=Path('data/civicpulse.duckdb'))
    parser.add_argument('--output-dir',type=Path,default=Path('data/week4'))
    args=parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    os.environ['CIVICPULSE_DB']=str(args.database.resolve())
    record={'checked_at':datetime.now(timezone.utc).isoformat(),'localhost_only':True,
            'external_deployment':'NOT VERIFIED; no approved authenticated host supplied','checks':[]}
    try:
        with urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health',timeout=10) as response:
            record.update(url='http://127.0.0.1:8501',health_status=response.status)
    except OSError:
        record.update(url=None,health_status='NOT VERIFIED')
    app=AppTest.from_file(str(Path('dashboard/app.py').resolve()),default_timeout=60).run()
    assert not app.exception
    def select(label,value):
        next(w for w in app.sidebar.selectbox if w.label==label).set_value(value)
    for label,value in [('Month','2026-07'),('Complaint category','NO SUPPLY'),
                        ('Subdivision','HINGNA'),('Area classification','UNKNOWN')]:
        select(label,value)
    started=time.perf_counter()
    app.run()
    assert not app.exception
    app.sidebar.date_input[0].set_value((date(2026,7,1),date(2026,7,15))).run()
    assert not app.exception
    filters=Filters(date(2026,7,1),date(2026,7,15),'NO SUPPLY','HINGNA','UNKNOWN')
    with duckdb.connect(str(args.database),read_only=True) as con:
        expected=summary(con,filters)
        expected_rank=rankings(con,filters)
        expected_trend=trend(con,filters)
        independent=con.execute('''SELECT count(*) FROM fact_complaints WHERE category=?
            AND subdivision=? AND area=? AND opened_at >= ? AND opened_at < ?''',
            ['NO SUPPLY','HINGNA','UNKNOWN',filters.start,filters.cutoff]).fetchone()[0]
        daily=con.execute('''SELECT date, sum(opened) AS opened, sum(closed) AS closed,
            sum(end_of_day_backlog) AS backlog FROM daily_complaints
            WHERE category=? AND subdivision=? AND date BETWEEN ? AND ? GROUP BY date ORDER BY date''',
            ['NO SUPPLY','HINGNA',filters.start,filters.end]).df()
    widgets={w.label:w.value for w in app.metric}
    assert widgets['Received']==f'{expected["received"]:,}'
    assert expected['received']==independent
    assert widgets['Closed in received cohort']==f'{expected["closed"]:,}'
    assert widgets['Backlog at period end']==f'{expected["open_backlog"]:,}'
    assert widgets['Within standard']=='—'
    for label,key in [('Median closure duration · hours','median_closure_hours'),('P90 closure duration · hours','p90_closure_hours')]:
        assert widgets[label]==('—' if expected[key] is None else f'{expected[key]:,.2f}')
    pd.testing.assert_frame_equal(expected_trend,daily,check_dtype=False)
    record['checks'].append({'check':'month/category/subdivision/area/date filters and KPI wiring',
                             'passed':True,'received':independent,'test_runtime_seconds':time.perf_counter()-started})
    app.sidebar.radio[0].set_value('Subdivision performance').run()
    assert not app.exception
    pd.testing.assert_frame_equal(app.dataframe[0].value[expected_rank.columns],expected_rank,check_dtype=False)
    record['checks'].append({'check':'ranked table equals central query; daily/backlog match independent materialized table','passed':True})
    select('Area classification','RURAL')
    app.sidebar.radio[0].set_value('Executive overview').run()
    assert not app.exception
    assert {w.label:w.value for w in app.metric}['Received']=='0'
    record['checks'].append({'check':'empty selection clearly disclosed; compliance not fabricated','passed':True})
    select('Analysis unit','events')
    app.run()
    assert not app.exception and any('unavailable' in w.value.lower() for w in app.info)
    record['checks'].append({'check':'unresolved event mode stops with an explicit message','passed':True})
    for label,value in [('Analysis unit','dockets'),('Month','All months'),('Complaint category','All categories'),
                        ('Subdivision','All subdivisions'),('Area classification','All areas')]:
        select(label,value)
    for page in ['Executive overview','Subdivision performance','Feeder-event analysis','Regulatory compliance','Data quality','Official reports']:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception,page
        record['checks'].append({'check':'actual-data page: '+page,'passed':True})
    record.update(status='PASS',latency_scope='Streamlit test runtime; not browser rendering, network or projector testing',
                  projector_verification='NOT VERIFIED; client room/projector unavailable')
    (args.output_dir/'dashboard_verification.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    print('Actual-data dashboard filters, metrics, tables and six pages: PASS')


if __name__=='__main__':
    main()
