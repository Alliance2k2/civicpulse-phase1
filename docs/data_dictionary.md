# Data dictionary and rule catalogue

Grains and keys are application-validated except the primary/unique constraints
explicitly noted. No consumer name/contact column is allowed downstream.

| Table | Grain / key | Main fields and lineage | Nullability and relationships |
|---|---|---|---|
| source_rows | One source row; PRIMARY KEY(month,row_no) | Eight allowlisted source strings; source month and 1-based CSV row (excluding header) | Raw empty strings retained; joins run_log by month |
| run_log | One current month; PRIMARY KEY(month) | file, SHA-256, rows_read/loaded/set_aside BIGINT, seconds DOUBLE | Current reconciled partition; not execution history |
| load_attempts | One execution; PRIMARY KEY(run_id) | UTC start/end timestamps, filename/month/checksum, status, counts, seconds, fixed error_code, approval_reference | Invalid filenames are not persisted; unfinished attempts have no finished_at |
| source_versions | Accepted source version; PRIMARY KEY(month,sha256) | previous checksum, approval ID, accepting attempt and timestamp | First/legacy version may have null predecessor/attempt |
| complaints | One ingestion docket; PRIMARY KEY(DOCKET_NO) | Eight source strings, unique after exact analytical reconciliation | Not validated or scope-filtered; do not use for business measures |
| conflicts | One conflicting key | DOCKET_NO | Whole key quarantined pending authority rule |
| row_audit | One source row (month,row_no) | DOCKET_NO, ingestion reason | LOADED or duplicate/conflict/missing key; retains every source row |
| quality_audit | One source row (month,row_no) | analytical disposition, scope classification, reasons, provisional BOOLEAN | One row even if multiple failures; empty reason string for eligible rows |
| quality_flags | One source row (month,row_no) | classification, warnings, clarification, analytical_eligible | Additive detail; existing quality_audit schema unchanged; flags can overlap |
| validation_mapping_audit | Zero or one registry declaration | version, status, approval_reference | Approved means externally referenced declaration, not software-authenticated client approval |
| structural_rejects | One recoverable malformed CSV record; PRIMARY KEY(month,row_no) | start_line, end_line, fixed reason | Opt-in only; original payload stays in raw; blank source_rows placeholder retains identity |
| source_record_audit | One source row | Source filename/checksum, ingestion and analytical dispositions, scope and provisional flags | Joins row_audit/quality_audit/run_log |
| rejects | One source-row/reason combination; deterministic reject_id | source_file/row, month, safe docket_reference, reason code/description, disposition, build_id/rejected_at | Missing/invalid identifiers have NULL references; no raw row payload |
| transformations | One applied field rule per source row | month,row_no,field,rule,provisional | Proposed aliases only; original remains in source_rows |
| data_quality_summary | month/disposition | Count of source rows | Counts reconcile to quality_audit, not reason-row totals |
| validated_complaints | One valid in-scope docket | Typed source dates TIMESTAMP; category/subdivision/status strings; source lineage | closed_at, feeder and consumer_category may be NULL |
| dim_category | One canonical category | category VARCHAR natural key | Six categories; targets source |
| dim_subdivision | One canonical subdivision | subdivision VARCHAR key; area URBAN/RURAL/UNKNOWN | Fourteen subdivisions plus Unallocated; policy supplies classifications |
| dim_calendar | One date | date DATE key; year/month integers; year_month VARCHAR | Baseline plus opening/closure dates; no missing days |
| dim_targets | category/area | hours DOUBLE | Positive finite values; exactly one urban and rural target per category |
| planned_shutdowns | One feeder/start/end interval | feeder VARCHAR, start_at/end_at TIMESTAMP | Nonblank validated feeder; start < end; source may be absent |
| analysis_settings | One build-policy row | compliance_ready BOOLEAN, agricultural_area VARCHAR | UNKNOWN when unconfirmed |
| fact_complaints | One valid in-scope docket; UNIQUE docket_no index | opened_at, closed_at, category, subdivision, area, feeder, consumer_category, closure_hours, target_hours, planned_shutdown, performance_eligible, within_standard | Fact dimension membership tested; closed/time/target/within flags nullable when unresolved |
| daily_complaints | date/category/subdivision | opened/closed counts and cumulative end_of_day_backlog | Zero rows of activity represented; all earlier loaded cohorts included |
| docket_events | One no-supply docket | docket_no,event_id,reason | Event NULL for missing feeder/unresolved window |
| fact_feeder_events | One explicitly grouped feeder event | event_id, opened_at, closed_at, area/subdivision, dockets, closure_hours, target_hours, eligibility/planned/provisional/within flags | Restoration absent without explicit fraction; Multiple subdivision allowed |
| build_metadata | One build | report_json VARCHAR | Includes policy, source checksums, validation counts, event availability and build ID |

Natural dimension membership is verified in tests rather than enforced by foreign
keys during replacement builds. Daily and fact tables are transactionally rebuilt.
Exports have the same schema in `data/processed/*.parquet`.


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

## Table creation and build ownership

Warehouse tables are created across the ingestion, validation and analytical
build stages.

| Stage | Implementation | Tables |
|---|---|---|
| Ingestion | `civicpulse/loader.py` | source_rows, run_log, load_attempts, source_versions, structural_rejects, complaints, conflicts, row_audit |
| Validation | `civicpulse/validation.py` | validated_complaints, quality_audit, rejects, transformations, quality_flags, validation_mapping_audit, data_quality_summary |
| Warehouse preparation | `civicpulse/warehouse.py` | source_record_audit, planned_shutdowns, analysis_settings, build_metadata |
| Dimensions | `sql/02_dimensions.sql` | dim_category, dim_subdivision, dim_targets |
| Calendar | `sql/01_schema.sql` | dim_calendar |
| Analytical facts | `sql/03_fact_complaints.sql` | fact_complaints |
| Daily aggregation | `sql/04_daily_complaints.sql` | daily_complaints |
| Feeder events | `civicpulse/events.py`, `sql/05_feeder_events.sql` | docket_events, fact_feeder_events |

The analytical build validates loaded source data, rebuilds analytical
tables transactionally, creates event outputs and records build metadata.
Selected tables are subsequently exported to Parquet under
`data/processed/`.
The analytical build validates loaded source data, rebuilds analytical
tables transactionally, creates event outputs and records build metadata.
Selected tables are subsequently exported to Parquet under
`data/processed/`.

## Complete DuckDB Column Inventory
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