-- Open data/civicpulse.duckdb and run these checks.
SELECT month, rows_read, rows_loaded, rows_set_aside
FROM run_log ORDER BY month;

-- Expected: 12 months, 36518 rows read, 0 unaccounted rows.
SELECT COUNT(*) AS months, SUM(rows_read) AS rows_read,
       SUM(rows_read - rows_loaded - rows_set_aside) AS unaccounted
FROM run_log;

-- Expected: zero rows.
SELECT DOCKET_NO, COUNT(*) AS copies
FROM complaints
GROUP BY DOCKET_NO
HAVING COUNT(*) > 1;

-- Source-row disposition, including conflicts awaiting approved mapping.
SELECT reason, COUNT(*) AS rows FROM row_audit GROUP BY reason ORDER BY reason;
