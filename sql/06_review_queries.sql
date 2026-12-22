-- Independently executable baseline review queries. All canonical categories,
-- all subdivisions, docket mode, received 2025-11-01 through 2026-10-31.
-- Closure durations are proxies, not confirmed restoration. Closed before cutoff.
-- Figure 1: eligible (validated, in-scope) docket volume; not regulatory eligibility.
SELECT count(*) AS eligible_dockets FROM fact_complaints
WHERE opened_at >= TIMESTAMP '2025-11-01' AND opened_at < TIMESTAMP '2026-11-01';

-- Figure 2: median closure duration, in hours, from underlying records.
SELECT median(closure_hours) AS median_closure_hours FROM fact_complaints
WHERE opened_at >= TIMESTAMP '2025-11-01' AND opened_at < TIMESTAMP '2026-11-01'
AND closed_at < TIMESTAMP '2026-11-01';

-- Figure 3: P90 closure duration, continuous interpolation, in hours.
SELECT quantile_cont(closure_hours, .9) AS p90_closure_hours FROM fact_complaints
WHERE opened_at >= TIMESTAMP '2025-11-01' AND opened_at < TIMESTAMP '2026-11-01'
AND closed_at < TIMESTAMP '2026-11-01';

-- Historical open backlog, all earlier cohorts included.
SELECT count(*) AS backlog FROM fact_complaints WHERE opened_at < TIMESTAMP '2026-11-01'
AND (closed_at IS NULL OR closed_at >= TIMESTAMP '2026-11-01');

-- Only meaningful when analysis_settings.compliance_ready is true. An empty
-- eligible denominator yields NULL, never a fabricated zero-percent result.
SELECT area, count(*) AS received,
       count(*) FILTER (WHERE performance_eligible) AS performance_eligible,
       CASE WHEN (SELECT compliance_ready FROM analysis_settings)
         THEN 100.0 * count(*) FILTER (WHERE performance_eligible AND closed_at < TIMESTAMP '2026-11-01'
             AND closure_hours <= target_hours) /
         NULLIF(count(*) FILTER (WHERE performance_eligible), 0) END AS percent_within_received
FROM fact_complaints WHERE opened_at >= TIMESTAMP '2025-11-01'
AND opened_at < TIMESTAMP '2026-11-01' GROUP BY area;

SELECT subdivision, count(*) AS received, median(closure_hours) FILTER (
    WHERE closed_at < TIMESTAMP '2026-11-01') AS median_closure_hours
FROM fact_complaints WHERE opened_at >= TIMESTAMP '2025-11-01'
AND opened_at < TIMESTAMP '2026-11-01' GROUP BY subdivision
ORDER BY median_closure_hours DESC NULLS LAST, subdivision;

-- A missing event window rule makes event counts unavailable (not zero).
SELECT CASE WHEN json_extract_string(report_json, '$.events.available')='true'
            THEN (SELECT count(*) FROM fact_feeder_events) END AS feeder_events
FROM build_metadata;

-- Example monthly cohort query; use reports.monthly_statement for the official
-- column layout and suppression of unapproved compliance fields.
SELECT category, count(*) AS april_received,
       count(*) FILTER (WHERE closed_at IS NULL OR closed_at >= TIMESTAMP '2026-05-01') AS april_pending
FROM fact_complaints WHERE opened_at >= TIMESTAMP '2026-04-01'
AND opened_at < TIMESTAMP '2026-05-01' GROUP BY category;
