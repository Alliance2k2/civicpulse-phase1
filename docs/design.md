# CivicPulse Release 1.0 design — proposed, not client-approved

## Architecture and execution

`data/raw/*.csv -> allowlisted source partitions -> deterministic ingestion
dispositions -> row validation and scope classification -> DuckDB dimensions,
facts and daily table -> shared parameterized measures -> Streamlit and reports`.

```mermaid
flowchart LR
    Raw[Unchanged local CSVs] --> Safe[Allowlisted source fields]
    Safe --> Audit[Version and row audits]
    Safe --> Checks[Validation and scope]
    Checks --> Rejects[Reason-coded exclusions]
    Checks --> Facts[DuckDB facts and dimensions]
    Facts --> Daily[Daily activity and backlog]
    Facts --> Parquet[Typed Parquet snapshots]
    Facts --> Measures[Shared measures]
    Measures --> App[Local dashboard]
    Measures --> Reports[Draft reports and review queries]
```

The original ZIP, extracted CSVs and PDFs remain unchanged and ignored. The ZIP
is not automatically extracted: supply the extracted monthly CSVs in `data/raw/`.
The loader discovers new `VUVL_dockets_YYYY_MM.csv` files without code changes.
Targets and unrelated references are excluded from monthly discovery.
`python -m civicpulse rebuild` loads available source partitions and rebuilds
the analytical tables. A clean output directory is supported with `--output-dir`.

DuckDB is the transactional working store (`data/civicpulse.duckdb`). Ingestion
exports are in `data/`; analytical Parquet snapshots are in `data/processed/`.
The dashboard queries materialized DuckDB facts; exported Parquet is portable
and independently readable by DuckDB/pandas. This avoids per-request file scans.
Snapshots are regenerated after committed table builds. A failed export does
not roll back an already committed database; an identical retry regenerates it.
Consumers must use a successfully completed build rather than partially copied
Parquet files. The dashboard detects changed source checksums and refuses stale
analytics until rebuilt. Run one writer at a time; stop the dashboard for writes.

## Ingestion, versions and transactions

`source_rows` retains only DOCKET_NO, LOGGED_AT, CLOSED_AT, NATURE, SUBDIVISION,
STATUS, FEEDER and CONS_CAT, plus source month and row number. Names and contact
numbers are discarded before Pandera, DuckDB, logs and Parquet.

The complaints ingestion key is DOCKET_NO. Analytical-equivalent source rows
collapse irrespective of channel. Conflicting analytical variants quarantine
the complete key; this conservative proposed rule is not client-approved.
Deterministic disposition uses source month and row number, never load order.
Every successful monthly partition satisfies read = loaded + set aside.

An unchanged source is an analytical no-op, but always creates a load attempt.
Replacing a month requires the current file checksum plus an opaque approval
reference. Previously superseded versions cannot overwrite current data. This
is an operator approval interface, not a substitute for client version authority.
There is no automatic row-level winner across conflicting monthly versions.
`source_versions` records accepted version transitions. Changes and full
reconciliation occur in a transaction; interruptions roll back pending changes.

`run_log` is the latest reconciled monthly summary. `load_attempts` is the
per-execution audit since this audit schema was introduced: STARTED, LOADED,
UNCHANGED, FAILED or EXPORT_FAILED. Earlier attempts are not reconstructed.
Legacy current checksums enter source_versions with unknown acceptance time,
approval and attempt left NULL. Counts
for completed/unchanged attempts describe that version's disposition at that
time; later reconciliations never rewrite historical attempts. Failed attempts
record rows traversed before failure as set aside from that attempt, not as
changes to an existing partition. Abrupt process death can leave STARTED rows;
these are unresolved attempts and are never falsely marked successful.

## Validation and scope

Canonical values and three exact timestamp formats are validated. Unknown
category/subdivision/status, impossible timestamps, closure-before-logging,
closed-without-time, open-with-closure, invalid identifiers, invalid feeders
and source-month mismatches produce reason codes. No August date shift is
assumed. Missing subdivisions become Unallocated under the confirmed BRD rule.

Scope classification (IN_SCOPE, OUT_OF_SCOPE, TEST, UNKNOWN) is recorded
separately from analytical disposition. Valid billing/new-connection records
are excluded, not described as invalid. TEST records are identified even when
another rule already rejects their docket. `quality_audit` accounts for every
source row; multi-reason `rejects` can have more rows than the source. Proposed
aliases require `--provisional-aliases`; field-level rule applications are kept
in `transformations`. Full codes are in validation.py and the data dictionary.

## Analytical schema and measures

See [data dictionary](data_dictionary.md). Natural dimension keys avoid fragile
surrogate mappings. The complaint fact grain is one valid in-scope unique
docket. Daily grain is date/category/subdivision, including zero activity.
Calendar coverage includes the baseline and all valid opening/closure dates.
Dates are source local wall time, with no guessed timezone conversion.

Historical backlog uses timestamps at an exclusive next-midnight cutoff,
including cohorts received before the selected period. Closure durations are
continuous elapsed hours. The same measures.py queries power the dashboard,
review evidence and findings. [Measure definitions](measure_definitions.md)
specify denominators, cutoffs, eligibility and rounding.

## Events and regulatory gates

No event grouping runs until an explicit window policy selects anchored or
successive 30-minute grouping. Missing-feeder records remain unassigned. An
event restoration timestamp is absent unless a fraction is explicitly supplied;
then it is the ceil(fraction * member count)-th closure. Event IDs derive from
sorted members and are reproducible for the same input set. An event spanning
multiple subdivisions is labelled Multiple, not assigned to a guessed owner.
Targets are used at event grain only when member targets agree. Event membership
can change when new neighbouring dockets arrive; published statements are frozen
separately. Provisional event exploration does not establish an approved rule.

Urban/rural classifications are supplied through an explicit policy, never
inferred from names, feeders or AG. Agricultural classification is separately
unset. The targets CSV is validated dynamically, including confirmed 4/24-hour
no-supply thresholds. Shutdown matches use feeder and [start,end) intervals.
An explicit complete shutdown source, restoration interpretation and policy
reference are required to enable regulatory eligibility. Percentages additionally
require a selected denominator. No such approvals were supplied for this build.

## Reporting, privacy and testing

Weekly reports reconcile carried backlog + logged - closed = pending. Monthly
drafts use received-month cohorts and historical month-end cutoffs. Local
statement snapshots are explicitly created with an immutable revision filename;
later loads never overwrite them. Revised publications require a new revision.
Reporting cohort and denominator remain proposed until the client confirms them.

The Streamlit app binds to localhost, shows six pages, caches aggregates by DB
modification time, and exposes safe CSV downloads. There is no authentication
or subdivision row-level access control; do not expose it to external users.
Production deployment requires an authenticated service and access controls.
No client data is included in source code, tests or Docker build context.

Tests use only synthetic data, including manual measure calculations, version
replay protection, transaction failures, event boundaries, shutdown intervals,
April/October report stability, privacy and dashboard rendering. CI runs pytest
on Python 3.11 and 3.13. Docker runtime, full browser/network latency, real storm-day
hand counts and the client's five-question walkthrough remain unverified.
## Acceptance status and outstanding approvals

The current implementation has been verified locally against synthetic test
data and available source evidence. Local verification does not constitute
client acceptance, production deployment approval or regulatory certification.

The following acceptance conditions remain dependent on external review or
additional evidence:

- Client confirmation of restoration-time interpretation, event grouping,
  event restoration fraction and reporting denominator.
- Approval of urban/rural and agricultural classifications.
- A complete and authoritative planned-shutdown source.
- Real storm-day event hand-count reconciliation.
- Client review of monthly statements and management findings.
- Client walkthrough and formal design approval.
- Runtime verification of Docker deployment and performance in the target
  environment.
- Authentication, subdivision-level authorization and approved hosting
  before any deployment beyond localhost.

The requirements traceability matrix records implementation evidence,
verification status and remaining actions for all 30 requirements and
10 acceptance conditions. The decision log records unresolved business
decisions and their approval dependencies.

No pending client decision should be treated as approved by virtue of its
technical implementation. Final acceptance requires review of the
outstanding conditions and explicit approval by the authorized stakeholders.
## Acceptance status and outstanding approvals

The current implementation has been verified locally against synthetic test
data and available source evidence. Local verification does not constitute
client acceptance, production deployment approval or regulatory certification.

The following acceptance conditions remain dependent on external review or
additional evidence:

- Client confirmation of restoration-time interpretation, event grouping,
  event restoration fraction and reporting denominator.
- Approval of urban/rural and agricultural classifications.
- A complete and authoritative planned-shutdown source.
- Real storm-day event hand-count reconciliation.
- Client review of monthly statements and management findings.
- Client walkthrough and formal design approval.
- Runtime verification of Docker deployment and performance in the target
  environment.
- Authentication, subdivision-level authorization and approved hosting
  before any deployment beyond localhost.

The requirements traceability matrix records implementation evidence,
verification status and remaining actions for all 30 requirements and
10 acceptance conditions. The decision log records unresolved business
decisions and their approval dependencies.

No pending client decision should be treated as approved by virtue of its
technical implementation. Final acceptance requires review of the
outstanding conditions and explicit approval by the authorized stakeholders.

## Complete DuckDB Table Schemas

### 1. Ingestion tables

| Table | Column | Data type |
|---|---|---|
| `source_rows` | month | VARCHAR |
| | row_no | BIGINT |
| | DOCKET_NO | VARCHAR |
| | LOGGED_AT | VARCHAR |
| | CLOSED_AT | VARCHAR |
| | NATURE | VARCHAR |
| | SUBDIVISION | VARCHAR |
| | STATUS | VARCHAR |
| | FEEDER | VARCHAR |
| | CONS_CAT | VARCHAR |
| `run_log` | month | VARCHAR |
| | file | VARCHAR |
| | sha256 | VARCHAR |
| | rows_read | BIGINT |
| | rows_loaded | BIGINT |
| | rows_set_aside | BIGINT |
| | seconds | DOUBLE |
| `structural_rejects` | month | VARCHAR |
| | row_no | BIGINT |
| | start_line | BIGINT |
| | end_line | BIGINT |
| | reason | VARCHAR |
| `load_attempts` | run_id | VARCHAR |
| | started_at | TIMESTAMPTZ |
| | finished_at | TIMESTAMPTZ |
| | month | VARCHAR |
| | file | VARCHAR |
| | sha256 | VARCHAR |
| | status | VARCHAR |
| | rows_read | BIGINT |
| | rows_loaded | BIGINT |
| | rows_set_aside | BIGINT |
| | seconds | DOUBLE |
| | error_code | VARCHAR |
| | approval_reference | VARCHAR |
| `source_versions` | month | VARCHAR |
| | sha256 | VARCHAR |
| | replaced_sha256 | VARCHAR |
| | approval_reference | VARCHAR |
| | run_id | VARCHAR |
| | accepted_at | TIMESTAMPTZ |
| `complaints` | DOCKET_NO | VARCHAR |
| | LOGGED_AT | VARCHAR |
| | CLOSED_AT | VARCHAR |
| | NATURE | VARCHAR |
| | SUBDIVISION | VARCHAR |
| | STATUS | VARCHAR |
| | FEEDER | VARCHAR |
| | CONS_CAT | VARCHAR |
| `conflicts` | DOCKET_NO | VARCHAR |
| `row_audit` | month | VARCHAR |
| | row_no | BIGINT |
| | DOCKET_NO | VARCHAR |
| | reason | VARCHAR |
### 2. Validation tables

| Table | Column | Data type |
|---|---|---|
| `validated_complaints` | docket_no | VARCHAR |
| | source_month | VARCHAR |
| | source_row | BIGINT |
| | opened_at | TIMESTAMP |
| | closed_at | TIMESTAMP |
| | category | VARCHAR |
| | subdivision | VARCHAR |
| | status | VARCHAR |
| | feeder | VARCHAR |
| | consumer_category | VARCHAR |
| | provisional | BOOLEAN |
| `quality_audit` | month | VARCHAR |
| | row_no | BIGINT |
| | disposition | VARCHAR |
| | reasons | VARCHAR |
| | provisional | BOOLEAN |
| | scope_classification | VARCHAR |
| `rejects` | reject_id | VARCHAR |
| | month | VARCHAR |
| | source_file | VARCHAR |
| | source_row | BIGINT |
| | docket_reference | VARCHAR |
| | reason_code | VARCHAR |
| | reason_description | VARCHAR |
| | disposition | VARCHAR |
| | build_id | VARCHAR |
| | rejected_at | TIMESTAMPTZ |
| `transformations` | month | VARCHAR |
| | row_no | BIGINT |
| | field | VARCHAR |
| | rule | VARCHAR |
| | provisional | BOOLEAN |
| `quality_flags` | month | VARCHAR |
| | row_no | BIGINT |
| | classification | VARCHAR |
| | warnings | VARCHAR |
| | clarification | VARCHAR |
| | analytical_eligible | BOOLEAN |
| `validation_mapping_audit` | version | VARCHAR |
| | status | VARCHAR |
| | approval_reference | VARCHAR |
| `data_quality_summary` | month | VARCHAR |
| | disposition | VARCHAR |
| | rows | BIGINT |
### 3. Dimension and reference tables

| Table | Column | Data type |
|---|---|---|
| `dim_category` | category | VARCHAR |
| `dim_subdivision` | subdivision | VARCHAR |
| | area | VARCHAR |
| `dim_calendar` | date | DATE |
| | year | BIGINT |
| | month | BIGINT |
| | year_month | VARCHAR |
| `dim_targets` | category | VARCHAR |
| | area | VARCHAR |
| | hours | DOUBLE |
| `planned_shutdowns` | feeder | VARCHAR |
| | start_at | TIMESTAMP |
| | end_at | TIMESTAMP |
| `analysis_settings` | compliance_ready | BOOLEAN |
| | agricultural_area | VARCHAR |

### 4. Analytical tables and event tables

| Table | Column | Data type |
|---|---|---|
| `fact_complaints` | docket_no | VARCHAR |
| | source_month | VARCHAR |
| | source_row | BIGINT |
| | opened_at | TIMESTAMP |
| | closed_at | TIMESTAMP |
| | category | VARCHAR |
| | subdivision | VARCHAR |
| | status | VARCHAR |
| | feeder | VARCHAR |
| | consumer_category | VARCHAR |
| | provisional | BOOLEAN |
| | area | VARCHAR |
| | planned_shutdown | BOOLEAN |
| | compliance_ready | BOOLEAN |
| | target_hours | DOUBLE |
| | closure_hours | DOUBLE |
| | performance_eligible | BOOLEAN |
| | within_standard | BOOLEAN |
| `daily_complaints` | date | DATE |
| | category | VARCHAR |
| | subdivision | VARCHAR |
| | opened | BIGINT |
| | closed | BIGINT |
| | end_of_day_backlog | HUGEINT |
| `docket_events` | docket_no | VARCHAR |
| | event_id | VARCHAR |
| | reason | VARCHAR |
| `fact_feeder_events` | event_id | VARCHAR |
| | opened_at | TIMESTAMP |
| | closed_at | TIMESTAMP |
| | category | VARCHAR |
| | subdivision | VARCHAR |
| | area | VARCHAR |
| | feeder | VARCHAR |
| | dockets | BIGINT |
| | closure_hours | DOUBLE |
| | target_hours | DOUBLE |
| | performance_eligible | BOOLEAN |
| | planned_shutdown | BOOLEAN |
| | provisional | BOOLEAN |
| | within_standard | BOOLEAN |

### 5. Warehouse audit and metadata tables

| Table | Column | Data type |
|---|---|---|
| `source_record_audit` | source_file | VARCHAR |
| | source_sha256 | VARCHAR |
| | month | VARCHAR |
| | row_no | BIGINT |
| | DOCKET_NO | VARCHAR |
| | reason | VARCHAR |
| | analytical_disposition | VARCHAR |
| | scope_classification | VARCHAR |
| | validation_reasons | VARCHAR |
| | provisional | BOOLEAN |
| `build_metadata` | report_json | VARCHAR |


## Reason catalogue

The following 18 reason codes are defined in `validation.REASONS`. Their descriptions correspond directly to the validation implementation.

| Reason code | Meaning |
|---|---|
| `MALFORMED_CSV_ROW` | CSV field count differs from the header; payload not copied. |
| `MISSING_KEY` | Docket identifier is missing. |
| `INVALID_KEY` | Docket identifier does not match the supplied VU identifier format. |
| `CONFLICTING_DUPLICATE` | Analytical fields disagree for the same docket. |
| `DUPLICATE_DOCKET` | Equivalent docket already retained once. |
| `INVALID_LOGGED_AT` | Logging timestamp is missing, impossible or unsupported. |
| `INVALID_CLOSED_AT` | Nonblank closure timestamp is impossible or unsupported. |
| `CLOSED_WITHOUT_TIME` | Closed status requires a valid closure timestamp. |
| `CLOSURE_BEFORE_LOGGING` | Closure is earlier than logging. |
| `OPEN_WITH_CLOSURE` | Nonclosed status has a closure timestamp; review reopening history. |
| `UNKNOWN_CATEGORY` | Category is not canonical; no approved mapping applied. |
| `UNKNOWN_SUBDIVISION` | Nonblank subdivision is not canonical. |
| `UNKNOWN_STATUS` | Status is not canonical. |
| `UNKNOWN_CONSUMER_CATEGORY` | Nonblank consumer classification is unrecognized. |
| `INVALID_FEEDER` | Nonblank feeder does not match the supplied feeder-code format. |
| `SOURCE_MONTH_MISMATCH` | Logged month differs from filename; no date shift was applied. |
| `TEST_RECORD` | TEST record is not a genuine docket. |
| `OUT_OF_SCOPE` | Billing or new connection is valid but outside analytical scope. |

`OUT_OF_SCOPE` and `TEST_RECORD` describe scope rather than structural failure. A row can receive one of these alongside a duplicate or date reason. Repeated reason rows must never be summed as unique rejected-source-row counts.