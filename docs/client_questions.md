# Client clarification draft — not sent

To: the designated client contact, through the Team Workspace.
Purpose: decisions required before final regulatory figures and acceptance.
No answer or approval has been assumed in the implementation.

1. Can CLOSED_AT be used as actual restoration, or only as a clerk-closure proxy?
   If it cannot represent restoration, which supplied timestamp/source should be used?
2. Does the 30-minute feeder window run from the first docket in an event or
   between successive dockets? Is the exact 30-minute boundary included?
3. How should no-supply dockets without feeder codes be assigned? The current
   implementation leaves them explicitly unassigned instead of merging them.
4. What fraction of an event's dockets must be closed to count it as restored?
   How should reopened, still-open and cross-subdivision event members affect it?
5. Please supply the urban/rural classification for all fourteen subdivisions,
   including the three mixed subdivisions. Is consumer-level classification
   available for mixed areas? Do agricultural consumers follow rural limits?
6. What changed in the August export? Profiling found four logged-month
   mismatches, but no date shift or correction has been applied. Please confirm
   the timestamp formats and any approved correction rule for the whole file.
7. Please supply the complete planned-shutdown list with feeder, start and end.
   Confirm the reporting-period coverage and whether intervals are [start,end).
8. Should the monthly percentage use received dockets or closed dockets as its
   denominator? Does the statement use the month's received cohort, or all
   closures occurring in that month, including prior-month receipts?
9. Please confirm category and subdivision spelling mappings, reopening rules,
   and the authoritative version/source for legitimate docket corrections.
   How should historical published statements be revised after an approved correction?
10. Please provide the November 2026 export and any approved change request.
    Please identify a storm day and statement month for independent hand counts,
    and arrange the dashboard walkthrough and design/measure approval.

Until these are answered, the dashboard exposes valid operational counts and
clearly labelled closure durations, while withholding unresolved regulatory
rates. Proposed aliases/events are opt-in exploration; they are not approvals.

The project can retain a decision reference and source checksum for approved
corrections. Please provide decision identifiers so each accepted rule can be
traced in the decision log and tested without publishing personal data.
