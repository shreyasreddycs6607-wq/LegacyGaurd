# Security, privacy and storage

What protects whom, where it is enforced and what it does not do. No certification or legal compliance is claimed.

## Where things are enforced

```
browser -> api/guard.py (session, origin, size, project, role) -> routes -> engine/guard/lifecycle.py, store.py -> SQLite
                                                                        \-> engine/gemini_client.call_json
                                                                              -> engine/guard/policy.gate (rules, masking, log) -> model
```

- **Guard** stands before every route. A new route under `/api/projects/{id}` is covered without anybody adding it, and
  `tests/test_guard.py` calls every such route the app has as another workspace and as a stranger.
- **The gate** is inside the only function that calls a model. It runs before the reply cache is read.
- **Expected outputs** still come from GnuCOBOL only. Nothing here changes that.

## Threats

| Who | What | What stops it | What is left |
| --- | --- | --- | --- |
| Member of another workspace | Opens, lists, changes or deletes a project by its id | Guard answers 404, the same as for an id that does not exist | A fault in the server itself |
| Member with a small role | Approves, converts, deletes | The right that a route needs, checked on the server; a refusal is recorded | |
| Another website | Uses the session of a signed-in user | `SameSite=Strict`, `HttpOnly`, a check of `Origin` | |
| Someone who guesses passwords | Tries many | scrypt, the same answer for a wrong name, 10 tries a minute for each name | No second factor |
| Hostile upload | Path out of the folder, link, archive bomb, a program named as text | Everything is read in memory within limits, names are labels and never paths on disk | |
| Hostile program | Reads the server or reaches the network | On a public server it does not run. Elsewhere: namespaces, a guest user, limits on time, memory and output | Without namespaces only the limits hold, and the app then refuses to run |
| Text in COBOL that gives orders to the model | Wrong code or rules | A model's answer is a proposal: the parser checks lines, GnuCOBOL checks behaviour, a person approves | A misleading explanation |
| The model's provider | Reads code | The rules below, masking | What the patterns do not know |
| Operator of the server | Reads the database | Not stopped | Choose the host with that in mind |

## Roles

| | Read | Change | Run | Convert | Review rules | Approve | Download | History of the workspace | Classify | Members, deletion |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Administrator | x | x | x | x | x | x | x | x | x | x |
| Mainframe engineer | x | x | x | x | x | x | x | | x | |
| Modernization developer | x | x | x | x | | | x | | | |
| QA engineer | x | | x | | | | x | | | |
| Business analyst | x | | | | | | x | | | |
| Auditor | x | | | | | | x | x | | |

## What a model may read

| Mode (`LG_PRIVACY_MODE`) | Public | Private | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| `public_demo`, the default | configured provider | stays here | stays here | stays here |
| `enterprise_cloud` | configured provider | approved provider | approved provider | stays here |
| `private` | local model | local model | local model | local model |

- A new private project is "private" until an engineer or administrator says that it is open source or made up. When a
  secret, a personal value or a remark such as "company confidential" is found, it starts as restricted or confidential.
- The approved provider is Vertex AI in the operator's own Google Cloud project (`LG_APPROVED_PROVIDER=vertex`).
- A workspace can choose "local model only". It cannot loosen what the server allows.
- A wrong name for the mode counts as `private`.
- Without accounts, a program that somebody brings to Modernize is sent masked, and not at all when a secret is found. Convert code
  has no projects: it always masks and sends, except in the mode `private`.
- The log keeps time, task, model, result and how many values were masked. It never keeps the prompt.

Masking uses fixed patterns and check digits: keys, tokens, passwords beside a telling name, connection strings, email,
phone, card, Aadhaar, PAN, SSN, IBAN. Placeholders such as `[ACCOUNT_001]` are put back in the answer on this server and the
list of values stays in memory. Values in the published CardDemo sample are left alone. **It misses a secret that nothing
names as one** (measured in [eval/ml.md](../eval/ml.md)), so code that must not leave a company needs the mode `private`.

## Uploads and requests

| Limit | Default | Setting |
| --- | --- | --- |
| One source file | 2 MB | `LG_MAX_FILE_BYTES` |
| One upload | 20 MB | `LG_MAX_UPLOAD_BYTES` |
| An archive when unpacked | 50 MB | `LG_MAX_UNPACKED_BYTES` |
| Files, folders deep, seconds to unpack | 200, 8, 20 | `LG_MAX_FILES` |
| A workspace | 200 MB, 100 projects | `LG_WORKSPACE_BYTES`, `LG_WORKSPACE_PROJECTS` |
| Uploads, sign-ins, new workspaces | 20 a minute, 60 a minute, 5 an hour for each address | |

Behind a proxy all visitors can share one address, so these last limits then count for everybody together.

## What is stored, and for how long

| What | Where | Removed |
| --- | --- | --- |
| Source, code, tests, results, documents | `pl_artifacts`; texts from 512 characters in `gd_blobs`, once for each workspace, compressed | with the project |
| Rules and search index | `ki_state`, `ki_chunks` | with the project |
| Who did what, with file names | `pl_events`, `gd_audit` | never: the database refuses it |
| Requests to a model, without text | `gd_model_requests` | with the project |
| Sessions | `gd_sessions`, as hashes | after 12 hours, at sign-out, or when the role changes |
| Replies of a model | `cache/`, only for public code | by hand |

- **Deleting** closes the project at once, waits for its pipeline, then removes rows and unshared texts in one transaction.
  A server that stops in between finishes when it starts again. Backups made before still hold the project.
- **Retention** is set for each workspace. The screen shows what is due before it goes. A project with a decision by an
  engineer is never removed by it.
- **Texts are never shared between workspaces**, so storage does not tell anyone that somebody else has the same file.
- Measured on one full pipeline of the banking example and five more comparisons: 285 KB of versions take 31 KB. The
  search index takes 139 KB and is not compressed.

## Settings for a private server

```
LG_ACCOUNTS=1
LG_DATA_DIR=/data            # a mounted, encrypted disk
LG_DATA_DURABLE=1            # only when that is true: the app repeats it to users
LG_PRIVACY_MODE=private      # with LG_BACKEND=ollama
```

Do not set `LG_OWN_CODE=1` or `LG_WEAK_ISOLATION=1` on a server that strangers can reach. `GET /api/ready` says what works.

## Backup and restore

`python -m engine.guard.lifecycle backup /backups/lg.db` copies the database while the server runs and checks it. The file
holds private code: keep it encrypted and delete it on schedule. To restore, stop the server and put the file at
`$LG_DATA_DIR/legacyguard.db`. A test opens a backup and reads a project from it.
