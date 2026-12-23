# Official acceptance matrix: independent candidate

Baseline main `faa0e2e4`; candidate branch `feature/alliance-premium-dashboard`.
PASS means only the scoped engineering check succeeded. FAIL is a measured
failure. BLOCKED requires missing external information/authorization. NOT VERIFIED
means the required observation has not been performed. CI success is not client
acceptance. Actual receipt values appear in the private final acceptance report.

| # | Official condition | Engineering scope and evidence | Official acceptance status |
|---|---|---|---|
| 1 | Twelve files and 36,518 reconciled rows | quality evidence, per-month reconciliation; original ZIP comparison | Implemented; client acceptance pending |
| 2 | Repeated month creates no duplicates or lost corrections | repeat-load test, chronological/reverse/random real-data verifier, two-rebuild fingerprints; correction authority still pending | Engineering verification; source-authority approval BLOCKED |
| 3 | Three figures chosen at review reproduced live | SQL 06 and review_figures.json equal central measures | BLOCKED on client-selected figures and live review |
| 4 | Storm-day docket/event count agrees with hand count | synthetic boundary/window tests; real grouping policy withheld | BLOCKED on client policy and storm-day hand count |
| 5 | Chosen month's statement agrees with hand calculation | independent synthetic calculations and report tests | BLOCKED on actual client cohort/denominator and hand count |
| 6 | April statement unchanged after October | synthetic regression and immutable revision files | Real official statement BLOCKED on approved rules |
| 7 | No consumer names or phones outside raw | database/Parquet/report/Git known-value scans; synthetic leakage tests; Docker exclusions | PASS only within recorded audit scope; exhaustive proof NOT VERIFIED |
| 8 | Clean-machine one-command rebuild | fresh isolated environment on this host, two rebuilds and fingerprints | Same-host evidence only; physical clean machine and Docker NOT VERIFIED |
| 9 | Central rural/urban question answered with evidence | management PDF explains operational findings and exact missing inputs | BLOCKED on genuine restoration/classification/shutdown decisions |
| 10 | Client's unshared-question walkthrough passes | six-page AppTest and real synthetic browser checks prepare walkthrough | BLOCKED on client participation |

Requirements R1–R30 and implementation categories are in
[requirements_traceability.md](requirements_traceability.md). Final private
report statuses derive from actual execution receipts rather than this checklist.
