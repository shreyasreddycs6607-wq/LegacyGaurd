# Security, storage and measured intelligence: what was there, what was missing, what was done

Written against commit `7787648`, 28 Dec 2026. Details of the result are in [security-architecture.md](security-architecture.md).

## Baseline before any change

987 Python tests passed and 6 were skipped. The web build, its tests and the linter passed. Existing and kept as it was:
the 24 stages of Modernize, the Knowledge workspace, GnuCOBOL as the only source of expected outputs, network namespaces
and resource limits around programs that run, append-only history, and `LG_OWN_CODE` off by default.

## Gaps found, and what happened to each

| Gap | Risk | Now |
| --- | --- | --- |
| Everybody who opened the server saw and could change every project | High | Workspaces with sign-in, six roles and 404 for everybody else. Off unless `LG_ACCOUNTS=1` |
| Typed names were taken as the person who approved | High | For a signed-in user the server writes the name |
| No check of what a prompt holds before it goes to a model | High | One gate inside `engine/gemini_client.py`, for every feature |
| One reply cache for all projects | Medium | Replies for private projects are never cached |
| A batch program uploaded to a public server was compiled and run there, with the network open | High | Not run where strangers can reach the server, unless the operator sets `LG_OWN_CODE=1` |
| No ZIP upload, no limits on the size of a request | Medium | Limits, and archives are taken apart in memory |
| No way to delete a project; every version stored in full | Medium | Deletion, retention, shared and compressed texts |
| No security headers | Low | Added, with a content policy |
| Rankings and search never measured against something simple | Medium | `eval_ml.py`, with a result that speaks against a trained model |

## Not done, and why

| Asked for | State | What it needs |
| --- | --- | --- |
| A separate isolated worker for uploaded programs | Not built. A private project can be read, reviewed, converted and documented on a public server, but its tests do not run there | A second service that starts one container per run, without network. That costs money and is the owner's decision |
| PostgreSQL, object storage | Not built. SQLite in a folder that `LG_DATA_DIR` names | A paid disk or database |
| Company sign-in (OIDC, SAML), second factor, password reset by mail | Not built. An administrator adds and removes members | An identity provider |
| Encryption of the database | Not built. Use an encrypted disk | The host's disk encryption |
| A queue across several servers | Not built. One pipeline runs at a time, in one process | A worker and a queue |
| A trained test ranking in the app | Tried twice, measured, not used. It loses to the present order | Many more programs with known faults |
| Trained models for risk, failure causes, rule review order and run times | Not trained. There is no labelled data, and made-up labels would only show what was made up. Risk stays an additive rule, failure causes stay rules, and the screens say so | Decisions of real engineers |
| Checks on the live site | Not done. Nothing here was deployed | A deploy that the owner agrees to |

## Undoing it

The database only gets new tables, so the older code starts on it. It cannot read artifacts that were written after this
change, because their long texts stand in `gd_blobs`. Make a backup first (`python -m engine.guard.lifecycle backup FILE`),
and to go back put that file in place of `legacyguard.db` and deploy the commit before.
