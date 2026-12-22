"""Count privacy violations without logging the matching personal values."""
import csv
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from civicpulse.loader import monthly_files

FORBIDDEN_COLUMNS = {'consumer_name', 'contact', 'phone', 'telephone', 'raw_payload', 'raw_row'}


class ReleaseHTML(HTMLParser):
    """Extract visible text and chart scripts, excluding exact bundled Plotly JS."""
    def __init__(self):
        super().__init__()
        self.parts, self.script_parts = [], []
        self.in_script = False
        self.bundles_excluded = 0

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            self.in_script = True
            self.script_parts = []

    def handle_endtag(self, tag):
        if tag == 'script':
            value = ''.join(self.script_parts)
            if len(value) > 1_000_000:
                from plotly.offline import get_plotlyjs
                if value.strip() == get_plotlyjs().strip():
                    self.bundles_excluded += 1
                else:
                    self.parts.append(value)
            else:
                self.parts.append(value)
            self.in_script = False

    def handle_data(self, data):
        (self.script_parts if self.in_script else self.parts).append(data)


def scan_release_text(paths: list[Path], personal: set[str]) -> dict:
    """Inspect logs, HTML/business scripts, Markdown, JSON/XML, CSV and PDF text."""
    pattern = (re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(x) for x in
                sorted(personal,key=len,reverse=True)) + r')(?!\w)', re.IGNORECASE) if personal else None)
    checked, hits, unverified = [], [], []
    excluded_bundles = 0
    for path in sorted(set(paths)):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        try:
            if suffix == '.pdf':
                from pypdf import PdfReader
                reader = PdfReader(path)
                text = '\n'.join(page.extract_text() or '' for page in reader.pages)
                if not text.strip():
                    unverified.append({'file':str(path),'reason':'PDF has no extractable text; OCR/manual review needed'})
                    continue
            elif suffix in ('.png','.jpg','.jpeg','.webp','.mp4','.mov','.avi'):
                unverified.append({'file':str(path),'reason':'Image/video requires visual review; text scan is not sufficient'})
                continue
            else:
                text = path.read_text(encoding='utf-8-sig')
            if suffix in ('.html','.htm'):
                parser = ReleaseHTML()
                parser.feed(text)
                text = '\n'.join(parser.parts)
                excluded_bundles += parser.bundles_excluded
            checked.append(str(path))
            if pattern and pattern.search(text):
                hits.append(str(path))
        except (OSError, UnicodeError, ValueError):
            unverified.append({'file':str(path),'reason':'File could not be parsed safely'})
    return {'files_checked':checked,'known_value_hit_files':hits,'unverified_media':unverified,
            'exact_vendor_plotly_bundles_excluded':excluded_bundles}


def audit(con, raw_root: Path, output: Path) -> dict:
    """Check schema and exact source personal-value leakage into derived cells.

    This verifies known personal values and forbidden columns, not anonymization
    against every possible external auxiliary dataset or arbitrary substrings.
    """
    personal = set()
    for path in monthly_files(raw_root):
        with path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle):
                for column in ('CONSUMER_NAME', 'CONTACT'):
                    value = (row.get(column) or '').strip().casefold()
                    if value:
                        personal.add(value)
    tables = [r[0] for r in con.execute('SHOW TABLES').fetchall()]
    schema_violations = value_violations = cells = 0

    def check(value):
        nonlocal value_violations, cells
        if isinstance(value, str):
            cells += 1
            value_violations += value.strip().casefold() in personal
        elif isinstance(value, dict):
            for key, item in value.items():
                check(key)
                check(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                check(item)

    for table in tables:
        quoted = '"' + table.replace('"', '""') + '"'
        columns = con.execute(f'DESCRIBE {quoted}').fetchall()
        schema_violations += sum(c[0].casefold() in FORBIDDEN_COLUMNS for c in columns)
        cursor = con.execute(f'SELECT * FROM {quoted}')
        while rows := cursor.fetchmany(1000):
            check(rows)
    generated_files = 0
    for path in output.glob('*.csv'):
        with path.open(encoding='utf-8-sig', newline='') as handle:
            check(list(csv.reader(handle)))
        generated_files += 1
    for path in list(output.glob('*.json')) + list((output / 'reports').glob('*.json')):
        check(json.loads(path.read_text(encoding='utf-8-sig')))
        generated_files += 1
    parquet_files = list((output / 'processed').glob('*.parquet')) + list(output.glob('*.parquet'))
    for path in parquet_files:
        cursor = con.execute('SELECT * FROM read_parquet(?)', [str(path)])
        schema_violations += sum(c[0].casefold() in FORBIDDEN_COLUMNS for c in cursor.description)
        while rows := cursor.fetchmany(1000):
            check(rows)
        generated_files += 1
    delivered_paths = [p for p in output.iterdir() if p.suffix.lower() in
                       ('.log','.txt','.md','.html','.csv','.json','.xml','.pdf','.png','.mp4')]
    delivered_paths += list((output/'reports').glob('*'))
    delivered_paths += [p for p in (output/'week4').glob('*') if p.is_file() and
                        p.suffix.lower() in ('.log','.txt','.md','.json','.xml','.pdf','.png')]
    # Local confidential delivery documentation is not versioned, but still audited.
    if output.resolve() == Path('data').resolve():
        delivered_paths += [Path('docs/delivery_report.md'),Path('docs/data_quality_report.md')]
    text_scan = scan_release_text(delivered_paths, personal)
    report = {'passed': schema_violations == value_violations == 0 and not text_scan['known_value_hit_files'],
              'tables_checked': len(tables), 'generated_files_checked': generated_files,
              'string_cells_checked': cells, 'forbidden_column_hits': schema_violations,
              'exact_known_personal_value_hits': value_violations,
              'scope': 'derived DuckDB/Parquet cells; delivery logs, reports, CSV, JSON, XML, HTML/business scripts and PDF text',
              'release_text_scan':text_scan,
              'full_media_verification': not text_scan['unverified_media'],
              'limitations': 'Known-value whole-token scan; transformed values/external linkage and image/video OCR remain outside this check. Git history is separately audited. Vendor JS is excluded only on exact equality with the installed Plotly bundle.'}
    (output / 'privacy_audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
