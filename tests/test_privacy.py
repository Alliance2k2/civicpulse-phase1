import csv

from civicpulse.loader import FIELDS, connect, load
from civicpulse.privacy import audit
from conftest import docket


def test_derived_database_exports_logs_and_reports_omit_known_personal_values(workspace):
    path = workspace.source([docket()])
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS + ['CONSUMER_NAME', 'CONTACT'])
        writer.writeheader()
        writer.writerow(docket() | {'CONSUMER_NAME': 'SYNTHETIC PRIVATE PERSON', 'CONTACT': 'SYNTHETIC PRIVATE PHONE'})
    load(path, workspace.output)
    workspace.build()
    (workspace.output / 'windows_output.json').write_text('{"status": "safe"}', encoding='utf-8-sig')
    with connect(workspace.output) as con:
        assert audit(con, workspace.root, workspace.output)['passed']
        con.execute('CREATE TABLE deliberate_test_leak (contact VARCHAR)')
        con.execute("INSERT INTO deliberate_test_leak VALUES ('SYNTHETIC PRIVATE PHONE')")
        report = audit(con, workspace.root, workspace.output)
        assert not report['passed']
        assert report['forbidden_column_hits'] == 1
        assert report['exact_known_personal_value_hits'] == 1
