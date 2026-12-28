# Remaining release work

The release candidate remains on `feature/alliance-premium-dashboard`, PR #6.
Review and merge require a teammate; the implementation author cannot provide
independent approval.

## Container verification

The CI container job builds the existing nonroot Docker image, generates only
fictional inputs, checks 492 source rows and 444 fact rows, exercises all six
dashboard pages through the public entry point, and checks the HTTP health and
root endpoints in a running container. Its uploaded artifact contains the actual
result. Adding the job alone does not constitute a successful Docker run.
Local Docker remains unavailable on the development machine.

Verified result: commit `d2ddbe08131ab6e781732a0146acdfa3fca992a1` passed
the container job and both Python 3.11/3.13 jobs in
[run 52331148823](https://github.com/Alliance2k2/civicpulse-phase1/actions/runs/52331148823).
The local full suite also passed 109 tests plus one subtest, with exit code zero.
A Windows temporary-directory cleanup permission error printed after the test
result. Docker runtime evidence is from hosted Linux, not this Windows machine.
PR #6 is ready for review; review was requested from `AnjaliTiwari-byte`.
No independent approval or merge is claimed.

## Public demonstration deployment

Streamlit Community Cloud is the selected host. Follow
[the deployment guide](streamlit_cloud.md) using the existing feature branch and
`dashboard/public_demo.py`, with Python 3.11 and no secrets. Account sign-in,
deployment and live verification remain pending.

`render.yaml` is an optional unused alternative for a Docker web service running
`dashboard/public_demo.py`. Automatic deployment is disabled. No client database,
raw data, persistent client disk or private report is configured. The public
entry point verifies fictional source rows before rendering.

No Render account connection is needed for the selected Streamlit deployment.
Verify the resulting service with a browser before sharing its real URL.
No hosted URL is claimed until that deployment succeeds. Free services may sleep
and incur cold-start delay; consult the provider's current quotas before use.
See the [Blueprint reference](https://render.com/docs/blueprint-spec) and
[free-service limits](https://render.com/docs/free).

Assessor acceptance of a clearly labelled synthetic demonstration remains
unconfirmed. Client hosting also requires approved authentication, server-side
subdivision authorization and an approved environment.

## Acceptance and personal submission

Client policy decisions, independent review, client hand-count acceptance and
walkthrough sign-off cannot be supplied by the implementation author. Existing
scripts are preparation for demonstration and feedback videos, not evidence of
recorded videos or personal experience. Record genuine feedback in the
submitter's own words.

The fresh idle-browser measurement retained privately under
`data/completion_20261227` passed correctness and mobile layout checks. The
selection-to-render measurements were approximately 2.10 s (month), 2.32 s
(category), and 1.96 s (reset). The two-second target is not consistently met.
Earlier, slower runs remain part of the evidence.
