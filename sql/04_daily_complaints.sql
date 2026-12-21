-- Grain: date x canonical category x subdivision, including zero-activity days.
-- Open at cutoff means logged before next midnight and not closed before it.
CREATE OR REPLACE TABLE daily_complaints AS
WITH opened AS (
    SELECT opened_at::DATE AS date, category, subdivision, count(*) AS n
    FROM fact_complaints GROUP BY ALL
), closed AS (
    SELECT closed_at::DATE AS date, category, subdivision, count(*) AS n
    FROM fact_complaints WHERE closed_at IS NOT NULL GROUP BY ALL
), activity AS (
    SELECT d.date, c.category, s.subdivision,
           COALESCE(o.n, 0) AS opened, COALESCE(x.n, 0) AS closed
    FROM dim_calendar d CROSS JOIN dim_category c CROSS JOIN dim_subdivision s
    LEFT JOIN opened o ON o.date=d.date AND o.category=c.category AND o.subdivision=s.subdivision
    LEFT JOIN closed x ON x.date=d.date AND x.category=c.category AND x.subdivision=s.subdivision
)
SELECT *, sum(opened - closed) OVER (
    PARTITION BY category, subdivision ORDER BY date ROWS UNBOUNDED PRECEDING) AS end_of_day_backlog
FROM activity;
