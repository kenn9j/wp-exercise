# Review: PR #41 (CI secret scan)

## Grace review (at 22075ce)
Reviewer: Grace (agent). **1 MUST, 2 SHOULD, 2 COULD.** She verified first-hand that the repo is public, the full history is fetched, and her own pattern scan of all history found nothing; one author, the no-reply address.
| # | Finding | Response |
|---|---|---|
| MUST 1 | `main` has no branch protection, so a red `secrets` check cannot block a merge; the scan is advisory. | Owner action, put to Kenny with options. Until he decides, the PR body states the scan is **advisory**. |
| SHOULD 1 | `actions/checkout@v4` and `gitleaks-action@v2` are floating tags that run with the repo token. | Fixed: pinned to commit SHAs (v4.4.0 `11d5960`, v2.3.9 `ff98106`). |
| SHOULD 2 | No `permissions:` block. | Fixed: workflow `contents: read`; the secrets job adds `pull-requests: read` (the action lists the PR's commits). The repo default is already `read` (checked). |
| COULD 1 | `.gitignore` credential patterns are too narrow. | Fixed: keystores, SSH keys, `.netrc`/`.npmrc`/`.pypirc`, any `*credentials*.json`, `service-account*.json`; `.env.example` allowed; a note that `.gitignore` is not a control. |
| COULD 2 | A PR run scans the PR's commits only; full history is scanned by the push-to-main run. | Stated in the PR body. |
