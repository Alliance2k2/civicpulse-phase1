# CivicPulse Monthly Data Ingestion Evidence

## Overview

Successfully executed the CivicPulse monthly ingestion pipeline for
the twelve source files covering November 2025 to October 2026.

## Ingestion Results

| Metric | Result |
|---|---:|
| Monthly files processed | 12 |
| Total rows read | 36,518 |
| Rows loaded | 35,331 |
| Rows set aside | 1,187 |
| Row reconciliation | PASS |

## Monthly Run Log

| Month | Rows Read | Rows Loaded | Rows Set Aside |
|---|---:|---:|---:|
| 2025-11 | 2,356 | 2,255 | 101 |
| 2025-12 | 2,198 | 2,088 | 110 |
| 2026-01 | 2,381 | 2,293 | 88 |
| 2026-02 | 2,204 | 2,127 | 77 |
| 2026-03 | 2,338 | 2,240 | 98 |
| 2026-04 | 2,185 | 2,124 | 61 |
| 2026-05 | 2,680 | 2,600 | 80 |
| 2026-06 | 3,808 | 3,697 | 111 |
| 2026-07 | 5,607 | 5,460 | 147 |
| 2026-08 | 4,781 | 4,655 | 126 |
| 2026-09 | 3,755 | 3,648 | 107 |
| 2026-10 | 2,225 | 2,144 | 81 |
| **Total** | **36,518** | **35,331** | **1,187** |

## Validation

The row-count reconciliation was verified:

36,518 = 35,331 + 1,187

The DuckDB run_log table was queried directly and confirmed to
contain all twelve monthly ingestion records.

## Reproducibility Checks

The dataset verification command completed successfully.

Results:
- Verification passed.
- Forward and reverse loading produced identical results.
- Random-order loading produced identical results.
- Repeat loading produced identical results.
- No duplicate keys were reported.

## Data Protection

This evidence document contains aggregate processing results only.
No customer names, contact numbers, raw records or source CSV files
are included.

## Deliverables

- Monthly ingestion through the existing CivicPulse loader.
- DuckDB run_log records.
- Load-attempt audit records.
- Dataset verification results.
- Row-count reconciliation.
