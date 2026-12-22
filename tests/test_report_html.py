from api.report_html import render

ROW = {"source": "legacyguard", "line_pct": 74.5, "arm_pct": 63.0, "wrong_expected": 0, "gemini_calls": 4,
       "tokens_in": 53068, "tokens_out": 10005, "seconds": 148.7, "cost_usd": 0.012}


def test_render_lists_rows_assumptions_and_the_evidence_line():
    out = render("CBACT04C", {"rows": [ROW], "assumptions": ["Batch programs only"]})
    assert "<td>legacyguard</td><td>74.5</td><td>63.0</td>" in out
    assert "<td>53068/10005</td>" in out
    assert "<li>Batch programs only</li>" in out
    assert "Evidence within the tested inputs" in out
    assert "guaranteed" not in out


def test_render_escapes_text():
    out = render("<b>X</b>", {"rows": [{**ROW, "source": "<script>"}], "assumptions": ["a & b"]})
    assert "<script>" not in out and "&lt;script&gt;" in out
    assert "&lt;b&gt;X&lt;/b&gt;" in out and "a &amp; b" in out


def test_missing_values_are_a_dash():
    row = {"source": "legacyguard", "line_pct": 100.0, "arm_pct": None, "gemini_calls": 0, "tokens_in": 0,
           "tokens_out": 0, "seconds": 0.1, "cost_usd": 0.0}  # COBSWAIT has no branches
    html = render("COBSWAIT", {"rows": [row], "assumptions": []})
    assert "None" not in html and "<td>100.0</td><td>-</td><td>-</td>" in html
