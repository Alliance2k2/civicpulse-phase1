# CivicPulse – Rejection Handling Evidence

## 1. Objective

Verify that rejected source records are assigned reason codes, retain their source filenames, and can be traced to individual source rows.

## 2. Dataset Summary

| Metric | Result |
|---|---:|
| Total raw source rows | 36,518 |
| Analytically accepted rows | 19,580 |
| Unique rejected source rows | 16,938 |
| Total rejection records | 19,262 |
| Missing reason codes | 0 |
| Missing source filenames | 0 |

## 3. Reconciliation

The row-level validation results reconcile as follows:

36,518 = 19,580 + 16,938

Therefore:

- Raw source rows: 36,518
- Accepted rows: 19,580
- Rejected rows: 16,938
- Reconciliation: PASS

Note: A source row can have multiple rejection reasons. Therefore, the number of rejection records (19,262) is greater than the number of unique rejected source rows (16,938).

## 4. Observed Rejection Reason Codes

| Reason code | Rejection records |
|---|---:|
| UNKNOWN_CATEGORY | 8,687 |
| OUT_OF_SCOPE | 4,853 |
| UNKNOWN_STATUS | 2,971 |
| UNKNOWN_SUBDIVISION | 1,128 |
| DUPLICATE_DOCKET | 946 |
| CLOSURE_BEFORE_LOGGING | 313 |
| CONFLICTING_DUPLICATE | 241 |
| TEST_RECORD | 119 |
| SOURCE_MONTH_MISMATCH | 4 |
| **Total** | **19,262** |

## 5. Source Traceability Verification

A known rejected record was queried from the DuckDB rejects table.

Verified example:

- Source file: VUVL_dockets_2025_11.csv
- Source row: 2
- Reason code: UNKNOWN_CATEGORY
- Reason description: Category is not canonical; no approved mapping applied.

No customer names, contact numbers, or raw customer information are included in this evidence.

## 6. Acceptance Criteria

| Acceptance criterion | Result |
|---|---|
| Every rejection record contains a reason code | PASS |
| Every rejection record contains a source filename | PASS |
| A known rejected row returns its reason code | PASS |
| Raw rows equal accepted rows plus unique rejected rows | PASS |

## 7. Verification Environment

- Database: DuckDB
- Source records: 12 monthly CSV files
- Validation output: rejects table
- Total source rows: 36,518

## 8. Conclusion

The rejection-handling verification was successful.

Rejected records retain their source filenames and reason codes. Individual rejected records can be queried, and the unique rejected-row count reconciles with the analytically accepted records and total source rows.

All four acceptance checks passed.
