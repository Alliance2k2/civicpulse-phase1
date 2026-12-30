# Objective comparison of independent implementations

The user supplied a new agreement: each member implements the complete platform,
then the team compares or integrates components. Preserve genuine history and
credit the original authors. Only Alliance's current implementation has been
inspected here. Other implementations are **NOT EXAMINED**, not zero-scored.

Use the same unchanged supplied files, policy declarations, date cutoffs, hardware
and test questions. Record commit SHA and environment. Keep raw data private.
Separate software behaviour from client approval; a guessed rule is not coverage.

| Dimension | Objective measure | Alliance candidate evidence | Other candidates |
|---|---|---|---|
| BRD coverage | Review all 30 requirements and ten acceptance conditions; record blockers | requirements_traceability.md; acceptance_matrix.md; private acceptance report | NOT EXAMINED |
| Analytical accuracy | Independent hand-count fixtures; cutoff, quantile, backlog and denominator comparisons | measure/report/descriptive tests; SQL 06 | NOT EXAMINED |
| Data quality | Every row accounted; monthly reasons/examples; approved/proposed separation | private quality PDF, counts and source checksums | NOT EXAMINED |
| Engineering reliability | Retry, rollback, correction-version gate, duplicate/conflict and load-order invariance | ingestion safety suite; real order verifier; rebuild fingerprints | NOT EXAMINED |
| Dashboard usability | Complete identical tasks at desktop/mobile widths; inspect labels, filters, empty states and warnings | real synthetic screenshots; AppTest; browser timing receipt | NOT EXAMINED |
| Statistical interpretation | Sample sizes, missing coverage, partial periods, dependence and proxy limitations | central monthly_statistics/coverage; management methodology | NOT EXAMINED |
| Official reporting | Reconcile weekly balances and historical statement cuts; distinguish operational and eligible denominators | report tests; private draft layouts | NOT EXAMINED |
| Automated tests | Passing/failing/skipped counts, meaningful independent fixtures; do not confuse count with line coverage | final-tests.xml and final-commit CI; line coverage not measured | NOT EXAMINED |
| Performance | Cold/warm queries and full visible-figure browser response; fixed machine/load | benchmark.json and browser_verification.json; judge two-second target against actual samples | NOT EXAMINED |
| Privacy/security | Known-value leakage, credential scan, source/build exclusions and authorization-negative tests | privacy receipts; authenticated client hosting remains BLOCKED | NOT EXAMINED |
| Reproducibility | Fresh environment, two complete rebuilds, deterministic fingerprints, raw integrity | reproducibility.json; same host, not physical clean machine | NOT EXAMINED |
| Documentation | Follow commands; reproduce figures; inspect dictionary, architecture, limits and learning material | README and docs; private project report | NOT EXAMINED |
| Deployment readiness | Verify real URL and access restrictions; synthetic/client separation; runtime compatibility | local synthetic app verified; external publication/assessor approval pending; Docker runtime unverified | NOT EXAMINED |

Do not average mandatory privacy or correctness failures away with visual scores.
Record PASS/FAIL/BLOCKED/NOT VERIFIED for each observation and retain raw timings.
Any component selected for integration needs its tests, provenance and owner
review, and a reviewed PR into shared main. No automatic winner or superiority
claim is justified until the other implementations have actually been examined.
