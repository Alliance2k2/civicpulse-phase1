# Decision log

No client responses or approved design were supplied. BRD business rules are
confirmed only to the extent explicitly recorded in the BRD. Implementation
choices below do not imply external approval. Date: 20 December 2026.

| ID | Question / proposed rule | Confirmed response | Status | Reference |
|---|---|---|---|---|
| D01 | Is clerk closure actual restoration? | None | Pending | Policy.closure_is_restoration; duration labels |
| D02 | How are missing feeders attached to events? | None | Pending; retained unassigned | events.py |
| D03 | What fraction defines event restoration? | None | Pending; no default fraction | Policy.event_restored_fraction |
| D04 | How are mixed subdivisions classified? | None | Pending; UNKNOWN | Policy.area_mapping |
| D05 | Do agricultural consumers use rural limits? | None | Pending; separate UNKNOWN | Policy.agricultural_area |
| D06 | Why is August different? | None | Pending; four logged-month mismatches profiled, no shift applied | profile.json; SOURCE_MONTH_MISMATCH |
| D07 | Anchored or successive 30-minute window? | None | Pending; explicit exploratory choice supported | Policy.event_window |
| D08 | Received or closed denominator? | None | Pending; percentages unavailable by default | Policy.percentage_denominator |
| D09 | Which spellings are equivalent? | None | Proposed mappings opt-in only | validation.py; transformations |
| D10 | Which source correction is authoritative? | None | Pending business rule; explicit checksum/approval gate implemented | loader.py; source_versions |
| D11 | How should conflicting duplicates be resolved? | None | Proposed conservative quarantine | rebuild() |
| D12 | Planned-shutdown source and completeness | None | Missing | --shutdowns; Policy.shutdowns_complete |
| D13 | New November 2026 source | None | Not supplied; dynamic loading ready | monthly_files() |
| D14 | Client change request | None | Not supplied | Impact assessment awaits request |
| D15 | Blank subdivision -> Unallocated | BRD rule 5 | Confirmed in BRD; implemented | validation.py |
| D16 | Channel duplicates -> one docket | BRD rule 7 | Confirmed in BRD; analytical variants still need D11 | loader.py |
| D17 | Raw files unchanged; names/contacts excluded | BRD rules and Annexure A | Confirmed; local checks implemented | privacy.py; Git/Docker exclusions |
| D18 | Received-month reporting cohort; [start,end) cutoffs | None | Proposed; synthetic-tested | reports.py |
| D19 | Immutable statement revision files | None | Engineering implementation; not client approval | publish_statement() |
| D20 | Implement all team modules | User authorized in this session | Authorized scope; no teammate impersonation | Local feature/release-1-platform branch |
| D21 | Versioned category/subdivision mappings | No client approval supplied | Implemented declaration schema; proposals remain opt-in | validation_mappings.proposed.example.json; mappings.py |
| D22 | Quarantine CSV width failures individually | No client/team operational approval supplied | Opt-in implementation; default file failure unchanged; broken quoting always fails file | csv_records.py; structural_rejects |
| D23 | Separate coverage warnings and clarification flags | Engineering implementation | Additive quality_flags; missing subdivision still Unallocated | validation_quality_audit.md |
| D24 | Irigenera Alliance owns validation/quality checks | Confirmed in main README and user team brief | Confirmed historical allocation | Main faa0e2e4; original contribution preserved |
| D25 | Every member independently implements the complete project | User supplied updated team agreement | Authorized on separate feature branch; no superiority claim | feature/alliance-premium-dashboard |
| D26 | Public synthetic demo accepted by assessor? | User answered not confirmed | Pending; no public deployment authorized yet | Current session; deployment_readiness.md |

Follow-up: obtain D01-D14 and reporting approval before final compliance claims.
No messages have been sent to the client or teammates on the user's behalf.
