# Premium dark operations center

Author: Irigenera Alliance. Branch: `feature/alliance-premium-dashboard`.
Based on reviewed main `faa0e2e42e46cd375302f0bcea3233a0ed11236e`.
The updated team agreement permits independent complete implementations. This
candidate does not overwrite shared main or transfer teammates' authorship.

## Run and inspect

```powershell
python -m pip install -r requirements.txt
python -m streamlit run dashboard/public_demo.py --server.port=8504
```

Local synthetic preview: http://127.0.0.1:8504. This is not a public deployment.
The existing local client entry remains `dashboard/app.py`; set CIVICPULSE_DB to
an authorized read-only validated warehouse. It has no production authentication
or subdivision authorization and must not be exposed externally as a client app.
Assessor approval for synthetic public submission is not confirmed. Publishing or
connecting a hosting account requires explicit authorization.

## Design and functional coverage

| Page | Implemented behaviour |
|---|---|
| Executive Overview | Eight KPI cards; source freshness and explicit mode; equal-length prior-volume change when available; Activity, Mix & subdivisions, Duration & areas sections; central-query counts, quantiles, category mix, area comparison and coverage |
| Subdivision Performance | All fourteen canonical subdivisions plus Unallocated; closed sample sizes, median/P90, historical backlog, eligible target range, within-standard percentage and explicitly defined late/eligible-closed rate; global-filter drill-down and CSV |
| Feeder Events | Separate docket/event cohorts, missing-feeder coverage, actual grouping description, monthly volume, duration quantiles when available, high-impact group summaries and safe downloads |
| Regulatory Compliance | Actual category/area targets; eligibility table; gated monthly trends, urban-minus-rural percentage-point gap, subdivision breaches and pending-beyond-standard; unsupported figures remain unavailable |
| Data Quality | Ingestion/analytical distinction; duplicate/conflict/scope/TEST indicators; primary invalid/clarification classes, missing-field heatmap, reason ranking, source-month reconciliation and mapping/warning audit |
| Official Reports | Actual weekly/monthly column layouts, independent periods and subdivision selection, historical cutoffs, CSVs and escaped printable HTML drafts with blank approval/signature fields |

The design uses the specified navy/slate palette, cyan/teal semantic accents,
native dark widget/table styling, a collapsible sidebar, active-page indicators,
keyboard-capable native filters, a reset action, responsive cards and charts.
Synthetic mode has a persistent badge and an explicit fictional-data warning.
No fabricated live connection status, geography or client approval is shown.

Original analytical interfaces remain available. New central functions are
monthly_statistics, coverage, previous_period_change, subdivision_diagnostics
and event_diagnostics in measures.py, plus aggregate quality_metrics. The
existing warehouse, validation rules, event builder and report cutoffs are
preserved. The loader now explicitly types empty string columns, fixing a
header-only CSV failure exposed by an empty-dashboard regression test.

Queries use read-only connections and parameters. Cached results include database
modification time in their keys; the existing source-version guard rejects stale
builds. Page/section-specific bundles avoid loading unrelated detail tables.
Quality counts follow source month, not category/date/subdivision filters, because
invalid timestamps and missing areas cannot safely be assigned to those cuts.
Official report controls state their independent reporting scope.

## Definitions and limitations

- Received means valid in-scope analytical records in the selected opening cohort,
  not raw rows and not regulatory eligibility. Backlog includes older cohorts.
- Durations use observed closures before the selected cutoff. Open records are
  not zeros. Median/P90 are never averaged across areas. Sample sizes accompany
  distributions; right censoring and complaint composition limit comparison.
- Volume growth uses (current − previous) / previous × 100, only where every
  previous-interval source month is loaded and the previous count is nonzero.
- Subdivision late-closed percentage uses eligible closed records. Official
  within-standard percentages use the declared policy denominator; these rates
  must not be confused. Unknown classifications remain explicit.
- Event membership follows an explicit window; missing feeders are unassigned.
  Restoration duration requires an explicit fraction. Boundary-crossing event
  and docket cohorts need not represent identical underlying groups.
- Scope/reason counts overlap. Primary classifications partition source records;
  ingestion retained + set aside reconciles independently of analytical eligibility.
- Clerk closure is not confirmed electricity restoration. Classifications,
  shutdown completeness, event rules, aliases and statement approval still need
  genuine client decisions. The demo's assumptions are fictional test inputs.

## Objective before/after comparison

| Aspect | Reviewed main dashboard | Premium candidate |
|---|---|---|
| Design | Light styling and default charts | Specified native dark theme, consistent panels/semantic colors and responsive cards |
| Data loading | One aggregate bundle across pages | Cached bundles selected by page and overview section |
| Filters | Month/date/category/subdivision/area/unit | Existing filters preserved; explicit reset and scope guidance added |
| Context | Build ID footer | Build timestamp, selected period and persistent mode identity |
| Executive content | Basic KPIs and activity/duration/volume | Eight KPIs, guarded prior-volume comparison, sample sizes, mix/area/subdivision sections |
| Feeder workspace | Policy metadata and activity table | Coverage, event volume, impact summaries, duration metrics and feeder concentration |
| Quality monitoring | Three aggregate tables | Counts, source-month reconciliation, completeness heatmap, reasons and mapping governance |
| Reports | Draft tables and CSV | Existing calculations preserved; printable official HTML and subdivision cut for weekly report added |
| Verification | 96-test reviewed baseline | 109 passing tests plus one subtest locally; final-commit CI recorded in PR |

This is a source/functional comparison, not proof of superiority to teammates'
independent implementations. They have not been examined. Browser timings are
single-host observations; cold start, warm navigation and filter interaction
must be distinguished. Do not substitute a query timer for full browser latency.

## Evidence and repeatable checks

```powershell
python -m pytest -v --junitxml=data/premium_dashboard/final-tests.xml
python -m pytest tests/test_repeat_load.py -v -s
python scripts/verify_dashboard_release.py --database data/premium_dashboard/client/civicpulse.duckdb --output-dir data/premium_dashboard
python scripts/audit_git_privacy.py
```

Actual six-page screenshots, mobile view, browser timing/source-hash receipt and
filter expectations stay under ignored `data/premium_dashboard/`. The optional
Node/Chrome CDP QA script is scripts/capture_demo.mjs; it targets only the
loopback synthetic preview. Screenshots are genuine application captures,
not mockups. No client records are used in them.

Local full-suite result: 109 passed, one subtest passed, zero failures/skips;
pytest exited 0. Windows emitted a temporary-directory cleanup PermissionError
 during interpreter shutdown after successful tests. A separate new-environment
installation attempt timed out after 900 seconds; a retry without bytecode
compilation succeeded. The initial failure remains preserved, and final rebuild
status must be read from the private execution receipt. Docker
runtime and external authenticated hosting remain unverified.

Actual browser trials matched independent SQL counts after month/category/reset
changes, and desktop/mobile styling passed. Some observed filter responses
exceeded two seconds. The query-only benchmark is not a substitute: R27 is
partially verified and its universal browser target is not claimed met. Earlier
measurements are retained, not discarded in favour of the fastest sample.
