# Requirements and acceptance coverage

Current local implementation; no client approval or deployment is implied. Source: full BRD v1.0, local code, tests and executed evidence.

| Requirement ID | Requirement | Existing implementation / evidence | Status | Evidence location | Remaining action |
|---|---|---|---|---|---|
| R1 | Load available months in any order, including new files | dynamic monthly_files, --verify, discovery tests | Implemented and verified | Source/tests; delivery_report.md | Client November source not supplied |
| R2 | Repeat-safe corrections | repeat snapshots, checksum approval gate, superseded replay tests | Partially implemented | Source/tests; delivery_report.md | Client source-authority and conflict rules |
| R3 | Every execution logged | load_attempts, run_log, failure/no-op tests | Implemented and verified | Source/tests; delivery_report.md | Operational review of unfinished STARTED attempts |
| R4 | Check structure, values and sense | Pandera, strict CSV, row rules, versioned mappings, independent profiling and quality flags | Implemented with unresolved client semantic policies | tests/test_validation_quality.py; docs/validation_quality_audit.md; ignored data/validation_quality | Approve spelling and timestamp/conflict policies; team integration review |
| R5 | Set aside failures with reasons | rejects and source references; opt-in width-error quarantine; ambiguous quoting fails transaction | Implemented conservatively; operational policy pending | csv_records.py; structural_rejects; regression tests | Review opt-in quarantine; do not infer safe boundaries for broken quoting |
| R6 | Per-file row reconciliation | ingestion logs plus separate analytical classifications; assertions for every accepted partition | Implemented; see actual test/evidence results | private evidence reconciliation.csv; tests/test_validation_quality.py | Client acceptance; failed-prefix counts are not total-file counts |
| R7 | Monthly quality note | ten-section private PDF/Markdown; monthly reason counts, source-reference examples and reproducible SQL | Implemented; client review pending | ignored data/validation_quality/data_quality_report.pdf; reasons.csv; examples.csv; queries.sql | Client review; no consumer names/contacts in evidence |
| R8 | Documented SQL fact and dimensions | SQL 01-04, warehouse grain tests, dictionary | Implemented and verified | Source/tests; delivery_report.md | Design approval |
| R9 | Daily opened/closed/backlog | zero-activity grid, manual cutoff tests | Implemented and verified | Source/tests; delivery_report.md | Client review |
| R10 | Central authoritative measures | measures.py and shared fact flags, query comparisons | Implemented and verified | Source/tests; delivery_report.md | Business definition approval |
| R11 | Logged/closed/open operational measures | summary, trend and manual tests | Implemented and verified | Source/tests; delivery_report.md | Client walkthrough |
| R12 | Median/P90 restoration | closure proxy implemented and tested | Blocked by client clarification | Source/tests; delivery_report.md | Confirm actual restoration interpretation |
| R13 | Share restored within standard | synthetic eligibility/denominator tests | Blocked by client clarification | Source/tests; delivery_report.md | Classifications, shutdown list, denominator and restoration approval |
| R14 | Historical backlog and age | summary/trend, manual age and earlier-cohort tests | Implemented and verified | Source/tests; delivery_report.md | Client review |
| R15 | 30-minute feeder events | anchored/successive explicit choices; boundary tests | Partially implemented | Source/tests; delivery_report.md | Window and missing-feeder client decisions |
| R16 | Docket/event measures | shared entity queries, event dashboard mode | Partially implemented | Source/tests; delivery_report.md | Approved event rules and coverage interpretation |
| R17 | Event restoration definition | explicit fraction interface and synthetic test | Blocked by client clarification | Source/tests; delivery_report.md | Define most and approve fraction |
| R18 | Targets from supplied CSV | dynamic reference validation; BRD 4/24 check | Implemented and verified | Source/tests; delivery_report.md | Confirm standard effective period |
| R19 | Urban/rural subdivision classification | UNKNOWN default; policy input; AG/missing tests | Blocked by client clarification | Source/tests; delivery_report.md | Mixed and agricultural decisions |
| R20 | Planned-shutdown exclusion | matching interface and interval tests implemented | Blocked by client clarification | Source/tests; delivery_report.md | Complete real source list |
| R21 | Breach records by subdivision/month | breaches query, gated dashboard download | Partially implemented | Source/tests; delivery_report.md | Confirmed regulatory inputs |
| R22 | Official monthly statement | draft HTML/CSV layout, manual synthetic calculation | Partially implemented | Source/tests; delivery_report.md | Approve cohort/denominator and real hand calculation |
| R23 | Historical statement stability | April-before/after-October test; immutable revision files | Partially implemented | Source/tests; delivery_report.md | Approve publication/correction process |
| R24 | Subdivision statements | parameterized monthly_statement and dashboard selector | Implemented and verified | Source/tests; delivery_report.md | Client statement acceptance |
| R25 | Dashboard web address and filters | local Streamlit app, six-page AppTest | Partially implemented | Source/tests; delivery_report.md | Authenticated hosting and subdivision access control |
| R26 | Rankings and daily/backlog trends | responsive dashboard over central queries; monthly quantiles/sample sizes, complaint mix and coverage | Implemented and verified in synthetic regression; real acceptance pending | tests/test_dashboard.py; tests/test_descriptive.py; private final browser evidence | Client walkthrough; external-host performance |
| R27 | Two-second figure response | page-specific caches and actual query/browser/filter receipts; some browser samples exceed two seconds | Partially implemented | private premium_dashboard/client/performance.json and screenshots/browser_verification.json | Consistent two-second full-browser performance, external network/projector acceptance |
| R28 | Reproducible figures | three independent SQL queries equal shared measures | Implemented and verified | Source/tests; delivery_report.md | Live client review |
| R29 | Management report, max six charts/three recommendations | generated findings report; four charts/three recommendations | Implemented but awaiting acceptance | Source/tests; private management PDF and query evidence | Final rural/urban conclusions await source decisions |
| R30 | Evidence-backed answer to central question | findings explicitly explain evidence limits | Blocked by client clarification | Source/tests; delivery_report.md | Confirmed rural/urban classifications and compliance inputs |

## Ten acceptance conditions

| # | Condition | Status | Evidence / dependency |
|---|---|---|---|
| 1 | Twelve files, 36,518 reconciled rows | VERIFIED LOCALLY | verification.json and monthly run logs |
| 2 | Repeat loading leaves analytical data unchanged | VERIFIED LOCALLY for identical versions | monthly test + twelve-month counts/content hashes; authority rules still pending |
| 3 | Three review figures reproduced | VERIFIED LOCALLY; client review NOT VERIFIED | review_figures.json; SQL 06; shared-measure comparison |
| 4 | Storm-day hand-count agrees with events | BLOCKED | real event policy and client hand count absent |
| 5 | Monthly statement agrees with hand calculation | VERIFIED on synthetic fixture; real review NOT VERIFIED | test_reports.py; real inputs/denominator awaiting approval |
| 6 | April unchanged after October load | VERIFIED on synthetic fixtures; real regulatory statement BLOCKED | test_reports.py and immutable revision snapshot |
| 7 | No personal values outside raw | VERIFIED within stated audit scope; exhaustive review NOT VERIFIED | privacy_audit.json; synthetic deliberate-leak regression; no raw data tracked |
| 8 | Clean-machine one-command rebuild | VERIFIED locally on fresh output; clean machine/Docker NOT VERIFIED | rebuild command, exploratory fresh output, Dockerfile |
| 9 | Central question answered with evidence | BLOCKED | findings state missing inputs instead of inventing results |
| 10 | Client walkthrough | NOT VERIFIED | requires client questions and participation |

See decision_log.md for six BRD open points, additional questions, missing sources and scope authorization.
