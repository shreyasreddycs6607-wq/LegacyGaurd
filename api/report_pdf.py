"""PDF verification reports: one per program (GET /api/modules/{id}/report?format=pdf) and one for every
program (GET /api/portfolio?format=pdf)."""
from datetime import datetime, timezone

from fpdf import FPDF

from runner.branches import all_arms, program_map
from runner.programs import patched_source
from fpdf.fonts import FontFace

EVIDENCE = "Evidence within the tested inputs. Inputs outside them were not checked."
SOURCES = {"sample_data": "Shipped sample data", "baseline": "One-shot Gemini baseline", "legacyguard": "LegacyGuard"}
AUTHORS = {"fault-injection": "LegacyGuard (missing file)", "layout": "LegacyGuard (layout)", "engineer": "Engineer"}
HEAD = FontFace(emphasis="BOLD", fill_color=(226, 232, 240))


def _t(v) -> str:
    """Text the built-in PDF fonts can draw (Latin-1); None shows as a dash."""
    return "-" if v is None else str(v).encode("latin-1", "replace").decode("latin-1")


def _author(t: dict) -> str:
    model = t.get("model") or "gemini"
    return AUTHORS.get(t["source"]) or ("Gemini" if model.startswith("gemini") else model)


def _pct(v) -> str:
    return "-" if v is None else f"{v:.1f}%"


class _Doc(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("helvetica", size=8)
        self.cell(0, 5, EVIDENCE, align="L")
        self.set_x(self.l_margin)
        self.cell(0, 5, f"Page {self.page_no()} of {{nb}}", align="R")

    def title_block(self, title: str):
        self.add_page()
        self.set_font("helvetica", "B", 18)
        self.multi_cell(0, 9, _t(title), new_x="LMARGIN", new_y="NEXT")
        self.para(f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by LegacyGuard. An AI model proposes test inputs. "
                  "The original COBOL program, run on GnuCOBOL, produces every expected output.")

    def section(self, text: str):
        if self.will_page_break(24):  # keep a heading with the first lines under it
            self.add_page()
        self.ln(3)
        self.set_font("helvetica", "B", 13)
        self.multi_cell(0, 7, _t(text), new_x="LMARGIN", new_y="NEXT")

    def para(self, text: str, bold: bool = False):
        self.set_font("helvetica", "B" if bold else "", 10)
        self.multi_cell(0, 5, _t(text), align="L", new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def grid(self, head: tuple, rows: list, widths: tuple):
        self.set_font("helvetica", size=8.5)
        with self.table(col_widths=widths, headings_style=HEAD, line_height=4.6, text_align="LEFT", padding=1) as t:
            for r in [head, *rows]:
                t.row([_t(c) for c in r])
        self.ln(2)


def _parity_rows(par: dict) -> list[tuple]:
    bug = "caught" if par["bug_caught"] else "missed"
    return [("Correct translation", f"{par['passed']} of {par['run']}", "all match" if par["passed"] == par["run"] else "differences found"),
            ("Copy with a planted bug", f"{par['bug_passed']} of {par['run']}", f"planted bug {bug}")]


def _eval_row(r: dict) -> tuple:
    return (SOURCES.get(r["source"], r["source"]), _pct(r["line_pct"]), _pct(r["arm_pct"]),
            f"{_pct(r['wrong_expected'])} of guesses" if r["source"] == "baseline" else "none: GnuCOBOL decides",
            r["gemini_calls"], r["seconds"], f"${r['cost_usd']:.4f}")


EVAL_HEAD = ("Source", "Line", "Arm", "Wrong expected outputs", "Gemini calls", "Seconds", "Est. cost")


def _closing(d: _Doc, res: dict):
    """The assumptions every figure rests on."""
    d.section("Assumptions")
    for a in res.get("assumptions", []):
        d.para(f"- {a}")


def _measured(res: dict) -> str:
    return f"Measured by eval.py on {res.get('generated_at', '-')}, {res.get('runs_per_source', '-')} run(s) per source."


def module(mid: str, res: dict, tests: list[dict], par: dict | None) -> bytes:
    """res is the Report JSON; tests are the accepted ones; par is main._live_parity's result or None."""
    d = _Doc()
    d.title_block(f"Verification report: {mid}")
    d.para(EVIDENCE, bold=True)

    d.section("Coverage")
    job = next((j for j in res.get("jobs", []) if j["status"] == "done"), None)
    if job:
        d.para(f"Latest finished generation ({job['job_id']}, {job['created_at']}): {_pct(job['line_pct'])} of lines and "
               f"{_pct(job['arm_pct'])} of branch arms. This counts every test that generation ran, accepted or not.")
    else:
        d.para("No finished test generation for this program yet.")

    dead = [a for a in all_arms(program_map(patched_source(mid))) if a.get("dead")]
    if dead:
        d.section("Dead code found")
        d.grid(("Arm", "Why it can never run"), [(a["id"], a["dead"] + (f" Lines {a['start']}-{a['end']} never execute." if a["start"] else ""))
                                                 for a in dead], (14, 86))

    d.section("Parity: Python translation against GnuCOBOL")
    if par is None:
        d.para("Not run: it needs at least one accepted test and a Python translation.")
    elif "error" in par:
        d.para(f"Could not run: {par['error']}")
    else:
        d.grid(("Translation", "Accepted tests that match", "Result"), _parity_rows(par), (40, 35, 25))
        if par.get("not_compared"):
            d.para(f"{par['not_compared']} more accepted tests make a file operation fail. They record how the original handles I/O "
                   "errors and are not compared: the translation has no file operations.")

    d.section("Mutation score")
    m = res.get("mutation")
    if m:
        d.para(f"{m['caught']} of {m['mutants']} single-change copies of the correct translation were caught by the "
               f"{m['tests']} tests accepted when it ran. {m['note']}")
        if m["survivors"]:
            d.grid(("Line", "Change the tests did not notice"), [(s["line"], s["change"]) for s in m["survivors"]], (12, 88))
    else:
        d.para("Not run yet.")

    d.section("Bugs planted in the COBOL")
    m = res.get("cobol_mutation")
    if m:
        d.para(f"{m['caught']} of {m['mutants']} copies of {mid} with one change each were caught by the {m['tests']} tests accepted "
               f"when it ran ({m['of']} such changes are possible). {m['note']}")
        if m["survivors"]:
            d.grid(("Line", "Change the tests did not notice", "The line in the program"),
                   [(s["line"], s["change"], s["code"]) for s in m["survivors"]], (8, 46, 46))
    else:
        d.para("Not run yet.")

    d.section("Results too big for their field")
    m = res.get("lost_digits")
    if m and m["lost"]:
        d.para(f"With the {m['tests']} tests accepted when this ran, the original drops leading digits (or a minus sign) at these "
               f"statements and carries on without an error. A translation has to do the same, or the team has to agree to the "
               f"change. {m['watched']} statements were watched.")
        d.grid(("Line", "Statement", "Shown by"), [(s["line"], s["code"], ", ".join(s["tests"][:6])) for s in m["lost"]], (8, 62, 30))
    elif m:
        d.para(f"None of the {m['tests']} accepted tests makes a result too big for its field ({m['watched']} statements were watched).")
    else:
        d.para("Not run yet.")

    d.section("Evaluation: sample data, one-shot Gemini baseline and LegacyGuard")
    if res.get("rows"):
        d.grid(EVAL_HEAD, [_eval_row(r) for r in res["rows"]], (24, 10, 10, 24, 11, 10, 11))
        d.para(_measured(res))
    else:
        d.para("This program has not been evaluated against the baseline yet.")

    d.section(f"Accepted tests ({len(tests)})")
    if tests:
        d.grid(("Test", "Target arm", "Written by", "Hit its target", "Rationale"),
               [(t["id"], t["target_arm"] or "-", _author(t),
                 "-" if not t["target_arm"] else "yes" if t["status"] == "verified" else "no",
                 t["rationale"]) for t in tests], (9, 14, 19, 11, 47))
    else:
        d.para("None yet.")

    _closing(d, res)
    return bytes(d.output())


def portfolio(rows: list[dict], res: dict) -> bytes:
    """rows are GET /api/portfolio's programs; res is eval.py's results (baseline rows and assumptions)."""
    d = _Doc(orientation="landscape")
    d.title_block(f"Portfolio verification report: {len(rows)} programs")
    d.para(EVIDENCE, bold=True)
    ready = [r for r in rows if r["status"] == "ready"]
    d.section(f"Programs that run on GnuCOBOL ({len(ready)})")

    def line(r):
        p = r["parity"]
        bad = p is None or "error" in p
        return (r["id"], _pct(r["line_pct"]), _pct(r["arm_pct"]), f"{r['accepted']} of {r['tests']}" if r["tests"] else "-",
                ("could not run" if p else "-") if bad else f"{p['passed']} of {p['run']}",
                "-" if bad else "caught" if p["bug_caught"] else "missed",
                f"{r['mutation']['caught']} of {r['mutation']['mutants']}" if r["mutation"] else "-")
    d.grid(("Program", "Line", "Arm", "Tests accepted", "Parity: tests that match", "Planted bug", "Mutants caught"),
           [line(r) for r in ready], (16, 10, 10, 15, 20, 14, 15))
    d.para("A dash means not measured yet. Coverage is from each program's latest finished generation.")
    if on_stand_in := [r["id"] for r in ready if "stand-in" in r["reason"]]:
        d.para(f"These {len(on_stand_in)} need CICS, DB2, IMS or MQ and run on LegacyGuard's stand-in for those, not on a mainframe: "
               + ", ".join(on_stand_in) + ".")
    d.section("Evaluation: sample data, one-shot Gemini baseline and LegacyGuard")
    ev = [(m["module"], *_eval_row(r)) for m in res.get("modules", []) for r in m["rows"]]
    if ev:
        d.grid(("Program", *EVAL_HEAD), ev, (13, 20, 9, 9, 20, 11, 9, 9))
        d.para(f"{_measured(res)} Programs not listed have not been evaluated against the baseline.")
    else:
        d.para("No program has been evaluated against the baseline yet.")
    rest = [r for r in rows if r["status"] != "ready"]
    d.section(f"Programs not run on their own ({len(rest)})")
    d.grid(("Program", "Status", "Reason"), [(r["id"], r["status"], r["reason"].split("\n")[0].rstrip(":")) for r in rest], (16, 14, 70))
    _closing(d, res)
    return bytes(d.output())
