-- Grain: one canonical category, one subdivision and one date respectively.
CREATE OR REPLACE TABLE dim_calendar AS
SELECT CAST(day AS DATE) AS date, year(day) AS year, month(day) AS month,
       strftime(day, '%Y-%m') AS year_month
FROM generate_series(
    LEAST(DATE '2025-11-01', COALESCE((SELECT min(opened_at)::DATE FROM validated_complaints), DATE '2025-11-01')),
    GREATEST(DATE '2026-10-31',
        COALESCE((SELECT max(opened_at)::DATE FROM validated_complaints), DATE '2026-10-31'),
        COALESCE((SELECT max(closed_at)::DATE FROM validated_complaints), DATE '2026-10-31')),
    INTERVAL 1 DAY) t(day);
