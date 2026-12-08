# Review: PR #46 (Independent review answers and submission docs)

Reviewer: separate reviewer subagent (claude-sonnet-5-5) that did not write this PR. **Verdict: changes requested (1 MUST, 2 SHOULD, 3 COULD).** It reproduced 226 tests, dbt fixtures PASS=35, demo PASS=32 WARN=3 and 0 differences; it found the new monitor did not change existing metrics, and no secrets, paths or emails.
| # | Sev | Finding | Response (c0569be) |
|---|---|---|---|
| 1 | must | Clock and walkthrough framing in the README. | Partly accepted: "for the walkthrough" and "before the clock" removed; section renamed "Human decisions". "Pre-clock work" kept: the handover requires the disclosure, and the independent review asked for it to stay visible. |
| 2 | should | The expected demo output did not match the printed lines. | Fixed: the real lines are pasted. |
| 3 | should | War stories cite decision 0004, which is not on main yet, and name individuals against failures. | Fixed: 0004 is referenced via #43; neutral wording. |
| 4 | could | No negative test for one customer per conversation; "Enforced" overclaims. | README now says it runs on fixtures and demo data; no negative fixture yet. |
| 5 | could | Awkward import in the test. | Fixed. |
| 6 | could | C001 story facts not checked by the reviewer. | Checked by WP-Builder against the demo DB before the first commit (40 history turns, 22 Jan to 12 Jun; H0128 replaced by R0003; R0021 late). |

### Follow-up (Kenny: fix fully, 12:23)
| # | Response |
|---|---|
| 1 | Fully fixed: section renamed "Preparation before the build" ("before any code"); no clock or walkthrough wording remains; the disclosure itself stays. |
| 4 | Fixed: negative test `src/pipeline/tests/test_ownership_rule.py` runs the dbt test SQL against two customers in one conversation (flagged) and a clean case (passes). |
