# Complete implementation: practical viva guide

Irigenera Alliance's independent candidate preserves the reviewed shared
implementation. Explain the existing authorship and identify actual additions;
do not claim teammates' original commits as your own. The validation learning
guide contains the detailed original function/test walkthrough.

## Twenty questions with answers

1. **How do the twelve files enter Python?** monthly_files validates filenames;
   load reads and hashes exact bytes; read_records parses strict CSV and selects
   eight analytical fields. Names and contact values are discarded.
2. **What is profiling?** Independently counting missing values, formats, invalid
   values, duplicates and contradictions before interpretation. Counts are by
   source month and can overlap; profiling does not approve corrections.
3. **Why use Pandera?** It enforces the structural string-column schema. Business
   checks still need Python rules for dates, categories, status and temporal sense.
4. **How are malformed records handled?** Wrong-width records with reliable CSV
   boundaries can be quarantined opt-in. Broken quoting/encoding fails the file.
   Metadata preserves logical row/physical lines, never shifted personal cells.
5. **What differs between a duplicate and conflict?** Equivalent analytical fields
   for the same key retain one deterministic docket. Different analytical variants
   quarantine the complete key until authority is confirmed.
6. **What is idempotency here?** Identical reloads leave analytical content/counts
   unchanged while adding an execution attempt. Corrections require an explicit
   current-checksum and approval-reference gate.
7. **How are rejects traced?** Each source-row/reason has a deterministic ID from
   source checksum, logical row and fixed reason. Raw recovery uses source lineage.
8. **How do mappings become approved?** An externally approved version/reference
   is declared in policy. Proposed mappings require opt-in and remain provisional.
   Software validates the declaration but cannot authenticate business approval.
9. **How does reconciliation work?** Per source partition, rows_read equals
   ingestion rows_loaded plus rows_set_aside. Analytical eligibility is separate.
10. **How is privacy maintained?** Allowlisted fields, no raw reject payload,
    aggregate-only UI, ignored data/secrets, synthetic public isolation, and
    known-value audits. These checks are scoped, not universal anonymization proof.
11. **Why DuckDB and Parquet?** DuckDB provides transactional local SQL tables;
    typed Parquet snapshots support portable inspection. One writer publishes a
    build, and dashboard connections are read-only.
12. **Why central measures?** One authoritative definition prevents inconsistent
    dashboard/report KPIs. Queries parameterize values and keep historical cutoffs.
13. **How is historical backlog computed?** All earlier loaded cohorts opened
    before the exclusive end cutoff and not closed before it contribute. It is
    not simply received minus closed within the current received cohort.
14. **Why median and P90?** Closure times are skewed. The median describes the
    middle observed closure and continuous P90 the upper tail. Open dockets are
    not zero durations; sample sizes and right censoring must be disclosed.
15. **Why not average subdivision medians?** A median/P90 of pooled observations
    cannot generally be reconstructed by averaging subgroup quantiles. Query the
    individual durations or report each subgroup separately.
16. **How is growth calculated?** Current minus previous, divided by previous,
    times 100. Prior intervals must be fully loaded; zero denominators yield
    unavailable, not infinity or fabricated growth.
17. **Can closure prove restoration?** No. Clerk closure is a proxy until the
    client confirms its meaning. Unknown area/shutdown rules also block final
    compliance and the rural/urban gap conclusion.
18. **Why distinguish docket and event cohorts?** One feeder fault may cause many
    calls. Explicit grouping reduces those calls to events; missing feeders and
    boundary-spanning groups prevent assuming the two cohorts are identical.
19. **How is dashboard performance verified?** Page-specific caches use the DB
    modification time. Measure actual rendered browser navigation/filter changes,
    not only SQL time; report cold-start and warm response separately.
20. **What do pytest and CI establish?** Synthetic independent fixtures check
    invariants and regressions on supported Python versions. Passing tests do not
    prove client acceptance, a private authorized deployment or genuine approvals.

## Ten small coding exercises

1. Parse the three supported date formats and reject an impossible date. Add a
   blank/whitespace case without inventing a timestamp.
2. Write a synthetic CSV with one extra-cell row and one quoted multiline field.
   Assert source rows/line references, quarantine and rollback behaviour.
3. Construct one equivalent duplicate and one conflicting key; prove load-order
   invariance without selecting a guessed conflict winner.
4. Add a proposed category mapping, then a synthetic approved reference. Verify
   strict/provisional outcomes, transformations and unchanged source strings.
5. Query per-month read/loaded/set-aside counts and separately count distinct
   analytical exclusions versus reason occurrences.
6. Build a hand-counted historical backlog fixture with an earlier-month open
   docket and a closure exactly at the exclusive cutoff.
7. Calculate median and P90 from observed durations and compare DuckDB's values;
   include an open record that must not become a zero.
8. Test a 50% received-volume increase, zero prior count and an unloaded prior
   interval using previous_period_change.
9. Use AppTest to change dates, subdivision, overview section and reset filters.
   Compare displayed Received with an independent parameterized SQL count.
10. Render a printable monthly statement with an unsafe period string. Confirm
    HTML escaping, official column order, unavailable values and no implied approval.

Practise on synthetic fixtures. Explain the business rule first, then trace its
inputs, Python/SQL logic, output and associated test. Use actual executed evidence
when demonstrating; never memorize a count that can change with policy or dates.
