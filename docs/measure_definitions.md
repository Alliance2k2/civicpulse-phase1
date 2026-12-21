# Shared measure definitions

Authority: `civicpulse/measures.py`, `reports.py` and documented SQL. Client measure
approval is pending. Times are source local wall times; elapsed time runs continuously.

| Measure | Formula / eligibility | Date attribution | Empty/null behavior | Units / display |
|---|---|---|---|---|
| Received volume | Count valid in-scope unique dockets, or explicitly grouped events | Logged in selected inclusive date range | Zero | Integer |
| Closed in cohort | Received cohort with closure < next-day cutoff | Original logged cohort, not closure-day activity | Zero | Integer |
| Open in cohort | Received cohort with closure absent or >= cutoff | Original logged cohort | Zero | Integer |
| Closure duration | (closed_at - opened_at) / 3600 seconds | Received cohort, closed before cutoff | Missing closure excluded; negative duration invalid | Hours |
| Median closure | Continuous median of underlying qualifying durations | Received cohort | NULL for no closed records | Two decimals |
| P90 closure | quantile_cont(duration, .9), underlying records | Received cohort | NULL for no closed records | Two decimals |
| Daily opened | Count logged on that date | Open date | Zero-activity dates present | Integer |
| Daily closed | Count closed on that date, including earlier cohorts | Close date | Missing closure not counted | Integer |
| End-of-day backlog | opened < next midnight AND (closed absent OR closed >= next midnight) | Historical cutoff; all earlier cohorts included | Zero | Integer |
| Median backlog age | Median (cutoff - logged)/3600 among open-at-cutoff | Historical cutoff | NULL for empty backlog | Hours |
| Regulatory eligibility | Confirmed policy + complete shutdown source + known classification/target; exclude planned shutdowns | Received cohort | Unresolved classes excluded with coverage | Boolean |
| Within standard | Eligible and closed before cutoff and duration <= target | Received cohort | Unavailable when policy unresolved | Integer |
| Late closure | Eligible and closed before cutoff and duration > target | Received cohort | Unavailable when policy unresolved | Integer |
| Pending beyond | Eligible open at cutoff and age > target | Historical cutoff | Unavailable when policy unresolved | Integer |
| % within | 100 * within / eligible received OR eligible closed, only if denominator explicitly selected | Received cohort | NULL for missing rule or zero denominator | Dashboard one decimal; statement two |
| Subdivision ranking | Descending cohort median closure duration, nulls last, name tie-break | Received cohort | No fabricated duration for empty groups | Closure ranking, not compliance ranking |
| Monthly compliance trend | Same eligible ratios, grouped by logged month and area, evaluated at current selected end | Received month | Unknown denominator/policy -> NULL | Percent; urban-rural gap in percentage points |

No average of subgroup medians or percentiles is used. Boundary equality counts
as within standard. Closing exactly at next midnight belongs to the next day
and remains open at the earlier day's exclusive cutoff.

Billing, new connection, TEST and invalid rows never enter these facts. A missing
subdivision is Unallocated. Agriculture is not automatically rural. Unknown
classification does not remove an otherwise valid operational docket.

Monthly official drafts are received-month cohorts, not all closures during the
month. Within/late use only eligible records closed before the month-end cutoff;
pending counts the whole valid cohort still open then. `performance_unavailable`
shows excluded regulatory coverage. Percentage is suppressed for incomplete
classification coverage. This proposed interpretation needs client approval.
Weekly reports instead count all closures in the week, including prior cohorts,
so carried + logged - closed reconciles with pending.

Event measures share query definitions; event restoration/closure time is only
available after an explicit restoration fraction. Unknown-feeder dockets have
no event and must not be interpreted as zero faults. Mixed-subdivision events
use Multiple. Event regulatory eligibility requires agreement of member limits.

Tests: test_measures.py uses known durations 2, 4 and 26 hours (median 4, P90
21.6); day-one backlog is 2 and day-two backlog 1. test_reports.py checks weekly
2 + 1 - 2 = 1 and monthly within 2 / received 4 = 50% on approved synthetic policy.
The real default policy has no regulatory approval and produces no final rate.
