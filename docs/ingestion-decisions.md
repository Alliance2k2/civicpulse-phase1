# Monthly ingestion decisions

This implements loading and duplicate accounting, not the completed business-validation or analytics layer.

- The source month comes from the filename. Timestamp parsing and the August date issue are pending agreed validation rules.
- Monthly source partitions are replaced transactionally when the file checksum changes. Identical files are no-ops. The run log holds one current entry per month; it is not an append-only attempt history.
- DOCKET_NO is the final primary key. Same-key rows with identical analytical fields collapse to one docket regardless of channel, following BRD rule 7. Source-row lineage remains in row_audit.
- Conflicting analytical fields cause all rows for that key to be set aside as CONFLICTING_DUPLICATE. This conservative interim policy requires client agreement; no spelling mapping or winner is invented. Blank keys are set aside as MISSING_KEY.
- Duplicate attribution uses source month and source row number, so ingestion order cannot select the winner. Rows read equals rows loaded plus rows set aside for every month.
- Names and phone numbers are omitted before creating any derived table. Raw files and generated data are ignored by Git. Raw files are never modified.
- The complaints table is an ingestion table. TEST and out-of-scope categories still require classification before any business measure is produced; do not treat its count as eligible complaints.
- DuckDB stores the tables and exports Parquet snapshots. Business measures should query the validated layer over these snapshots once implemented.
