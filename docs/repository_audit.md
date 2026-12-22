# Repository and foundation audit

Checked locally and through the GitHub connector on 20 December 2026.

- Existing repository preserved: [Alliance2k2/civicpulse-phase1](https://github.com/Alliance2k2/civicpulse-phase1).
- GitHub reports visibility **public**. Consider making the team repository
  private before any confidential project publication; visibility was not changed.
- Remote `main`: `16dca409d2fa1ff21556fc290d4d2c6f93ab5d3a`, initial foundation.
- Remote `feat/twelve-month-loader`: `441490007046e0eccb5b5168cc3e640d485a6955`,
  implemented loader, existing tests and ingestion evidence. This was the active
  local work, rather than the older stub described in the master prompt.
- The remote branch listing contains those two branches; no pull requests were
  returned. No additional teammate implementation or approved design was found
  in the inspected local repository or branch inventory. This does not claim
  access to private team messages or documents not supplied here.
- New release work is on local `feature/release-1-platform`. Original commits,
  remotes and functional source were preserved. No force-push, merge, visibility
  change or external publication was performed.
- Python 3.13.9 is installed; it meets the 3.11+ requirement. Package metadata
  supports Python 3.11. CI covers 3.11/3.13 but remote execution is pending.
- Docker is not available in this shell; the updated Dockerfile is unexecuted.
  It uses Python 3.11, nonroot execution and explicit source/config copies.
- Dependencies are pinned to locally tested versions; pip consistency passed.
  pip was repaired in the existing project environment, not replaced globally.
- Original inputs are ignored under data/raw and private_docs. All thirteen
  extracted CSV files were independently byte-compared with ZIP members.

Privacy evidence is in data/privacy_audit.json and data/git_privacy_audit.json.
The latter examines reachable local history and nonignored working files for
known source personal values without printing matching values. No public data
upload is required for either check. Audits have stated scopes and do not
establish privacy against arbitrary external auxiliary information.

An initial unrestricted substring scan flagged four command examples where
a known source value coincided with parts of two adjacent command words. The
matching values were masked during inspection. The Git/source scan now requires
word boundaries, while the derived-cell audit separately checks complete values.
These were confirmed command-text false positives, not consumer records embedded
in source. Final counts are recorded in data/git_privacy_audit.json.
