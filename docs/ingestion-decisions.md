# Monthly ingestion decisions

This documents ingestion and duplicate accounting. Strict downstream validation,
warehouse tables and provisional analytics now exist; final business approval is
still pending. See decision_log.md and design_document.md for the current release.

- The source month comes from the filename. Timestamp parsing and the August date issue are pending agreed validation rules.
- Changed monthly partitions require the current checksum and an opaque approval reference, then replace transactionally. Superseded accepted versions cannot replay over newer data. Identical files are analytical no-ops. The run log holds one current reconciled entry per month; load_attempts separately records every execution, including no-ops and failures. Client source-authority rules are still unresolved.
- DOCKET_NO is the final primary key. Same-key rows with identical analytical fields collapse to one docket regardless of channel, following BRD rule 7. Source-row lineage remains in row_audit.
- Conflicting analytical fields cause all rows for that key to be set aside as CONFLICTING_DUPLICATE. This conservative interim policy requires client agreement; no spelling mapping or winner is invented. Blank keys are set aside as MISSING_KEY.
- Duplicate attribution uses source month and source row number, so ingestion order cannot select the winner. Rows read equals rows loaded plus rows set aside for every month.
- Names and phone numbers are omitted before creating any derived table. Raw files and generated data are ignored by Git. Raw files are never modified.
- The complaints table is an ingestion table; do not treat its count as eligible complaints. validation.py separately classifies TEST, out-of-scope and invalid records, preserving every source row in quality/source audits. fact_complaints contains only strictly valid in-scope records; proposed aliases are opt-in and traced.
- DuckDB stores the working tables and exports typed Parquet snapshots. Shared measures query validated facts; no final regulatory rate is enabled under the unresolved default policy.
