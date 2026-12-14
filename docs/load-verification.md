# Twelve-month loading verification

Verified on 14 December 2026 using `python -m civicpulse --verify`.

| Check | Result |
|---|---|
| First two files loaded before adding the rest | Passed |
| November 2025 to October 2026 present | 12 months |
| One current run-log entry per month | Passed |
| Total source rows | 36,518 |
| Unique dockets loaded | 35,331 |
| Repeated equivalent docket rows set aside | 946 |
| Rows with conflicting duplicate keys set aside | 241, across 119 keys |
| Rows read = loaded + set aside, for each month | Passed |
| Forward and reverse counts and content hashes agree | Passed |
| Reloading all twelve unchanged files changes nothing | Passed |
| Duplicate-key query | Zero rows |
| Loader tests: replacement, repeat, conflict, missing key, malformed input | 3 tests passed |

Content SHA-256: `b68c444f21456cb1e09d522d7b1b0220bb930ee8682bf064dea267775f7ad266`.

Generated evidence is in `data/run_log.csv`, `data/verification.json`,
`data/civicpulse.duckdb`, and the Parquet snapshots in `data/`.
Review queries are in [check_monthly_load.sql](../sql/check_monthly_load.sql).

This verifies ingestion and duplicate handling. Conflicting category records are
quarantined pending an agreed mapping. These counts are not final in-scope or
business-validated complaint counts. See [decisions](ingestion-decisions.md).

Portable evidence: [monthly run log](load-run-log.csv) and
[machine-readable verification](load-verification.json).

No client message or task-status update was performed.
