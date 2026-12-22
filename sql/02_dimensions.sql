-- Registered inputs contain only validated reference values, never consumer data.
-- Natural keys are category, subdivision, and (category, area) for targets.
CREATE OR REPLACE TABLE dim_targets AS SELECT * FROM _targets;
CREATE OR REPLACE TABLE dim_subdivision AS SELECT * FROM _subdivisions;
CREATE OR REPLACE TABLE dim_category AS SELECT DISTINCT category FROM dim_targets ORDER BY category;
