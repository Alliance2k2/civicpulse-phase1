# Proposed title

Build the local CivicPulse service analytics platform

## Description

The existing project loaded monthly partitions but did not provide an analytical
warehouse, shared measures or management dashboard. This change adds audited
source-version protection, strict validation and scope classification, documented
DuckDB/Parquet tables, historical backlog, shared queries, a six-page local
Streamlit app, draft official layouts and reproducible review evidence.

Unresolved client rules remain explicit. No rural classifications, event
restoration fractions, shutdown data or approvals are fabricated. Provisional
spelling mappings and event windows require explicit selection. The default
build withholds regulatory results until the required source/policy decisions
exist. The dashboard is localhost-only and is not an authenticated deployment.

Validation: 73 pytest cases and one additional subtest passed; zero failed or
skipped. Synthetic tests cover all dashboard pages, independent hand-calculated
measures, input versions, rollback/export recovery, event boundaries, shutdown
matching, historical reports, privacy and a fresh one-command rebuild. The real
baseline was checked in forward/reverse/random order and repeated. Docker and
Python 3.11 runtime verification remain pending; CI is configured for 3.11/3.13.

This is a local draft description, not an opened pull request. Review the
source diff and privacy exclusions before publishing. Client data, confidential
PDFs and generated client reports remain ignored. Repository visibility is
currently public and has not been changed.
