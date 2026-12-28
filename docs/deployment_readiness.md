# Authorized hosting preparation

## Synthetic public demonstration candidate

Repository: `Alliance2k2/civicpulse-phase1`; candidate branch:
`feature/alliance-premium-dashboard`; entry point: `dashboard/public_demo.py`.
Use Python 3.13 or 3.11 and the committed requirements.txt. The application
generates deterministic fictional inputs in data/demo and refuses unverified
client databases. No real dataset, private PDFs or client secrets are needed.

The user selected and authorized Streamlit Community Cloud for this demonstration.
Follow [the deployment settings](streamlit_cloud.md) to select repository,
branch, file path and Python version. Record the
actual assigned URL; do not predict a subdomain. Test all six pages, synthetic
labels, failed client-DB substitution and downloads at that URL. The platform
configuration is prepared; no hosting account has been connected here.

Official references checked for this preparation:
[deployment settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy),
[file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization),
[secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).
Community Cloud runs from repository root; dependencies belong in requirements.txt.
Keep `.streamlit/secrets.toml` outside Git and Docker context.

The user confirmed assessor acceptance of a synthetic demo is **not confirmed**.
Account sign-in and deployment are still pending; no live submission URL has
been verified. Publishing the labelled demo is authorized, while assessor
acceptance remains a separate pending decision. Local browser screenshots and
localhost health do not establish an externally deployed app.

Local synthetic container preparation, pending Docker runtime availability:

```sh
docker compose -f deploy/public-demo.compose.yaml up --build
```

This mode mounts no client data and binds the host to loopback port 8502.

## Private client application: blocked on approved environment and authorization

The existing URL is a localhost development service, not an authenticated hosted
deployment. Verify it at execution time; do not invent an external URL.

`deploy/compose.yaml` prepares a local/private container with a read-only warehouse
database-file mount, nonroot image user, no privilege escalation, health check and host binding
to 127.0.0.1. The image is built from explicitly copied source/config folders;
raw files and PDFs stay outside the image. Docker is unavailable in the current
environment, so the private Compose configuration is NOT VERIFIED at runtime.
The base image and synthetic public service were subsequently verified on hosted
Linux in [CI run 52331148823](https://github.com/Alliance2k2/civicpulse-phase1/actions/runs/52331148823),
including all six pages and HTTP checks. This does not verify client mounts,
private authorization or deployment to an approved client environment.

After an authorized operator verifies Docker, run:

```sh
docker compose -f deploy/compose.yaml build
docker compose -f deploy/compose.yaml up -d
```

Before access beyond localhost: identify an approved private host, configure TLS
and authenticated access, implement/test subdivision authorization, approve data
placement and retention, provision secrets outside Git, and verify the real URL
with positive/negative access tests. No identity provider, hosting credentials or
approved target has been supplied. The application itself has no row-level
authorization. A localhost bind is not a substitute for authorization on a shared
host. Do not expose the container port directly to the public internet.

Only the database file is mounted into the serving container; raw and private
report directories are not mounted. Prepare the database before starting Compose.
The app itself remains a local operator application, not an authenticated private
service. Streamlit's OIDC support establishes identity, not subdivision
authorization: [official authentication guidance](https://docs.streamlit.io/develop/concepts/connections/authentication).
An approved deployment must enforce server-side permitted subdivisions on all
queries, reports and downloads, rather than only hiding sidebar choices. Test
anonymous denial, permitted/forbidden subdivisions, manager-only global quality
counts, session logout and stale warehouse rejection. No authorized identity
provider, access roster or approved host has been supplied; those controls are
not claimed implemented or verified by this local Compose configuration.

Keep the production database read-only for dashboard users; rebuild with one
separate writer while the serving process is stopped. Cache invalidation uses
database modification time, and queries reject stale source/build versions.
