# Presentation and maintenance guide

## Your contribution

You extended the existing monthly loader, added execution audits and source
version protection, built validation and the SQL warehouse, and implemented
shared measures, local dashboard, reports and tests. Preserve attribution to
the pre-existing project foundation and loader. Do not claim client approval,
regulatory conclusions or teammate authorship. Run the live commands below
using `.venv\Scripts\python.exe` on this Windows machine.

## Module guide

| Module | What/why/how | Input -> output | Main entry points |
|---|---|---|---|
| __main__.py | Routes commands and gives safe nonzero failures | CLI options -> pipeline stages | main |
| loader.py | Repeat-safe ingestion and auditable version changes; transactions + deterministic reconciliation | Raw CSV -> source partitions, complaints, row_audit, run_log, load_attempts, Parquet | monthly_files, load, rebuild, snapshot, verify |
| config.py | Prevents implicit client decisions | Optional JSON -> explicit Policy, unknown by default | Policy, read_policy |
| profiling.py | Counts source problems without exposing consumers | Raw directory -> aggregate profile.json | profile |
| validation.py | Separates structure, scope and eligibility; records every row and rule | Safe source rows + policy -> validated rows, rejects, quality audit, transformations | parse_timestamp, validate |
| standards.py | Reads regulator targets and validates shutdown intervals | Reference CSVs -> typed frames | targets, shutdowns |
| warehouse.py + SQL | Organizes reusable analytical tables; one transaction | Validated rows/references -> dimensions, fact, calendar/daily, Parquet, build metadata | build; SQL 01-04 |
| events.py + SQL 05 | Groups known-feeder no-supply records only under selected rules | Facts + explicit window/fraction -> event fact and mapping | build_events |
| measures.py | Keeps dashboard and report values consistent; parameterized SQL | Filters + current warehouse -> counts, quantiles, backlog, trends, rankings, breaches | summary, trend, rankings, compliance_trend, breaches |
| reports.py | Historical weekly/monthly layouts and immutable revision snapshots | Warehouse + period -> frames, HTML/CSV, local statement JSON | monthly_statement, weekly_position, export_layouts, publish_statement |
| review.py + SQL 06 | Independently reproduces three figures and compares them | Warehouse -> review_figures.json | review |
| benchmark.py | Measures real uncached query latency | Warehouse -> performance.json | benchmark |
| privacy.py | Detects known-value leakage without printing matches | Raw personal-value set + derived tables/files -> counts only | audit |
| findings.py | Gives descriptive results and honest limits | Shared measures -> Markdown, evidence JSON, three standalone charts | findings |
| management_report.py | Builds the Week 4 management PDF with reproducible SQL, sample sizes and four aggregate charts | Read-only validated warehouse -> PDF, Markdown, PNG, CSV and query evidence | create_report |
| verify_reproducibility.py | Installs pinned dependencies in a fresh venv and compares two complete rebuilds | Original CSVs and source -> timed steps, exit codes, table fingerprints | main; same host, not a clean physical machine |
| Week 4 release scripts | Verify dashboard wiring, snapshot source and assemble private evidence without inventing approvals | Actual test/audit/rebuild records -> private package, inventory and blocked acceptance matrix | verify_dashboard_release, release_candidate, week4_release_report |
| dashboard/app.py | Six local management pages over the same queries | Read-only DB + filters -> charts/tables/aggregate downloads | options, load_view |

SQL walkthrough: dimensions use validated natural keys; the fact joins target
category/area and excludes shutdowns only from regulatory eligibility. The daily
table aggregates opening and closure days, fills the date/category/subdivision
grid, then sums opened-minus-closed as a window. Measures instead compute
arbitrary-cutoff backlog directly from timestamps, including older cohorts.
Official weekly closure activity includes prior cohorts so its reconciliation
differs intentionally from the received-cohort closed KPI.

## Eight-minute demonstration

1. Show ignored `data/raw/` and `private_docs/` without opening consumer data.
2. Explain monthly discovery and run `python -m civicpulse rebuild`.
3. Show aggregate reconciliation, run-log attempts and the privacy result.
4. Run `python -m pytest tests/test_repeat_load.py -v -s`; explain why counts and
   field content are checked while the execution-audit row count may grow.
5. Run `python -m civicpulse review`; point to the three independent queries.
6. Start `python -m streamlit run dashboard/app.py`; demonstrate date/category/
   subdivision filters, the daily trend, backlog and draft reporting pages.
7. Show `data/reports/findings_report.md` and explain which conclusions cannot
   be drawn until the client supplies rules and shutdown data.

## Likely questions

- **What is idempotency?** Same source versions and rules produce identical
  analytical rows after repeated loading. Audits still record every execution.
- **How are duplicates prevented?** Equivalent analytical fields collapse by
  docket key. Conflicts are retained with reasons; no latest-loaded winner.
- **How do corrections work?** Replace a changed monthly partition only with its
  current checksum and approval reference; superseded bytes cannot replay over it.
  This technical interface does not decide which client source is authoritative.
- **Why DuckDB and Parquet?** DuckDB supplies transactions and fast analytical
  SQL; Parquet preserves typed, portable columnar snapshots for independent reads.
- **Why do ingestion and analytical counts differ?** Ingestion accounts for source
  duplicates; facts additionally exclude invalid, TEST and out-of-scope records.
- **How is backlog historical?** Open before cutoff and not closed before cutoff,
  regardless of the current STATUS string or which month was loaded last.
- **Why not average medians?** Overall order statistics require the underlying
  records; subgroup medians lose their distributions and sample sizes.
- **Does the dashboard answer rural compliance yet?** No. Classification, actual
  restoration meaning and complete shutdown exclusions remain unconfirmed.
- **Why are event numbers absent?** The window interpretation is unresolved.
  Explicit exploratory rules are supported, but not silently chosen or approved.
- **Is it production hosted?** No. It is local-only; authentication, row-level
  access, Docker runtime and the client walkthrough need separate verification.

## Practice changes

Add a synthetic December file to a fixture and confirm discovery needs no code
change. Add a boundary case closing exactly at midnight; explain which day it
belongs to. Add a 30-minute event boundary example. Change a synthetic target
and verify it is read from CSV. Add an invalid status and locate its reason.
Never practice by editing real raw files or changing business rules unapproved.

## Troubleshooting

- Missing dependencies: run `python -m pip install -r requirements.txt` in the
  project environment; `python -m pip check` checks installed consistency.
- No source files: verify extraction under `data/raw/`, or pass `--input-dir`.
- Changed source rejected: inspect current SHA-256 in run_log; obtain authority
  before supplying `--expected-sha256` and an opaque `--approval-reference`.
- Stale dashboard: stop the dashboard, rebuild analytics, then restart it.
- File lock: use one pipeline writer; DuckDB rejects competing process writers.
- The background dashboard started in this session stores its listener process
  ID in `data/dashboard.pid`. To stop it before rebuilding in PowerShell, use
  `Stop-Process -Id ([int](Get-Content data/dashboard.pid))`. For a dashboard
  started manually in a terminal, use Ctrl+C in that terminal.
- Blank compliance: missing policy or reference is intentional, never replace
  unavailable values with zero or invent rural classifications.
- New spelling: review the mapping proposal and transformation audit; use the
  explicit provisional option only for labelled exploration.
- Failed load/export: inspect fixed audit status/error codes. Raw data remains
  unchanged; an identical retry repairs exports after a committed load.
