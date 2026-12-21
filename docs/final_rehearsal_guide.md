# Irigenera Alliance — final presentation rehearsal

Primary assignment: foundation verification, monthly ingestion and repeat-load
testing. The initial repository and loader existed before this work. Explain the
extensions accurately: dynamic discovery, attempt audits, guarded replacements,
failure recovery and a repeat test. Additional local modules were authorized by
the user; that is not evidence of a formal team allocation or client approval.

## Twenty-five likely technical questions

1. **What does the pipeline take as input?** Unchanged monthly CSVs and targets
   under data/raw; optional explicit policy and shutdown reference files.
2. **How are monthly files discovered?** Strict filename matching for valid
   YYYY_MM docket exports; targets and unrelated files are excluded.
3. **Can a new month load without a code edit?** Discovery is dynamic; the fixed
   twelve-month acceptance verifier deliberately remains a baseline check.
4. **What is the source grain?** One retained source row identified by month and
   one-based CSV row number, excluding the header.
5. **What is the ingestion key?** DOCKET_NO; analytical-equivalent duplicates
   collapse, while conflicting variants are quarantined under a proposed policy.
6. **Why is channel excluded from identity?** The BRD says two modes for the same
   complaint represent one docket; original files still preserve channel data.
7. **What is idempotency?** Identical source versions and rules produce the same
   analytical rows after repeated loading; execution audits may grow.
8. **Why compare more than counts?** The same count can hide changed identifiers
   or field values; deterministic snapshots compare complete analytical content.
9. **How does the dedicated test work?** It generates three synthetic source
   rows, loads twice into an isolated output, observes two unique dockets each
   time and asserts the complete snapshots are equal.
10. **How are corrections preserved?** Replacements require the current checksum
    and an approval reference; superseded source bytes cannot replay over newer
    data. Cross-month source authority still requires a client rule.
11. **Is the last loaded row always the winner?** No. Load order does not confer
    authority; unresolved conflicting keys are retained with reasons.
12. **What protects a failed replacement?** A transaction rolls back source and
    reconciliation changes. Tests inject failures and check previous content.
13. **What if Parquet export fails after commit?** The database can already be
    committed; the audit records EXPORT_FAILED and an identical retry repairs exports.
14. **How are all rows accounted for?** The monthly summary reconciles read =
    loaded + set aside. Analytical quality dispositions and scope are recorded separately.
15. **Why can reason counts exceed excluded rows?** One row can fail multiple
    rules; reject rows are source-row/reason occurrences, not unique row counts.
16. **How is personal data removed?** Only eight allowed analytical fields enter
    derived source storage; names/contact columns are discarded before validation
    and storage. Audits also search known values without printing matches.
17. **What does a privacy PASS mean?** The stated automated scope passed; it does
    not certify unexamined images, transformed identifiers or external data linkage.
18. **Why DuckDB?** It provides transactional ingestion and analytical SQL over
    typed local tables and independently readable Parquet files.
19. **Why Parquet?** Portable typed columnar snapshots support independent reads;
    they are not an automatically atomic multi-file publication.
20. **What is the complaint fact grain?** One valid in-scope unique docket,
    excluding TEST, out-of-scope and invalid records.
21. **How is historical backlog computed?** Opened before next midnight and not
    closed before that cutoff, including earlier received cohorts.
22. **Why not average medians/P90s?** Overall quantiles require underlying
    records; subgroup quantiles lose distribution and sample-size information.
23. **Does closure prove restoration?** No confirmed client interpretation was
    supplied; current durations are explicitly clerk-closure proxies.
24. **How are feeder events handled?** A window must be explicitly selected;
    missing feeders remain unassigned, and restoration fractions are not guessed.
25. **Is the release accepted?** No. The matrix distinguishes local tests from
    client decisions, real hand counts, external deployment and walkthrough evidence.

## Five practical exercises on your own code

1. Add a synthetic future-month source and prove discovery needs no edit.
2. Add an exact duplicate and show source, ingestion and fact counts separately.
3. Change a synthetic monthly record: demonstrate rejection without authority,
   successful approved-test replacement, then rejection of a superseded replay.
4. Inject an export failure and demonstrate a successful identical retry.
5. Add a midnight closure and explain day-one versus day-two backlog before
   running the existing tests. Never edit actual client raw files for practice.

## Rehearsal sequence and honesty checks

Run the commands in demo_video_script.md. Explain inputs, outputs and important
functions before editing a small test. Use the current evidence files, not an
old screenshot. State which code was inherited and which was extended. Do not
claim client classifications, approval, teammate ownership, a recorded video,
an external URL or a release tag that has not actually been created.
