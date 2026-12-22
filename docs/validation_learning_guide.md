# Validation implementation learning guide

Prepared for Irigenera Alliance. Proposed team responsibility remains pending
confirmation. Use synthetic fixtures when practising; never paste client rows.

## Follow one record through the pipeline

1. `monthly_files` discovers a correctly named export. `load` hashes the exact
   bytes it will parse. Changed months need the current checksum and approval ID.
2. `read_records` checks the header and CSV boundaries. A recoverable width error
   is quarantined only when explicitly enabled. Unknown cell alignment is never
   guessed. Broken quoting or encoding fails the complete file.
3. `load` selects eight analytical columns, registers a typed Pandera frame and
   writes the partition inside a transaction. A malformed placeholder contains
   no source values. Physical line metadata is stored separately.
4. `rebuild` identifies all analytical variants for each key. Equivalent channels
   contribute one docket. All occurrences of a conflicting key are set aside.
   It assigns one ingestion reason to each row and reconciles each month.
5. `validate` checks original source rows, applies only permitted mappings, parses
   dates and checks values, temporal sense, scope and status consistency.
6. Each row gets its existing disposition, a detailed primary classification,
   independent coverage/clarification flags and zero or more reason records.
   A missing subdivision becomes Unallocated; missing feeder is not an invented
   feeder assignment. Only ELIGIBLE records enter validated_complaints.
7. The warehouse consumes the existing typed records. Restoration interpretation,
   area classifications, event rules and shutdown completeness remain separate
   policy decisions. Quality warnings explain limitations to downstream owners.
8. `profile` checks original files independently. `generate` builds an isolated
   evidence database, revalidates deterministically, exports aggregate evidence,
   verifies hashes and renders the private report.

## Important functions

| Function | Purpose and inputs | Outputs and business rule | Python logic and error handling | Tests |
|---|---|---|---|---|
| read_records(payload, quarantine_malformed=False) | Parse UTF-8 bytes with optional BOM | header and logical/physical row metadata; preserve every record boundary | csv.reader(strict=True); compare width; blank unsafe cells; raise CSVStructureError or csv.Error for file failure | test_width_failure_quarantine_is_opt_in_private_traceable_and_repeat_safe; test_broken_quote_is_file_failure_even_in_quarantine_mode; test_multiline_record_has_correct_logical_and_physical_references |
| load(path, output, ...) | Accept one source version | attempt ID; atomic source partition/log/version/reject metadata | checksum gate; Pandera type schema; BEGIN/COMMIT or ROLLBACK; fixed failure codes rather than exception payloads | tests/test_ingestion_safety.py; test_structural_quarantine_rolls_back_with_partition |
| rebuild(con) | Reconcile all retained source partitions | complaints, conflicts, row_audit and reconciled logs | DISTINCT eight fields; group variants; deterministic row_number; structural failures take precedence | test_random_order_and_repeat_all_preserve_conflicts_and_duplicates; test_conflicts_duplicates_scope_and_clarification_are_separate |
| check_registry(registry) | Validate declared mapping configuration | None on success; approved reference required | check exact keys, allowed states, identifier formats and canonical destinations; forbid reassigning canonical values; raise ValueError before validation writes | test_approved_registry_rejects_missing_reference_or_invalid_rules |
| parse_timestamp(value) | Parse one source timestamp | datetime or None for empty/whitespace-only string | try three explicit formats; ValueError for nonblank unsupported/impossible dates; never shift dates | test_three_timestamp_formats; test_impossible_or_unknown_timestamp_fails; test_empty_or_whitespace_timestamp_is_missing_without_guessing_a_date |
| validate(con, policy) | Apply row-level business checks to ingestion tables | result counts; typed valid records; audits/rejects/transformations/flags | iterate deterministically; collect independent reasons; hash source checksum/row/reason; cast output frames; caller's warehouse transaction protects publication | tests/test_validation.py; test_versioned_mappings_preserve_raw_and_separate_approval; test_missing_fields_warn_without_dropping_unallocated |
| check(output, policy) | Validate without modifying an existing warehouse | private JSON summary including classification and reconciliation | open read-only source; copy three tables to in-memory DuckDB; validate there; database failures propagate to sanitized CLI | test_validation_and_reject_identifiers_are_deterministic_and_check_is_isolated; tests/test_workflow_interface.py |
| profile(root, output) | Independently audit every raw file | aggregate JSON plus monthly/completeness CSVs | Counters for missing cells, formats, statuses and duplicates; sets for analytical variants; mask unexpected category values; broken structure prevents misleading partial evidence | test_independent_profile_reports_completeness_conflicts_and_august_without_pii |
| generate(root, output) / render(...) | Reproduce ten-section private report | evidence, SQL, aggregate CSVs, Markdown/PDF and hashes | require ignored data path; isolate DB; assert reconciliation/determinism/raw hashes; render only fixed text and safe aggregates; CLI prints exception class only | test_private_report_replays_queries_preserves_raw_and_has_no_personal_values; test_client_report_refuses_public_output_directory |

Missing values and invalid values differ: an empty CLOSED_AT is expected when
OPEN, but CLOSED without a valid time fails. A parseable closure earlier than
logging fails even though both timestamps are individually valid. Profile counts
use raw rows, so a duplicate can contribute to several checks. Classification
counts partition rows; reason counts do not. Ingestion retention does not imply
analytical or regulatory eligibility.

## Fifteen technical questions

1. Why does Pandera's string schema alone not satisfy BRD R4?
2. How does strict CSV parsing differ from checking field count?
3. Why is it unsafe to recover a broken quoted record by splitting on newline?
4. What is the difference between a logical source row and a physical line?
5. Why do malformed placeholders contain no parsed cells?
6. How does the loader distinguish channel duplicates from analytical conflicts?
7. Why does selecting the first conflicting row invent a business decision?
8. What does deterministic duplicate selection depend on?
9. What is the difference between ingestion disposition and analytical eligibility?
10. Why can reason counts exceed the number of source rows?
11. Why does a blank subdivision remain eligible while an unknown one fails?
12. Why is a missing feeder a coverage warning rather than automatic exclusion?
13. How are proposed and approved mappings applied and audited differently?
14. Why do four month mismatches not prove all August timestamps need shifting?
15. What do checksum, repeat-validation and known-value privacy tests establish,
    and what do they leave unproved?

## Five practical coding exercises

1. Add a synthetic category alias to a proposed registry. Demonstrate strict
   exclusion and provisional inclusion, then switch to a synthetic approved
   reference and prove original source values remain unchanged.
2. Write a CSV containing a quoted multiline field and one extra-cell record.
   Assert logical row and physical line references, default failure and opt-in
   quarantine, with no unsafe source values in derived tables.
3. Add parametrized tests for missing logging time, impossible closure time,
   closure before logging and OPEN with closure. Explain each expected reason.
4. Construct two equivalent rows and two conflicting rows for another key across
   two months. Load forward and reverse; prove equal snapshots and monthly
   reconciliation. Do not resolve the conflict without a business rule.
5. Query reason occurrences versus distinct excluded source rows and calculate
   missing-feeder coverage among eligible NO SUPPLY records. Explain why these
   denominators differ. Save only aggregates under ignored data/.
