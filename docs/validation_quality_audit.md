# Validation quality audit and integration handoff

Author: Irigenera Alliance. Proposed responsibility: validation and data quality,
pending team confirmation. Baseline: `26a9fff5b3bd7d3c12e221a6ff7607b98c3ebec5`.
Scope: BRD R4–R7. No client mappings or correction decisions were supplied.

## Audit findings

The original loader allowlisted eight analytical fields, retained source hashes,
handled equivalent and conflicting keys deterministically, guarded corrected
versions, logged executions and reconciled accepted monthly partitions. Validation
checked timestamp formats/order, categories, subdivisions, statuses, identifiers,
feeders, classifications, TEST and out-of-scope categories. Missing subdivision
already became Unallocated under the BRD. Warehouse builds were transactional;
the validation command already worked in a separate in-memory database.

The gaps were incomplete monthly profiling, unversioned proposed aliases, no
separate warning/clarification classification and file-wide rejection for safely
recoverable CSV width errors. Existing ingestion dispositions did not distinguish
duplicates from conflicts at the analytical classification level. The original
BRD was read in full, including section 7.2, rules 1/4–7/9–10 and Annexure A.3.
All supplied monthly files were independently read; no sample-only inference was
used. Client results remain in ignored private evidence.

## Additive integration contract

Existing `validate(con, policy)`, `profile(root, output)`, policy defaults,
validated_complaints schema, quality_audit schema, transformation schema,
reason catalogue entries and warehouse/measures/dashboard entry points remain.
No warehouse, measures, event or dashboard implementation is edited. Existing
disposition strings remain stable; use the new quality_flags table for detail.

| New output | Purpose | Counting rule |
|---|---|---|
| quality_flags | primary classification; independent warnings and clarification flags | one row per source row; classification counts partition input |
| validation_mapping_audit | mapping version, declared approval status/reference | zero or one registry metadata row per validation |
| structural_rejects | month, logical row, physical line interval, fixed reason | recoverable width failures only; no cells or raw payload |
| profile.json + monthly_profile.csv | independent raw-row monthly checks and source checksums | overlapping check counts; do not sum as exclusions |
| completeness.csv | missing counts by column/month and denominator | malformed-width rows excluded from per-cell denominator |

The new database tables are queryable after a build. The existing warehouse
Parquet export list is unchanged; new tables are not automatically exported.
Downstream developers should agree any new Parquet or interface requirement in
review. No team approval is claimed and no teammates' branches were modified.

Primary classifications are ELIGIBLE, INVALID, DUPLICATE, CONFLICTING,
OUT_OF_SCOPE, TEST and CLIENT_CLARIFICATION. Ingestion failures/duplicates take
precedence, then clarification, then ordinary validation/scope disposition.
The independent scope flag remains available even when a TEST row also fails a
date rule. Clarification flags never override a hard error to admit a record.
Missing feeder or consumer classification is a coverage warning, not automatic
exclusion from docket counts. Blank subdivision remains Unallocated.
Empty or whitespace-only subdivision/feeder/classification values represent
absence; original strings remain in source_rows. Nonblank strings are never
trimmed into canonical values. Profiling uses the same missing-cell definition.

`rows_read = rows_loaded + rows_set_aside` applies to ingestion partitions, not
eligible analytical records. Each source row also has exactly one quality_audit
and quality_flags row. A source row may have multiple reject reasons; do not
sum reason occurrences as unique excluded rows. Retained duplicates are selected
by source month and row number, independent of load order. Conflicts compare the
original eight strings conservatively, including timestamp spelling; normalization
does not select a winner.

## CSV structure policy

The default loader still rejects malformed files. The additive keyword
`quarantine_malformed=True` or CLI `--quarantine-malformed` opts into quarantine
of records with a known CSV boundary but the wrong number of cells. Strict CSV
parsing supports quoted multiline records. Line intervals are physical, and
source_row is a one-based logical record excluding the header.

Quarantined records retain only blank analytical placeholders in source_rows
and metadata in structural_rejects. They have exactly the MALFORMED_CSV_ROW
reason, never invented category/date failures from placeholder cells. Raw
recovery uses the original file checksum and row/line references. Payloads are
not copied because a shifted cell could contain a name or telephone number.

Missing/duplicate headers, bad UTF-8 and ambiguous/broken quoting abort the file.
CSV_STRUCTURE_FAILED or CSV_ENCODING_FAILED identifies the attempt-level
failure. Parsed-prefix counts in a failed attempt are diagnostic, not total-file
counts or an accepted monthly reconciliation. Prior monthly content remains;
source rows, structural metadata, source version and summary commit together.
Replaying identical bytes is a no-op even if the caller changes parsing flags;
operational policy changes require a separately reviewed rebuild/migration.

## Versioned mapping governance

Supply `validation_mappings` in the existing JSON policy. See
[the proposed schema example](validation_mappings.proposed.example.json).
It is a proposal, not an actual approved client registry. Registry metadata:

- `version`: opaque version identifier; issue a new version for every decision.
- `status`: `proposed` or `approved`.
- `approval_reference`: external opaque decision ID, mandatory for approved rules.
- `category` and `subdivision`: source-to-canonical mapping objects.

Strict validation applies only declared approved rules. The operator must verify
the approval reference against an actual client decision; the program cannot
authenticate business approval. Proposed rules require the existing exploratory
opt-in and remain provisional. Legacy proposed aliases retain their opt-in
behaviour. Approved entries take precedence; canonical values cannot be remapped
to another canonical value. Status case normalization remains provisional only.
There is no date correction or authoritative conflicting-key winner rule.
Transformations include approval class and registry version in `rule`, while
source_rows retains original strings. Registry status/reference is separately
auditable. Mapping metadata is descriptive, not cryptographic attestation.

## Reproduction

```powershell
.venv\Scripts\python.exe -m civicpulse.quality_report --input-dir data/raw --output-dir data/validation_quality
.venv\Scripts\python.exe -m pytest -v --junitxml=data/validation_quality/full-tests.xml
```

The evidence generator works in its own evidence_database; it does not replace
the team's warehouse. PDF/Markdown reports, per-month reason counts and limited
source-reference examples, completeness, classifications, warnings, SQL queries,
source hashes and artifact hashes stay under ignored data/. The PDF has all ten
requested report sections. Replaying queries.sql against the evidence database
reproduces analytical tables; rerunning profile reproduces independent raw-file
statistics. Full exact duplicates compare all columns in memory only. Consumer
name/contact column labels may appear in completeness, but their values never do.
Known categorical values are allowlisted; unexpected values are masked.

The manifest verifies raw bytes unchanged and repeat validation deterministic.
Privacy evidence covers known source personal values and forbidden columns;
it cannot establish safety against arbitrary transformed values or external data
linkage. Validation evidence and source review are not client acceptance.

## Review requested before adoption

Warehouse and dashboard owners should review classification precedence, missing
data warnings and any desired export additions. Loader owner should review the
opt-in quarantine policy and physical/logical row references. The team should
confirm Irigenera Alliance's proposed responsibility. The client must approve
aliases, August interpretation, reopened/conflicting docket authority, restoration
meaning, mixed/agricultural area classification, feeder/event rules and shutdown
completeness before final regulatory conclusions. No merge or approval is implied.
