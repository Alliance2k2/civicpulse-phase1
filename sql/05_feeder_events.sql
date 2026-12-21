-- Group assignment is deterministic Python in events.py, controlled by Policy.
-- Grain: one mapping per no-supply docket; NULL event_id retains unresolved rows.
CREATE OR REPLACE TABLE docket_events (docket_no VARCHAR, event_id VARCHAR, reason VARCHAR);

-- Grain: one explicitly grouped event on one nonblank feeder.
CREATE OR REPLACE TABLE fact_feeder_events (
    event_id VARCHAR, opened_at TIMESTAMP, closed_at TIMESTAMP,
    category VARCHAR, subdivision VARCHAR, area VARCHAR, feeder VARCHAR,
    dockets BIGINT, closure_hours DOUBLE, target_hours DOUBLE,
    performance_eligible BOOLEAN, planned_shutdown BOOLEAN, provisional BOOLEAN,
    within_standard BOOLEAN
);
