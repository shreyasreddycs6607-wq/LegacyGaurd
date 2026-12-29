"""Who did what, and when: one line for every action on the server. Lines are only ever added; the database refuses the rest.

What a line says comes from the address of the request and a short list of harmless fields. Source code, passwords and
codes are never copied into it."""
import io
import re
import zipfile
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape

from engine import db

# (method, address, what happened, where). The first that fits counts. {m} a CardDemo program, {p} a project, {t} a test.
_P, _K = r"/api/projects/(?P<p>[^/]+)", r"/api/modules/(?P<m>[^/]+)"
ACTIONS = [(m, re.compile(p + "$"), what) for m, p, what in (
    ("POST", r"/api/projects", "Created a project"),
    ("POST", _P + r"/source", "Changed the source"),
    ("POST", _P + r"/pipeline/start", "Started or continued the modernization"),
    ("POST", _P + r"/pipeline/cancel", "Stopped the modernization"),
    ("POST", _P + r"/rules", "Wrote or corrected a rule"),
    ("POST", _P + r"/rules/(?P<rule>[^/]+)/review", "Reviewed a rule"),
    ("POST", _P + r"/convert", "Converted the code"),
    ("POST", _P + r"/conversions/(?P<version>[^/]+)/decision", "Decided on a code version"),
    ("POST", _P + r"/tests/generate", "Generated tests"),
    ("POST", _P + r"/tests", "Wrote or changed a test"),
    ("POST", _P + r"/execute/cobol", "Ran the original program"),
    ("POST", _P + r"/execute/python", "Ran the converted code"),
    ("POST", _P + r"/parity/run", "Compared both programs"),
    ("POST", _P + r"/regression", "Tried new inputs"),
    ("POST", _P + r"/diagnose", "Looked for the cause of failures"),
    ("POST", _P + r"/regenerate", "Asked for a corrected version"),
    ("POST", _P + r"/approval", "Made the final decision"),
    ("POST", _P + r"/documentation/generate", "Wrote the documents"),
    ("GET", _P + r"/documentation/download", "Downloaded a document"),
    ("GET", _P + r"/export", "Downloaded the whole project"),
    ("POST", _P + r"/analyze", "Read a program for its rules"),
    ("POST", _P + r"/business-rules/extract", "Extracted business rules"),
    ("POST", _P + r"/knowledge/index", "Indexed the knowledge"),
    ("POST", _P + r"/knowledge/search", "Searched the knowledge"),
    ("POST", _P + r"/knowledge/ask", "Asked about a program"),
    ("POST", _P + r"/knowledge/ingest", "Added or changed knowledge"),
    ("POST", _P + r"/policies", "Added a policy"),
    ("POST", _P + r"/policies/decide", "Decided on a policy difference"),
    ("POST", _P + r"/feedback", "Reviewed a rule"),
    ("PATCH", _P + r"/business-rules/(?P<rule>[^/]+)", "Corrected a rule"),
    ("POST", _P + r"/business-rules/(?P<rule>[^/]+)/review", "Reviewed a rule"),
    ("POST", r"/api/samples/(?P<sample>[^/]+)/load", "Loaded a sample company"),
    ("POST", r"/api/modules", "Loaded a program"),
    ("POST", _K + r"/analyze", "Analysed a program"),
    ("POST", _K + r"/generate", "Started test generation"),
    ("POST", _K + r"/tests", "Wrote a test"),
    ("PATCH", r"/api/tests/(?P<t>[^/]+)", "Decided on or changed a test"),
    ("POST", _K + r"/parity", "Ran the accepted tests on a translation"),
    ("POST", _K + r"/parity/try", "Planted a change in a translation"),
    ("POST", _K + r"/parity/suggest-fix", "Asked for a suggested fix"),
    ("POST", _K + r"/parity/smallest", "Looked for the smallest failing input"),
    ("POST", _K + r"/parity/fresh", "Tried new inputs"),
    ("POST", _K + r"/mutation", "Measured the test strength"),
    ("POST", _K + r"/cobol-mutation", "Measured the test strength on the original"),
    ("POST", _K + r"/lost-digits", "Looked for lost digits"),
    ("POST", _K + r"/drift", "Compared compiler settings"),
    ("POST", _K + r"/understand", "Had a program explained"),
    ("POST", _K + r"/translate", "Generated a translation"),
    ("POST", _K + r"/test", "Tested a generated translation"),
    ("GET", _K + r"/test-pack", "Downloaded a test pack"),
    ("GET", _K + r"/report", "Downloaded a program report"),
    ("GET", r"/api/portfolio", "Downloaded the report of all programs"),
    ("POST", r"/api/translate/recognise", "Had a file recognised"),
    ("POST", r"/api/translate", "Converted code to another language"),
    ("GET", r"/api/translate/[^/]+/download", "Downloaded converted code"),
    ("POST", r"/api/chat", "Asked the assistant"),
    ("POST", r"/api/cobolbot", "Asked CobolBot"),
    ("POST", r"/api/settings", "Changed a server setting"),
    ("GET", r"/api/activity/export", "Downloaded the activity log"),
)]
# Screens ask for these by themselves when they open, so the same one counts once an hour.
QUIET = {"Analysed a program", "Looked for the cause of failures", "Had a file recognised"}
FIELDS = {"sample": "", "example": "example", "module": "", "file_name": "", "bundled": "", "name": "", "title": "", "status": "", "decision": "", "accept": "", "rule_id": "",
          "check_id": "", "document_type": "", "test_id": "test", "id": "", "target_arm": "for", "translation": "translation", "language": "", "source_language": "from", "target_language": "to",
          "conversion_version": "version", "from_stage": "from step", "replay_mode": "replay mode", "query": "", "question": "", "reason": "reason", "comment": "comment", "explanation": "comment",
          "instructions": "instructions", "note": "note", "file": "", "format": ""}


def words(method: str, path: str) -> tuple[str, dict] | None:
    for m, p, what in ACTIONS:
        if m == method and (hit := p.match(path)):
            return what, hit.groupdict()
    return (f"{method} {path}"[:200], {}) if method not in ("GET", "HEAD", "OPTIONS") else None


def detail(parts: dict, body: dict) -> str:
    out = [f"{'version ' if k == 'version' else ''}{v}" for k, v in parts.items() if k in ("rule", "version", "sample")]
    for k, label in FIELDS.items():
        v = body.get(k)
        if k == "accept" and isinstance(v, bool):
            v = "accepted" if v else "refused"
        if isinstance(v, (str, int, bool)) and v != "" and str(v) not in out:
            v = " ".join(str(v).split())
            out.append(f"{label + ': ' if label else ''}{v[:300]}{'…' if len(v) > 300 else ''}")
    if isinstance(body.get("changes"), dict) and body["changes"]:
        out.append("changed " + ", ".join(sorted(map(str, body["changes"])))[:200])
    if isinstance(body.get("inputs"), dict):
        out.append("inputs given")
    return "; ".join(out)


def place(parts: dict) -> str:
    if p := parts.get("p"):
        rows = db.query("SELECT name FROM pl_projects WHERE project_id=?", (p,))
        return f"{rows[0]['name']} ({p})" if rows else p
    if t := parts.get("t"):
        rows = db.query("SELECT module FROM tests WHERE id=?", (t,))
        return f"{rows[0]['module']}, test {t}" if rows else f"test {t}"
    return parts.get("m") or ""


def add(who: str, action: str, where: str = "", details: str = "", outcome: str = "Done", at: datetime | None = None) -> None:
    now = (at or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    if action in QUIET:
        since = (datetime.fromisoformat(now) - timedelta(hours=1)).isoformat(timespec="seconds")
        if db.query("SELECT 1 FROM activity WHERE who=? AND action=? AND place=? AND outcome=? AND at>? LIMIT 1", (who, action, where, outcome, since)):
            return
    db.execute("INSERT INTO activity (at, who, action, place, details, outcome) VALUES (?,?,?,?,?,?)", (now, who, action, where, details, outcome))


def rows(who: str = "", action: str = "", text: str = "", since: str = "", until: str = "", before: int = 0, limit: int = 50) -> list[dict]:
    """Newest first. `since` and `until` are moments in UTC, the second one not included."""
    sql, args = "SELECT * FROM activity WHERE 1", []
    for cond, v in (("who=?", who), ("action=?", action), ("at>=?", since), ("at<?", until), ("seq<?", before)):
        if v:
            sql, args = f"{sql} AND {cond}", [*args, v]
    if text := text.strip():
        like = "%" + re.sub(r"([\\%_])", r"\\\1", text) + "%"
        sql += " AND (who LIKE ? ESCAPE '\\' OR action LIKE ? ESCAPE '\\' OR place LIKE ? ESCAPE '\\' OR details LIKE ? ESCAPE '\\')"
        args += [like] * 4
    return db.query(sql + " ORDER BY seq DESC LIMIT ?", (*args, limit))


def choices() -> dict:
    return {"people": [r["who"] for r in db.query("SELECT DISTINCT who FROM activity ORDER BY who")],
            "actions": [r["action"] for r in db.query("SELECT DISTINCT action FROM activity ORDER BY action")],
            "total": db.query("SELECT COUNT(*) AS n FROM activity")[0]["n"]}


# --- the Excel file -------------------------------------------------------------------------------------------------

def _sheet(head: list[str], widths: list[int], lines: list[list]) -> str:
    def cell(v, style=""):
        # Text, never a formula: a comment that starts with = stays a comment.
        t = re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(v if v is not None else ""))[:32000]
        return f'<c t="inlineStr"{style}><is><t xml:space="preserve">{escape(t)}</t></is></c>'
    last = f"{chr(64 + len(head))}{len(lines) + 1}"
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'
            + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1)) + "</cols><sheetData><row>"
            + "".join(cell(h, ' s="1"') for h in head) + "</row>" + "".join("<row>" + "".join(cell(v, ' s="2"') for v in r) + "</row>" for r in lines)
            + f'</sheetData><autoFilter ref="A1:{last}"/><pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/></worksheet>')


def workbook(found: list[dict], history: list[dict], minutes: int = 0) -> bytes:
    """An .xlsx file with the log and the history of the projects. `minutes` is how far the reader's clock is ahead of UTC."""
    sign = "+" if minutes >= 0 else "-"
    zone = f"UTC{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"
    def when(s):
        t = datetime.fromisoformat(s) + timedelta(minutes=minutes)
        return [t.strftime("%Y-%m-%d"), t.strftime("%H:%M:%S")]
    sheets = [("Activity", _sheet(["Date", f"Time ({zone})", "Reviewer ID", "What", "Where", "Details", "Result"], [12, 18, 16, 38, 32, 70, 40],
                                  [[*when(r["at"]), r["who"], r["action"], r["place"], r["details"], r["outcome"]] for r in found])),
              ("Project history", _sheet(["Date", f"Time ({zone})", "Project", "Who", "Event", "About", "Details"], [12, 18, 32, 18, 34, 24, 80],
                                         [[*when(e["timestamp"]), f"{e['name']} ({e['project_id']})", e["actor_id"], e["event_type"].replace("_", " ").capitalize(),
                                           f"{e['artifact_id']}{' v' + str(e['artifact_version']) if e['artifact_version'] is not None else ''}", e["metadata"]] for e in history]))]
    ns, rel = "http://schemas.openxmlformats.org/", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    n = range(1, len(sheets) + 1)
    files = {
        "[Content_Types].xml": f'{top}<Types xmlns="{ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                               + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in n) + "</Types>",
        "_rels/.rels": f'{top}<Relationships xmlns="{ns}package/2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{top}<workbook xmlns="{ns}spreadsheetml/2006/main" xmlns:r="{rel}"><sheets>' + "".join(f'<sheet name="{t}" sheetId="{i}" r:id="rId{i}"/>' for i, (t, _) in zip(n, sheets)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'{top}<Relationships xmlns="{ns}package/2006/relationships">' + "".join(f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in n)
                                      + f'<Relationship Id="rId9" Type="{rel}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'{top}<styleSheet xmlns="{ns}spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>'
                         '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF10203A"/></patternFill></fill></fills>'
                         '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="3"><xf/><xf fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs></styleSheet>',
        **{f"xl/worksheets/sheet{i}.xml": body for i, (_, body) in zip(n, sheets)}}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return out.getvalue()


def history() -> list[dict]:
    return db.query("SELECT e.*, COALESCE(p.name, e.project_id) AS name FROM pl_events e LEFT JOIN pl_projects p USING (project_id) ORDER BY e.seq DESC LIMIT 50000")
