"""Run inside the release image using fictional inputs only."""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, '/app')

import duckdb
from streamlit.testing.v1 import AppTest
from civicpulse.demo import assert_demo_database, create_demo

directory = Path('/app/data/container-smoke')
database = create_demo(directory)
assert_demo_database(database)
with duckdb.connect(str(database), read_only=True) as con:
    source = con.execute('SELECT count(*) FROM source_rows').fetchone()[0]
    facts = con.execute('SELECT count(*) FROM fact_complaints').fetchone()[0]
assert (source, facts) == (492, 444), (source, facts)
os.environ['CIVICPULSE_DEMO_DIR'] = str(directory)
app = AppTest.from_file('/app/dashboard/public_demo.py', default_timeout=60).run()
assert not app.exception, list(app.exception)
pages = ['Executive overview', 'Subdivision performance', 'Feeder-event analysis',
         'Regulatory compliance', 'Data quality', 'Official reports']
for page in pages[1:]:
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception, (page, list(app.exception))
print(json.dumps({'passed': True, 'uid': os.getuid(), 'source_rows': source,
                  'fact_rows': facts, 'pages_rendered': pages}))
