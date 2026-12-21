"""Read-only known-value scan of all historical Git blobs and current source files."""
import csv
import json
import re
import subprocess
from pathlib import Path


def git(*args):
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def main():
    personal = set()
    for path in Path('data/raw').glob('VUVL_dockets_????_??.csv'):
        with path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle):
                for col in ('CONSUMER_NAME', 'CONTACT'):
                    value = (row.get(col) or '').strip()
                    if value:
                        personal.add(value.casefold())
    if not personal:
        raise ValueError('Known personal values are required for this audit')
    # Whole-token boundaries avoid accidental matches spanning parts of two
    # command words. Confirmed false positives were inspected with values masked.
    pattern = re.compile(r'(?<!\w)(?:' + '|'.join(
        re.escape(v) for v in sorted(personal, key=len, reverse=True)) + r')(?!\w)')
    blobs = {}
    for commit in git('rev-list', '--all').decode().splitlines():
        for line in git('ls-tree', '-r', '--format=%(objectname) %(path)', commit).decode().splitlines():
            sha, path = line.split(' ', 1)
            blobs[sha] = path
    history_hits = 0
    history_raw_paths = set()
    binary_blobs = 0
    for sha, path in blobs.items():
        if (path.startswith(('data/', 'private_docs/')) or
            path.endswith(('.pdf', '.zip', '.parquet', '.duckdb')) or
            re.search(r'VUVL_dockets_\d{4}_\d{2}\.csv$', path)):
            history_raw_paths.add(path)
        payload = git('cat-file', 'blob', sha)
        try:
            text = payload.decode('utf-8-sig')
        except UnicodeDecodeError:
            binary_blobs += 1
            continue
        history_hits += bool(pattern.search(text.casefold()))
    source_hits = 0
    checked_files = 0
    for relative in git('ls-files', '-co', '--exclude-standard').decode().splitlines():
        path = Path(relative)
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding='utf-8-sig')
        except UnicodeDecodeError:
            continue
        source_hits += bool(pattern.search(text.casefold()))
        checked_files += 1
    report = {'passed': history_hits == source_hits == len(history_raw_paths) == binary_blobs == 0,
              'historical_unique_blobs_checked': len(blobs), 'unscanned_binary_blobs': binary_blobs,
              'historical_text_blob_hits': history_hits, 'historical_raw_paths': sorted(history_raw_paths),
              'current_source_files_checked': checked_files, 'current_source_file_hits': source_hits,
              'scope': 'case-insensitive whole-token known consumer name/contact occurrences, all reachable local Git history and nonignored working files',
              'limitations': 'Does not detect transformed personal values, external data linkage or unreachable/deleted remote history.'}
    Path('data/git_privacy_audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
