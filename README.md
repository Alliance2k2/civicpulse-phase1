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
