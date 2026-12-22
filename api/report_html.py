"""HTML export of the Report screen's evaluation table (GET /api/modules/{id}/report?format=html)."""
from html import escape

COLUMNS = ("Source", "Line %", "Arm %", "Wrong expected %", "Gemini calls", "Tokens", "Seconds", "Cost USD")


def render(mid: str, report: dict) -> str:
    def row(r: dict) -> str:
        cells = (r["source"], r["line_pct"], r["arm_pct"], r.get("wrong_expected"), r["gemini_calls"],
                 f"{r['tokens_in']}/{r['tokens_out']}", r["seconds"], r["cost_usd"])
        return "<tr>" + "".join(f"<td>{escape('-' if c is None else str(c))}</td>" for c in cells) + "</tr>"

    head = "".join(f"<th>{c}</th>" for c in COLUMNS)
    rows = "".join(row(r) for r in report["rows"])
    notes = "".join(f"<li>{escape(str(a))}</li>" for a in report["assumptions"])
    return (f"<html><body style='font-family:sans-serif'><h1>LegacyGuard report: {escape(mid)}</h1>"
            f"<table border=1 cellpadding=4><tr>{head}</tr>{rows}</table>"
            f"<h2>Assumptions</h2><ul>{notes}</ul>"
            "<p>Evidence within the tested inputs. Inputs outside them were not checked.</p></body></html>")
