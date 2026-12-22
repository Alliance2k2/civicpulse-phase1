# Authorized hosting preparation

The existing URL is a localhost development service, not an authenticated hosted
deployment. Verify it at execution time; do not invent an external URL.

`deploy/compose.yaml` prepares a local/private container with a read-only warehouse
mount, nonroot image user, no privilege escalation, health check and host binding
to 127.0.0.1. The image is built from explicitly copied source/config folders;
raw files and PDFs stay outside the image. Docker is unavailable in the current
environment, so this configuration is NOT VERIFIED at runtime.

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

Keep the production database read-only for dashboard users; rebuild with one
separate writer while the serving process is stopped. Cache invalidation uses
database modification time, and queries reject stale source/build versions.
