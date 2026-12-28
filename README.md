# CivicPulse — Release 1.0

A local service analytics platform for the simulated Vidarbha Urja Vitaran Limited
engagement. It loads monthly dockets, accounts for every retained source row,
validates analytical eligibility, builds DuckDB/Parquet tables, and provides
shared measures, a Streamlit dashboard and reproducible draft reports.

**Status:** functional local implementation; client acceptance is pending.
Regulatory performance is unavailable under the default policy because the
client's classifications, restoration interpretation and complete planned-shutdown
list have not been supplied. Clerk closure time is labelled as a proxy.

## Streamlit Community Cloud demonstration

Deploy the fictional-data dashboard using
[these settings](docs/streamlit_cloud.md): repository
`Alliance2k2/civicpulse-phase1`, branch `feature/alliance-premium-dashboard`,
entry point `dashboard/public_demo.py`, Python 3.11, and no secrets.
Community Cloud is the selected host; account sign-in and live URL verification
remain pending. Client acceptance of the demonstration is a separate decision.

## Requirements and installation

Python 3.11+ and Git. The reviewed main baseline is `faa0e2e4`: PRs #2 and #3
were merged, with 96 tests passing on Python 3.11 and 3.13 in
[main CI](https://github.com/Alliance2k2/civicpulse-phase1/actions/runs/51047549047).
The release image and synthetic service passed
[hosted Linux Docker checks](https://github.com/Alliance2k2/civicpulse-phase1/actions/runs/52331148823).
Docker remains unavailable locally; private Compose deployment is unverified.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

The top-level dependencies are pinned to locally tested versions. The optional
`requirements-lock.txt` records the full installed Windows/Python 3.13 environment;
use `requirements.txt` for other platforms. On Linux/macOS use `.venv/bin/python`.

## Project layout

```text
civicpulse-phase1/                 # current workspace folder name may differ
|-- data/                         # ignored: local client inputs and outputs
|   |-- raw/
|   |   |-- VUVL_dockets_Nov25_Oct26.zip
|   |   |-- VUVL_dockets_YYYY_MM.csv
|   |   `-- VUVL_dockets_targets.csv
|   |-- processed/                # analytical Parquet snapshots
|   |-- reports/                  # draft HTML/CSV, frozen JSON and findings
|   `-- civicpulse.duckdb
|-- private_docs/                 # ignored confidential source documents
|   |-- VidarbhaUrja-BRD-v1.0.pdf
|   `-- VUVL_report_formats.pdf
|-- civicpulse/                   # ingestion, validation, warehouse, measures
|-- dashboard/app.py
|-- sql/                          # executed DDL and independent review queries
|-- tests/                        # entirely synthetic, no client files required
|-- docs/                         # engineering docs, coverage, decisions, guide
|-- scripts/                      # release evidence generator
|-- .github/workflows/ci.yml
|-- .streamlit/config.toml
|-- Dockerfile
|-- requirements.txt
|-- pytest.ini
|-- .dockerignore
`-- .gitignore
```

Extract the supplied archive into `data/raw/`. Keep original raw files unchanged.
The archive and PDFs already reside in the locations above on this machine.
Consumer names and contact numbers are discarded before downstream storage.
Neither `data/` nor `private_docs/` enters Git or the Docker build context.

## Rebuild and run

One command from the project root rebuilds the local warehouse and generates
profiling, draft layouts, review evidence, findings, a benchmark and privacy audit:

```powershell
.\.venv\Scripts\python.exe -m civicpulse rebuild
```

Then start the local dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

Open http://localhost:8501. The app binds to localhost. There is no authentication
or subdivision access control; external hosting requires both before deployment.
Stop the dashboard before writing to the database. Override its database with
`CIVICPULSE_DB` when needed. Query caches invalidate when the database changes.

Other commands:

```powershell
.\.venv\Scripts\python.exe -m civicpulse load --file data/raw/VUVL_dockets_2025_11.csv
.\.venv\Scripts\python.exe -m civicpulse load-all --input-dir data/raw
.\.venv\Scripts\python.exe -m civicpulse build
.\.venv\Scripts\python.exe -m civicpulse profile
.\.venv\Scripts\python.exe -m civicpulse review
.\.venv\Scripts\python.exe -m civicpulse benchmark
.\.venv\Scripts\python.exe -m civicpulse privacy
.\.venv\Scripts\python.exe -m civicpulse findings
.\.venv\Scripts\python.exe -m civicpulse statement --statement-month 2026-04
```

The original `python -m civicpulse` and `--month YYYY-MM` ingestion interface is
preserved. New monthly docket files are discovered dynamically. All commands
support `--input-dir` and `--output-dir` where relevant. `build` updates analytics
without loading sources. `rebuild` reconstructs derived tables from the current
supplied source versions; it never deletes approved version history or silently
replaces changed monthly inputs. A completely fresh output folder also works.

Identical reloads change no analytical rows but add an execution audit entry.
`run_log` is the current monthly summary; `load_attempts` records every execution.
Changed source versions require both `--expected-sha256 CURRENT_CHECKSUM` and
`--approval-reference OPAQUE_APPROVAL_ID` on a single-file/month load. Previously
superseded versions cannot replay over newer data. Do not supply an approval ID
without actual source authority. Conflicting cross-month dockets remain set aside.

The strict default does not guess spelling equivalences. Optional exploration:

```powershell
.\.venv\Scripts\python.exe -m civicpulse rebuild --output-dir data/exploratory --provisional-aliases --event-window anchored
```

That explicit exploratory choice is not an approved client rule. It records every
proposed mapping, excludes missing-feeder event assignments, and leaves event
restoration unavailable without an explicitly selected fraction. Use a policy JSON
based on [policy.example.json](docs/policy.example.json) only after decisions are
known; never invent classifications, shutdown rows, fractions or approvals.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_repeat_load.py -v -s
.\.venv\Scripts\python.exe -m pytest -v --junitxml=data/test-results.xml
.\.venv\Scripts\python.exe -m civicpulse --verify
.\.venv\Scripts\python.exe scripts/audit_git_privacy.py
.\.venv\Scripts\python.exe scripts/release_evidence.py
```

The dedicated repeat test prints two synthetic docket counts and verifies complete
analytical content equality. The baseline verifier checks all twelve real months
in chronological, reverse and seeded random order, then repeats the files. Tests
cover corrections, rollback, every implemented validation rule, manual measures,
events, shutdowns, historical reports, privacy and all six dashboard pages.
GitHub Actions runs the synthetic suite without client data.

## Docker (runtime verification pending)

```powershell
docker build -t civicpulse .
docker run --rm -v "${PWD}/data/raw:/input:ro" -v civicpulse-data:/app/data civicpulse
docker run --rm -p 127.0.0.1:8501:8501 -v civicpulse-data:/app/data civicpulse python -m streamlit run dashboard/app.py --server.address=0.0.0.0
```

The image runs as a nonroot user and copies only explicitly listed source/config
folders. It contains no raw files or confidential PDFs. Mounted source data is
read-only; outputs persist in the named volume.

## Evidence and remaining dependencies

Week 4 release checks and private deliverables:

```powershell
.\.venv\Scripts\python.exe -m civicpulse findings
.\.venv\Scripts\python.exe scripts/verify_reproducibility.py
.\.venv\Scripts\python.exe scripts/verify_dashboard_release.py
.\.venv\Scripts\python.exe scripts/audit_git_privacy.py
.\.venv\Scripts\python.exe scripts/release_candidate.py
.\.venv\Scripts\python.exe scripts/week4_release_report.py
```

The management PDF is generated at `data/reports/management_findings.pdf`, with
Markdown source, four static chart images, CSVs and bound SQL/results alongside.
The report cannot supply final rural/urban compliance without client inputs.
`data/week4/submission/` is the ignored local submission package. It is not a
published release. The readiness report distinguishes local verification,
missing approvals, unverified Docker/hosting and the uncreated release tag.
See [change control](docs/change_request_log.md), [demo script](docs/demo_video_script.md),
[feedback script](docs/feedback_video_script.md), [rehearsal guide](docs/final_rehearsal_guide.md)
and [private deployment preparation](docs/deployment_readiness.md).

The reproducibility check creates a fresh isolated virtual environment on this
same host, installs pinned requirements, runs two complete rebuilds and compares
deterministic analytical tables. It records execution times and exit codes.
It does not claim a new physical machine or Docker execution. Retry/failure logs
remain under `data/week4/repro/` and `data/week4/reproducibility_initial_failure.json`.
The source manifest is a working-tree snapshot; `--tag` refuses uncommitted
changes or missing author identity so it cannot tag the obsolete starter commit.

- [Release delivery report](docs/delivery_report.md) (generated locally; ignored)
- [Requirements and acceptance coverage](docs/requirements_traceability.md)
- [Design](docs/design_document.md), [data dictionary](docs/data_dictionary.md)
- [Measure definitions](docs/measure_definitions.md), [decision log](docs/decision_log.md)
- [Data quality report](docs/data_quality_report.md) (generated locally; ignored), [presentation guide](docs/presentation_guide.md)
- [Release notes](RELEASE_NOTES.md)

The shutdown list, November 2026 source, six BRD answers and client change requests
were not supplied. Spellings, event windows, restoration fractions, percentage
cohorts and correction authority still need agreement. Final rural/urban findings,
real storm-day/month hand checks, authenticated deployment, Docker execution and
the client walkthrough are not claimed complete. No client materials have been
published and repository visibility has not been changed.
## Alliance's independent complete implementation

The current team agreement supplied by Irigenera Alliance is that every member
builds an independent complete implementation for comparison. This candidate is
on `feature/alliance-premium-dashboard`, based on reviewed main. The historical
allocation below is preserved; it does not restrict this independent branch or
transfer authorship of teammates' earlier work.

The candidate adds a premium dark operations dashboard, responsive layouts, monthly
closure quantiles with sample sizes, complaint composition, coverage disclosures
and source-month quality monitoring. All added statistics live in the central
measures module. No client classifications or restoration rules are invented.

Run the fictional demonstration separately:

```powershell
python -m streamlit run dashboard/public_demo.py --server.port=8504
```

This localhost URL is not a live submission. Public hosting requires explicit
authorization; assessor acceptance of a synthetic demo is not confirmed.

See [comparison framework](docs/implementation_comparison.md),
[premium dashboard delivery notes](docs/premium_dashboard.md),
[acceptance matrix](docs/acceptance_matrix.md),
[deployment modes](docs/deployment_readiness.md) and
[complete viva guide](docs/complete_viva_guide.md).
Private final reports, genuine browser screenshots and execution receipts are
generated under ignored `data/final_release/`.

## Validation and data quality contribution

The focused R4–R7 audit, compatibility contract and mapping approval process are
documented in [validation_quality_audit.md](docs/validation_quality_audit.md).
The [learning guide](docs/validation_learning_guide.md) explains the functions,
tests, 15 technical questions and five coding exercises.

Generate private evidence without replacing the shared warehouse:

```powershell
python -m civicpulse.quality_report --input-dir data/raw --output-dir data/validation_quality
```

All client results remain under ignored `data/`. The existing loader is strict
by default; `--quarantine-malformed` opts into safe field-count quarantine.
Proposed mappings are never treated as approved client decisions.
Share the repository with your teammates through GitHub repository settings.

# Team Responsibilities

## Project: CivicPulse

The project responsibilities have been divided among four team members across six functional roles.

### Team Allocation

| S.No. | Role | Responsibility | Assigned Member | Confirmation |
|---|---|---|---|---|
| 1 | Loader | Source data ingestion and loading | Jean Habineza| Pending |
| 2 | Checks | Data validation and quality checks | Alliance | Confirmed |
| 3 | Warehouse | DuckDB schema and data storage | Anjali | Confirmed |
| 4 | Measures | KPI calculations and business metrics | Anjali | Confirmed |
| 5 | Dashboard | Data visualisation and dashboard development | Brajesh | Pending |
| 6 | Report | Analytical reporting and documentation | Anjali | Confirmed |

### Role Descriptions

**1. Loader**
- Handle source data ingestion.
- Load incoming datasets into the pipeline.
- Ensure data is available for subsequent processing.

**2. Checks**
- Perform data quality checks.
- Identify invalid and incomplete records.
- Define validation rules and reason codes.

**3. Warehouse**
- Design DuckDB database tables.
- Manage structured data storage.
- Define table relationships and schemas.

**4. Measures**
- Define business KPIs.
- Develop SQL-based calculations.
- Ensure metrics follow the agreed business requirements.

**5. Dashboard**
- Develop data visualisations.
- Present important business metrics.
- Make analytical results easy to understand.

**6. Report**
- Prepare analytical reports.
- Document findings and observations.
- Communicate project outcomes.

### Team Agreement

Each team member is expected to confirm their assigned responsibility in the team communication channel.

The responsibility allocation will be reviewed and updated if the team agrees to any changes.
