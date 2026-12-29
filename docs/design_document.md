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