# CivicPulse — Phase 1

Data Foundation and Service Analytics for Vidarbha Urja Vitaran Limited (simulated client).

## Requirements

- Python 3.11 or newer
- Git
- Docker (optional)

## Set up

From the project folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe --version
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

## Run the pipeline

One command from the project folder:

```powershell
.\.venv\Scripts\python.exe -m civicpulse
```

Loads the twelve monthly CSV files from November 2025 through October 2026.
Generated tables, Parquet snapshots and the monthly run log are under `data/`.

Load or replace one month (identical reloads change nothing):

```powershell
.\.venv\Scripts\python.exe -m civicpulse --month 2025-11
```

Verify the first two months, all twelve in forward/reverse order, identical reloads,
row accounting and zero duplicate keys:

```powershell
.\.venv\Scripts\python.exe -m civicpulse --verify
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Evidence: `data/run_log.csv` and `data/verification.json`. Verification compares the
complete docket content hash as well as counts. Isolated check databases are kept
under `data/checks/`. Each monthly log entry describes the current reconciled
source partition; conflicting duplicate keys are set aside rather than guessed.
See [ingestion decisions](docs/ingestion-decisions.md) for pending business rules.

Duplicate check (returns zero rows):

```sql
SELECT DOCKET_NO, COUNT(*) AS copies
FROM complaints
GROUP BY DOCKET_NO
HAVING COUNT(*) > 1;
```

## Run with Docker

```sh
docker build -t civicpulse .
docker run --rm -v "${PWD}:/input:ro" -v civicpulse-data:/app/data civicpulse
```

## Client rules for future analytics

- A feeder fault is one event and can generate multiple dockets.
- Restoration standards differ for urban and rural consumers.
- Dockets raised during a planned shutdown do not count against the restoration standard.

The ingestion layer does not yet calculate restoration or compliance measures.

## Publish to GitHub

After installing and signing in to the GitHub CLI, create a private team repository and push:

```sh
gh auth login
gh repo create civicpulse-phase1 --private --source=. --remote=origin --push
gh repo view --web
```

Share the repository with your teammates through GitHub repository settings.
