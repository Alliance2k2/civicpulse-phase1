-- Grain: one valid, in-scope, non-TEST docket. Current source versions only.
-- Times are source local wall times. Closure duration is not confirmed restoration.
CREATE OR REPLACE TABLE fact_complaints AS
WITH base AS (
    SELECT v.*, CASE WHEN consumer_category = 'AG' THEN p.agricultural_area ELSE s.area END AS area,
        EXISTS (SELECT 1 FROM planned_shutdowns x WHERE x.feeder = v.feeder
                AND v.opened_at >= x.start_at AND v.opened_at < x.end_at) AS planned_shutdown,
        p.compliance_ready
    FROM validated_complaints v
    JOIN dim_subdivision s USING (subdivision)
    CROSS JOIN analysis_settings p
)
SELECT b.*, t.hours AS target_hours,
       date_diff('second', opened_at, closed_at) / 3600.0 AS closure_hours,
       (compliance_ready AND b.area IN ('URBAN', 'RURAL') AND t.hours IS NOT NULL
        AND NOT planned_shutdown) AS performance_eligible,
       CASE WHEN compliance_ready AND b.area IN ('URBAN', 'RURAL') AND t.hours IS NOT NULL
                 AND NOT planned_shutdown AND closed_at IS NOT NULL
            THEN date_diff('second', opened_at, closed_at) / 3600.0 <= t.hours END AS within_standard
FROM base b LEFT JOIN dim_targets t ON t.category = b.category AND t.area = b.area;

CREATE UNIQUE INDEX IF NOT EXISTS fact_docket_key ON fact_complaints(docket_no);
