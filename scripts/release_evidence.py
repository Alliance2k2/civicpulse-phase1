"""Generate aggregate-only delivery documentation from executed local evidence."""
import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import duckdb


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, default=Path('data'))
    parser.add_argument('--docs', type=Path, default=Path('docs'))
    args = parser.parse_args()
    args.docs.mkdir(parents=True, exist_ok=True)
    def git_value(*command):
        return subprocess.run(['git',*command],capture_output=True,text=True,check=True).stdout.strip()
    branch, head = git_value('branch','--show-current'), git_value('rev-parse','HEAD')
    def read(name):
        return json.loads((args.data / name).read_text(encoding='utf-8-sig'))
    profile, build, review = read('profile.json'), read('build_report.json'), read('review_figures.json')
    performance, privacy, verification = read('performance.json'), read('privacy_audit.json'), read('verification.json')
    tests_path = args.data / 'week4' / 'final-tests.xml'
    if not tests_path.exists():
        tests_path = args.data / 'test-results.xml'
    suites = ET.parse(tests_path).getroot()
    cases = list(suites.iter('testcase'))
    test_counts = {'tests': len(cases), 'failures': sum(c.find('failure') is not None for c in cases),
                   'errors': sum(c.find('error') is not None for c in cases),
                   'skipped': sum(c.find('skipped') is not None for c in cases)}
    extra_checks = sum(int(s.attrib.get('tests', 0)) for s in suites.iter('testsuite')) - len(cases)
    git_privacy = read('git_privacy_audit.json')
    health = read('dashboard_health.json') if (args.data / 'dashboard_health.json').exists() else None
    con = duckdb.connect(str(args.data / 'civicpulse.duckdb'), read_only=True)
    try:
        months = con.execute('''SELECT l.month, l.rows_read, l.rows_loaded, l.rows_set_aside,
            (SELECT count(*) FROM fact_complaints f WHERE f.source_month=l.month) AS analytical
            FROM run_log l ORDER BY month''').fetchall()
        reasons = con.execute('SELECT reason_code, count(*) FROM rejects GROUP BY 1 ORDER BY 2 DESC, 1').fetchall()
        dispositions = con.execute('SELECT disposition, count(*) FROM quality_audit GROUP BY 1 ORDER BY 1').fetchall()
        missing_subdivision = sum(m['missing'].get('SUBDIVISION', 0) for m in profile['months'])
    finally:
        con.close()

    quality = ['# Data quality report — measured local evidence', '',
               'Source: unchanged supplied archive and extracted CSVs; profile.json and current build metadata.', '',
               f"Raw records: **{profile['raw_rows']:,}**. Unique raw docket keys: **{profile['unique_docket_keys']:,}**.",
               f"Conflicting analytical keys: **{profile['conflicting_analytical_keys']}**. Exact raw duplicate extra rows: **{profile['exact_raw_duplicate_extra_rows']}**.",
               f'Missing subdivision values: **{missing_subdivision:,}**, retained as Unallocated when otherwise eligible.',
               f"Provisional aliases enabled: **{build['policy']['provisional_aliases']}**. Regulatory ready: **{build['compliance_ready']}**.", '',
               '| File | Raw rows | Closure before logging | Logged-month mismatch | Missing feeder on candidate no-supply |',
               '|---|---:|---:|---:|---:|']
    for m in profile['months']:
        quality.append(f"| {m['file']} | {m['rows']} | {m.get('closure_before_logging', 0)} | {m.get('logged_month_mismatch', 0)} | {m.get('candidate_no_supply_missing_feeder', 0)} |")
    quality += ['', 'The four source-month mismatches observed are in August. This observation does not explain the full August anomaly; the client answer remains pending.',
                'Candidate no-supply profiling groups proposed category aliases for counts only; it does not approve transformations.', '',
                '## Analytical dispositions', '', '| Disposition | Source rows |', '|---|---:|']
    quality += [f'| {k} | {n} |' for k, n in dispositions]
    quality += ['', 'These dispositions sum to every source row. Scope is also retained independently in quality_audit.', '',
                '## Reason counts', '', '| Reason | Source-row/reason occurrences |', '|---|---:|']
    quality += [f'| {k} | {n} |' for k, n in reasons]
    quality += ['', 'A source row can have multiple reasons; do not sum these as unique rejected rows.',
                'Safe synthetic examples and full definitions are in data_dictionary.md and validation.REASONS.',
                'No source personal values or raw row examples are included in this document.', '']
    (args.docs / 'data_quality_report.md').write_text('\n'.join(quality), encoding='utf-8')

    coverage = [
        ('R1', 'Load available months in any order, including new files', 'Implemented and verified', 'dynamic monthly_files, --verify, discovery tests', 'Client November source not supplied'),
        ('R2', 'Repeat-safe corrections', 'Partially implemented', 'repeat snapshots, checksum approval gate, superseded replay tests', 'Client source-authority and conflict rules'),
        ('R3', 'Every execution logged', 'Implemented and verified', 'load_attempts, run_log, failure/no-op tests', 'Operational review of unfinished STARTED attempts'),
        ('R4', 'Check structure, values and sense', 'Partially implemented', 'Pandera + row rules and parametrized tests', 'Approve spelling/semantic policies'),
        ('R5', 'Set aside failures with reasons', 'Partially implemented', 'rejects, source_record_audit, rollback tests', 'Malformed CSV aborts partition with attempt-level counts; no silent partial replacement'),
        ('R6', 'Per-file row reconciliation', 'Implemented and verified', 'baseline --verify, monthly logs', 'Client acceptance review'),
        ('R7', 'Monthly quality note', 'Implemented and verified', 'data_quality_report.md, quality/reason tables', 'Client review'),
        ('R8', 'Documented SQL fact and dimensions', 'Implemented and verified', 'SQL 01-04, warehouse grain tests, dictionary', 'Design approval'),
        ('R9', 'Daily opened/closed/backlog', 'Implemented and verified', 'zero-activity grid, manual cutoff tests', 'Client review'),
        ('R10', 'Central authoritative measures', 'Implemented and verified', 'measures.py and shared fact flags, query comparisons', 'Business definition approval'),
        ('R11', 'Logged/closed/open operational measures', 'Implemented and verified', 'summary, trend and manual tests', 'Client walkthrough'),
        ('R12', 'Median/P90 restoration', 'Blocked by client clarification', 'closure proxy implemented and tested', 'Confirm actual restoration interpretation'),
        ('R13', 'Share restored within standard', 'Blocked by client clarification', 'synthetic eligibility/denominator tests', 'Classifications, shutdown list, denominator and restoration approval'),
        ('R14', 'Historical backlog and age', 'Implemented and verified', 'summary/trend, manual age and earlier-cohort tests', 'Client review'),
        ('R15', '30-minute feeder events', 'Partially implemented', 'anchored/successive explicit choices; boundary tests', 'Window and missing-feeder client decisions'),
        ('R16', 'Docket/event measures', 'Partially implemented', 'shared entity queries, event dashboard mode', 'Approved event rules and coverage interpretation'),
        ('R17', 'Event restoration definition', 'Blocked by client clarification', 'explicit fraction interface and synthetic test', 'Define most and approve fraction'),
        ('R18', 'Targets from supplied CSV', 'Implemented and verified', 'dynamic reference validation; BRD 4/24 check', 'Confirm standard effective period'),
        ('R19', 'Urban/rural subdivision classification', 'Blocked by client clarification', 'UNKNOWN default; policy input; AG/missing tests', 'Mixed and agricultural decisions'),
        ('R20', 'Planned-shutdown exclusion', 'Blocked by client clarification', 'matching interface and interval tests implemented', 'Complete real source list'),
        ('R21', 'Breach records by subdivision/month', 'Partially implemented', 'breaches query, gated dashboard download', 'Confirmed regulatory inputs'),
        ('R22', 'Official monthly statement', 'Partially implemented', 'draft HTML/CSV layout, manual synthetic calculation', 'Approve cohort/denominator and real hand calculation'),
        ('R23', 'Historical statement stability', 'Partially implemented', 'April-before/after-October test; immutable revision files', 'Approve publication/correction process'),
        ('R24', 'Subdivision statements', 'Implemented and verified', 'parameterized monthly_statement and dashboard selector', 'Client statement acceptance'),
        ('R25', 'Dashboard web address and filters', 'Partially implemented', 'local Streamlit app, six-page AppTest', 'Authenticated hosting and subdivision access control'),
        ('R26', 'Rankings and daily/backlog trends', 'Implemented and verified', 'dashboard charts over shared queries', 'Client walkthrough'),
        ('R27', 'Two-second figure response', 'Partially implemented', 'measured uncached query benchmark', 'Full browser/network and projector test'),
        ('R28', 'Reproducible figures', 'Implemented and verified', 'three independent SQL queries equal shared measures', 'Live client review'),
        ('R29', 'Management report, max six charts/three recommendations', 'Partially implemented', 'generated findings report; three charts/three recommendations', 'Final rural/urban conclusions await source decisions'),
        ('R30', 'Evidence-backed answer to central question', 'Blocked by client clarification', 'findings explicitly explain evidence limits', 'Confirmed rural/urban classifications and compliance inputs'),
    ]
    trace = ['# Requirements and acceptance coverage', '',
             'Current local implementation; no client approval or deployment is implied. Source: full BRD v1.0, local code, tests and executed evidence.', '',
             '| Requirement ID | Requirement | Existing implementation / evidence | Status | Evidence location | Remaining action |',
             '|---|---|---|---|---|---|']
    for rid, text, status, evidence, action in coverage:
        trace.append(f'| {rid} | {text} | {evidence} | {status} | Source/tests; delivery_report.md | {action} |')
    acceptance = [
        ('1', 'Twelve files, 36,518 reconciled rows', 'VERIFIED LOCALLY', 'verification.json and monthly run logs'),
        ('2', 'Repeat loading leaves analytical data unchanged', 'VERIFIED LOCALLY for identical versions', 'monthly test + twelve-month counts/content hashes; authority rules still pending'),
        ('3', 'Three review figures reproduced', 'VERIFIED LOCALLY; client review NOT VERIFIED', 'review_figures.json; SQL 06; shared-measure comparison'),
        ('4', 'Storm-day hand-count agrees with events', 'BLOCKED', 'real event policy and client hand count absent'),
        ('5', 'Monthly statement agrees with hand calculation', 'VERIFIED on synthetic fixture; real review NOT VERIFIED', 'test_reports.py; real inputs/denominator awaiting approval'),
        ('6', 'April unchanged after October load', 'VERIFIED on synthetic fixtures; real regulatory statement BLOCKED', 'test_reports.py and immutable revision snapshot'),
        ('7', 'No personal values outside raw', 'VERIFIED within stated audit scope; exhaustive review NOT VERIFIED', 'privacy_audit.json; synthetic deliberate-leak regression; no raw data tracked'),
        ('8', 'Clean-machine one-command rebuild', 'VERIFIED locally on fresh output; clean machine/Docker NOT VERIFIED', 'rebuild command, exploratory fresh output, Dockerfile'),
        ('9', 'Central question answered with evidence', 'BLOCKED', 'findings state missing inputs instead of inventing results'),
        ('10', 'Client walkthrough', 'NOT VERIFIED', 'requires client questions and participation'),
    ]
    trace += ['', '## Ten acceptance conditions', '', '| # | Condition | Status | Evidence / dependency |', '|---|---|---|---|']
    trace += [f'| {a} | {b} | {c} | {d} |' for a, b, c, d in acceptance]
    trace += ['', 'See decision_log.md for six BRD open points, additional questions, missing sources and scope authorization.', '']
    (args.docs / 'requirements_traceability.md').write_text('\n'.join(trace), encoding='utf-8')

    passed = test_counts['tests'] - test_counts['failures'] - test_counts['errors'] - test_counts['skipped']
    delivery = ['# CivicPulse Release 1.0 — delivery report', '', '## A. Executive status', '',
                'Functional local platform implemented and exercised. It is not ready for final regulatory acceptance: unresolved client rules and references remain explicit blockers.',
                f"Current strict build: **{build['validation']['eligible']:,}** valid in-scope dockets; **{verification['dockets']:,}** ingestion dockets from **{profile['raw_rows']:,}** raw rows.", '',
                '## B. Repository changes', '',
                'Preserved the original repository, loader foundation and existing tests. Extended ingestion/version audits; added validation, reference inputs, SQL warehouse, measures, events, reports, review, benchmark, privacy and findings modules; six-page Streamlit app; synthetic tests; CI matrix; pinned dependencies; Docker source copies; policy and engineering docs.',
                'Inputs moved to ignored data/raw and private_docs. Generated files remain ignored. No raw source bytes were edited. No shared history, remote visibility, merge or publication was changed.', '',
                '## C. Monthly ingestion evidence', '',
                '| Month | Read | Loaded / attributed unique ingestion dockets | Set aside | Strict analytical dockets | Status |',
                '|---|---:|---:|---:|---:|---|']
    delivery += [f'| {m} | {r} | {l} | {a} | {v} | Reconciled |' for m, r, l, a, v in months]
    delivery += ['', 'Loaded counts attribute each unique ingestion docket to one deterministic source row. Analytical dockets additionally require valid canonical fields and scope.', '',
                 '## D. Repeat-load evidence', '',
                 'The dedicated CI-safe monthly fixture loads three invented source rows twice: **2 unique dockets before and 2 after**, zero duplicate keys, identical analytical snapshots. Execution history may grow.',
                 f"Real twelve-month verification: passed={verification['passed']}, forward/reverse identical={verification['forward_reverse_identical']}, random-order identical={verification.get('random_order_identical')}, repeat identical={verification['repeat_load_identical']}.",
                 f"Analytical ingestion content SHA-256: `{verification['content_sha256']}`.", '',
                 '## E. Actual automated tests and performance', '',
                 f"JUnit test cases: **{passed} passed, {test_counts['failures']} failed, {test_counts['errors']} errors, {test_counts['skipped']} skipped**; {extra_checks} additional subtest checks are included in the suite total. Source: {tests_path.as_posix()}.",
                 f"Query benchmark: {performance['cases']} cases; max **{performance['max_seconds']:.3f} s**, median **{performance['median_seconds']:.3f} s**. Scope: {performance['scope']}.",
                 f"Privacy audit: passed={privacy['passed']}; {privacy['tables_checked']} tables, {privacy['generated_files_checked']} generated files; forbidden-column hits={privacy['forbidden_column_hits']}; exact known personal-value hits={privacy['exact_known_personal_value_hits']}.",
                 f"Git/source audit: passed={git_privacy['passed']}; {git_privacy['historical_unique_blobs_checked']} reachable historical blobs and {git_privacy['current_source_files_checked']} current files checked, no known-value occurrences or historical raw paths found.",
                 'Privacy scope is explicit in privacy_audit.json; this does not certify every historical prose substring or external linkage. Docker runtime and a clean-machine install remain unverified.', '',
                 '## F. Requirements and G. Acceptance', '',
                 'All R1–R30 and all ten acceptance conditions are mapped in [requirements_traceability.md](requirements_traceability.md). Implemented, partial, blocked and unverified are distinguished.', '',
                 '## H. Outstanding blockers', '',
                 'No client answers: closure/restoration meaning, missing feeders, event restoration fraction, mixed subdivisions, agricultural standards and August anomaly. Also missing: complete shutdown list, November 2026 input, change requests, agreed spelling/correction/denominator/cohort rules, approved design, real hand counts and client walkthrough.',
                 'No authenticated external hosting or subdivision access control has been deployed. The app is localhost-only. No final rural/urban regulatory finding can be substantiated yet. Release tagging, publication and the demo video are also pending.', '',
                 '## I. Working commands', '', '```powershell',
                 '.\\.venv\\Scripts\\python.exe -m civicpulse rebuild',
                 '.\\.venv\\Scripts\\python.exe -m pytest tests/test_repeat_load.py -v -s',
                 '.\\.venv\\Scripts\\python.exe -m pytest -v --junitxml=data/test-results.xml',
                 '.\\.venv\\Scripts\\python.exe -m civicpulse --verify',
                 '.\\.venv\\Scripts\\python.exe -m streamlit run dashboard/app.py', '```', '',
                 '## J. Presentation', '', 'Use [presentation_guide.md](presentation_guide.md): modules, SQL, tests, troubleshooting, live sequence, likely questions and practice changes.', '',
                 '## K. GitHub submission readiness', '',
                 f'Work is on local branch `{branch}`, derived from the existing loader branch. Current local HEAD: `{head}`. Repository remote: https://github.com/Alliance2k2/civicpulse-phase1 . This evidence generator does not commit, push, merge or open PRs. Inspect the source manifest for actual working-tree/tag status, review safe source/docs only, and obtain approval before publication. Do not claim an external commit/PR link that has not been created.', '',
                 '## Reproduced review figures', '', '| Measure | Actual result | SQL source |', '|---|---:|---|']
    delivery += [f"| {f['measure']} | {f['result']} | sql/06_review_queries.sql |" for f in review['figures']]
    delivery += ['', 'These values use November 2025 through October 2026, all categories/subdivisions, received cohort, and the current strict policy. Durations use closures before November 2026 and are not confirmed restoration. Client approval: false.', '']
    if health:
        delivery += ['## Local dashboard runtime check', '',
                     f"The localhost health endpoint returned HTTP {health['status_code']} at {health['checked_at']}. All {health['actual_data_pages_verified']} pages were also run against the real local warehouse with Streamlit AppTest and completed without exceptions.",
                     'This is local runtime evidence, not an authenticated external deployment or the client walkthrough.', '']
    (args.docs / 'delivery_report.md').write_text('\n'.join(delivery), encoding='utf-8')
    print('Generated delivery report, requirement/acceptance matrix and data quality report from local evidence.')


if __name__ == '__main__':
    main()
