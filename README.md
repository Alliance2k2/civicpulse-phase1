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

Expected output: `CivicPulse pipeline stub completed successfully. No data processed.`

The stub checks the Python version, prints this message, and exits successfully. Data ingestion and analytics will be added in later tasks.

## Run with Docker

```sh
docker build -t civicpulse .
docker run --rm civicpulse
```

## Client rules for future analytics

- A feeder fault is one event and can generate multiple dockets.
- Restoration standards differ for urban and rural consumers.
- Dockets raised during a planned shutdown do not count against the restoration standard.

No restoration thresholds or input data have been supplied yet.

## Publish to GitHub

After installing and signing in to the GitHub CLI, create a private team repository and push:

```sh
gh auth login
gh repo create civicpulse-phase1 --private --source=. --remote=origin --push
gh repo view --web
```

Share the repository with your teammates through GitHub repository settings.

# Team Responsibilities

## Project: CivicPulse

The project responsibilities have been divided among four team members across six functional roles.

### Team Allocation

| S.No. | Role | Responsibility | Assigned Member | Confirmation |
|---|---|---|---|---|
| 1 | Loader | Source data ingestion and loading | Jean Habineza| Pending |
| 2 | Checks | Data validation and quality checks | Alliance | Confirmed |
| 3 | Warehouse | DuckDB schema and data storage | Anjali | Confirmed |
| 4 | Measures | KPI calculations and business metrics | Anjali | Confirmed |
| 5 | Dashboard | Data visualisation and dashboard development | Brajesh | Pending |
| 6 | Report | Analytical reporting and documentation | Anjali | Confirmed |

### Role Descriptions

**1. Loader**
- Handle source data ingestion.
- Load incoming datasets into the pipeline.
- Ensure data is available for subsequent processing.

**2. Checks**
- Perform data quality checks.
- Identify invalid and incomplete records.
- Define validation rules and reason codes.

**3. Warehouse**
- Design DuckDB database tables.
- Manage structured data storage.
- Define table relationships and schemas.

**4. Measures**
- Define business KPIs.
- Develop SQL-based calculations.
- Ensure metrics follow the agreed business requirements.

**5. Dashboard**
- Develop data visualisations.
- Present important business metrics.
- Make analytical results easy to understand.

**6. Report**
- Prepare analytical reports.
- Document findings and observations.
- Communicate project outcomes.

### Team Agreement

Each team member is expected to confirm their assigned responsibility in the team communication channel.

The responsibility allocation will be reviewed and updated if the team agrees to any changes.
