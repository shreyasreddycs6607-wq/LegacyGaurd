# Bring your own COBOL

For modernization engineers who want to try LegacyGuard on their own batch program.

## Read this first: where your code goes

- **The free Gemini tier is for open-source code only.** Analyze and Generate send program text to Gemini. If the program belongs to a client, do not use the free tier: use Vertex AI in the client's own Google Cloud project and region (the rule in [pilot.md](pilot.md)). `engine/gemini_client.py` is the only place the app calls Gemini, so that is the one place to switch the endpoint.
- **Do not upload client code to the shared demo site.** The demo (https://legacyguard-cbc7.onrender.com) runs on a free Render instance that anyone can reach; an upload is stored on that server's disk. Run LegacyGuard on your own machine or inside the client's environment instead (README: "How to run locally").
- Test data stays local. Only record layouts and the field values Gemini proposes are sent, never production data files.
- The API key stays in the server's `.env`; never paste it into chat, tickets or the UI.

## Upload a program

In the app: Home, choose a `.cbl` or `.cob` file. Over the API (contract in [contracts.md](contracts.md)):

```powershell
curl -X POST http://localhost:8000/api/modules `
  -F "file=@MYPROG.cbl" `
  -F "copybooks=@CUSTREC.cpy" -F "copybooks=@ACCTREC.cpy"
```

- The program is registered under its `PROGRAM-ID`, not its file name.
- Send every copybook the program `COPY`s, one `copybooks` field each. Name each file after the copybook (`COPY CUSTREC.` needs `CUSTREC.cpy`); GnuCOBOL looks copybooks up by that name in the stored folder.
- A rejected upload still appears in `GET /api/modules` with its reason, and the POST returns 400 with the same reason.

## Statuses

| Status | Meaning | What to do |
|---|---|---|
| `ready` | Compiles and has a test harness. Analyze, Generate, Parity work. | Continue in the app. |
| `unsupported` | Uses `EXEC CICS` or `EXEC SQL`, or compiles but has no harness yet. | See below. |
| `failed` | `cobc` rejected it. The reason holds the compiler's message. | Fix the source or a missing copybook, upload again. |

## What makes a program unsupported

- **Online or database calls**: `EXEC CICS`, `EXEC SQL` (including `INCLUDE SQLCA`-style database copybooks). GnuCOBOL cannot run them here; this prototype covers batch programs.
- **Needs a terminal**: `SCREEN SECTION`, or `ACCEPT` from the keyboard. There is no one to type.
- **No harness yet**: the program compiles, but nothing has been generated to load its files, call it and unload its outputs. Until the harness generator (`runner/gen_harness.py`) is merged, only CBACT04C has one, so an uploaded batch program stops at this status. That is expected, not a bug in your upload.
- **Not a main program**: user-defined functions (`FUNCTION-ID`) and subprograms that only work when another program calls them with arguments need a different driver than the batch pattern.

A quick local check before uploading, which applies the same CICS/SQL rule and also flags terminal use:

```powershell
python scripts/assess_cobol.py MYPROG.cbl
```

It prints counts and names only, and compiles only if you add `--compile` and `cobc` is on PATH.

## What you get when it works

Evidence within the tested inputs: the original program, run on GnuCOBOL, produces the expected outputs; line and arm coverage are measured; a Python translation is checked field by field. It is not proof the translation is correct for every input, and GnuCOBOL output does not replace a check on your mainframe runtime.

## Compile settings that matter

The app compiles with `-std=ibm -fsign=EBCDIC`. Without `-fsign=EBCDIC`, negative signed fields in IBM-style data are silently read as positive. If your program uses packed decimal (`COMP-3`), binary, `REDEFINES` or `OCCURS`, see [codec-support.md](codec-support.md) for what the record codec handles.

## Known gaps (found while writing this)

- No upload flow was changed or tested for this document: I could not run `cobc` here, so the upload steps above come from reading `api/main.py` and `engine/modules.py`, not from a live run.
- The upload route has no size limit or sign-in; another reason not to expose it with client code.
