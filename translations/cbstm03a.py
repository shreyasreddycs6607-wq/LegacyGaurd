"""Python translation of CBSTM03A (with CBSTM03B, the subroutine that does its file I/O): one account
statement per cross-reference record, as 80-byte text lines (STMTFILE) and 100-byte HTML lines (HTMLFILE).

First every transaction in TRNXFILE (350-byte COSTM01, read in key order: card number, then transaction id)
is loaded into a table of 51 cards x 10 transactions. Then, for each XREFFILE record in key order, the
customer and account are read by key and the statement is written with that card's transactions and total.

Kept on purpose, as GnuCOBOL runs it:
- The table is one block of memory without subscript checks: a card's 11th transaction lands on the next
  card's slot. It is modelled here as that block (a card with more than 10 transactions, or more than 51
  cards, behaves as in the original only while it stays inside the table).
- Names and the address's last line are built with STRING ... DELIMITED BY ' ', so a first name with a space
  in it is cut there; the HTML lines stop at the first double space."""
from decimal import Decimal

from runner.paths import MISSING
from translations._cobol import indexed, num, records

MID = "CBSTM03A"
CARD, TRAN, CARDS, TRANS = 16, 334, 51, 10
SLOT = CARD + TRANS * TRAN
TD, TDE, TRS, TRE = "<td>", "</td>", "<tr>", "</tr>"
L10 = '<td colspan="3" style="padding:0px 5px;background-color:#1d1d96b3;">'
L15 = '<td colspan="3" style="padding:0px 5px;background-color:#FFAF33;">'
L22 = '<td colspan="3" style="padding:0px 5px;background-color:#f2f2f2;">'
L30 = '<td colspan="3" style="padding:0px 5px;background-color:#33FFD1; text-align:center;">'


def td(width, colour, align):
    return f'<td style="width:{width}%; padding:0px 5px; background-color:#{colour}; text-align:{align};">'


HEAD = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">', "<title>HTML Table Layout</title>",
        "</head>", '<body style="margin:0px;">',
        '<table  align="center" frame="box" style="width:70%; font:12px Segoe UI,sans-serif;">', TRS, L10]
BANK = [TDE, TRE, TRS, L15, '<p style="font-size:16px">Bank of XYZ</p>', "<p>410 Terry Ave N</p>",
        "<p>Seattle WA 99999</p>", TDE, TRE, TRS, L22]
COLUMNS = [TDE, TRE, TRS, L30, '<p style="font-size:16px">Transaction Summary</p>', TDE, TRE, TRS,
           td(25, "33FF5E", "left"), '<p style="font-size:16px">Tran ID</p>', TDE,
           td(55, "33FF5E", "left"), '<p style="font-size:16px">Tran Details</p>', TDE,
           td(20, "33FF5E", "right"), '<p style="font-size:16px">Amount</p>', TDE, TRE]
FOOT = [TRS, L10, "<h3>End of Statement</h3>", TDE, TRE, "</table>", "</body>", "</html>"]
DASH = "-" * 80


def upto(s: str, delim: str) -> str:  # STRING ... DELIMITED BY delim
    i = s.find(delim)
    return s if i < 0 else s[:i]


def amount(v: Decimal, zeros: bool) -> str:
    """PIC 9(9).99- (zeros=True) or Z(9).99-: 13 characters, the sign after the digits."""
    cents = int(abs(v) * 100) % 10 ** 11
    digits = f"{cents // 100:09d}"
    if not zeros:
        digits = digits.lstrip("0").rjust(9)
    return f"{digits}.{cents % 100:02d}{'-' if v < 0 else ' '}"


def abend(out, res, what, rc):
    out += [f"ERROR {what}", f"RETURN CODE: {rc}", "ABENDING PROGRAM", "CEE3ABD: ABEND (NO CODE GIVEN)"]
    return {"rc": 16, "stdout": "\n".join(out), **res}


def run(files: dict) -> dict:
    # OPEN OUTPUT STMT-FILE HTML-FILE has no FILE STATUS: a failed OPEN stops the run (return code 1)
    # TRACE: COBOL L293 (PROCEDURE DIVISION)
    if (files or {}).get("STMTFILE") == MISSING:
        return {"rc": 1, "stdout": ""}
    if (files or {}).get("HTMLFILE") == MISSING:
        return {"rc": 1, "stdout": "", "STMTFILE": []}
    out, res = [], {"STMTFILE": [], "HTMLFILE": []}
    stmt, html = res["STMTFILE"], res["HTMLFILE"]
    got = {}
    for key, n in (("TRNXFILE", 350), ("XREFFILE", 50), ("CUSTFILE", 500), ("ACCTFILE", 300)):
        got[key] = records(MID, key, files, n)
    # TRACE: COBOL L730-L762 (8100-TRNXFILE-OPEN)
    if got["TRNXFILE"] == MISSING:
        return abend(out, res, "OPENING TRNXFILE", "35")
    trnx = list(indexed(got["TRNXFILE"], 32).values())
    if not trnx:
        return abend(out, res, "READING TRNXFILE", "10")
    # The load loop (8500-READTRNX-READ), on the table as one block of memory
    mem = [" "] * (CARDS * SLOT)
    counts = [0] * (CARDS + 1)

    def put(at, text):
        if 0 <= at and at + len(text) <= len(mem):  # ponytail: writes past the table are not modelled
            mem[at:at + len(text)] = text

    # TRACE: COBOL L818-L847 (8500-READTRNX-READ)
    cr, tr, save = 1, 0, trnx[0][:16]
    for t in trnx:
        if t[:16] == save:
            tr += 1
        else:
            if cr <= CARDS:
                counts[cr] = tr
            cr, tr = cr + 1, 1
        put((cr - 1) * SLOT, t[:16])
        put((cr - 1) * SLOT + CARD + (tr - 1) * TRAN, t[16:350])
        save = t[:16]
    if cr <= CARDS:
        counts[cr] = tr
    # TRACE: COBOL L765-L781 (8200-XREFFILE-OPEN), L783-L799 (8300-CUSTFILE-OPEN), L801-L816 (8400-ACCTFILE-OPEN)
    for key, name in (("XREFFILE", "XREFFILE"), ("CUSTFILE", "CUSTFILE"), ("ACCTFILE", "ACCTFILE")):
        if got[key] == MISSING:
            return abend(out, res, f"OPENING {name}", "35")
    custs, accts = indexed(got["CUSTFILE"], 9), indexed(got["ACCTFILE"], 11)
    # TRACE: COBOL L316-L339 (1000-MAINLINE), L345-L366 (1000-XREFFILE-GET-NEXT)
    for x in indexed(got["XREFFILE"], 16).values():
        # TRACE: COBOL L368-L390 (2000-CUSTFILE-GET)
        cust = custs.get(x[16:25])
        if cust is None:
            return abend(out, res, "READING CUSTFILE", "23")
        # TRACE: COBOL L392-L414 (3000-ACCTFILE-GET)
        acct = accts.get(x[25:36])
        if acct is None:
            return abend(out, res, "READING ACCTFILE", "23")
        # 5000-CREATE-STATEMENT
        # TRACE: COBOL L458-L504 (5000-CREATE-STATEMENT), L506-L552 (5100-WRITE-HTML-HEADER), L558-L669 (5200-WRITE-HTML-NMADBS)
        stmt.append("*" * 31 + "START OF STATEMENT" + "*" * 31)
        acct_id = acct[:11].ljust(20)
        html += HEAD + [f"<h3>Statement for Account Number: {acct_id}</h3>"] + BANK
        name = "".join(upto(cust[a:a + 25], " ") + " " for a in (9, 34, 59)).ljust(75)[:75]
        add1, add2 = cust[84:134], cust[134:184]
        add3 = "".join(upto(f, " ") + " " for f in (cust[184:234], cust[234:236], cust[236:239], cust[239:249]))
        add3 = add3.ljust(80)[:80]
        bal = amount(num(acct, 12, 12, 2, True), True)
        fico = cust[329:332].ljust(20)
        html += ['<p style="font-size:16px">' + upto(name[:50], "  ") + "  </p>"]
        html += ["<p>" + upto(a, "  ") + "  </p>" for a in (add1, add2, add3)]
        html += [TDE, TRE, TRS, L30, '<p style="font-size:16px">Basic Details</p>', TDE, TRE, TRS, L22,
                 f"<p>Account ID         : {acct_id}</p>", f"<p>Current Balance    : {bal}</p>",
                 f"<p>FICO Score         : {fico}</p>"] + COLUMNS
        stmt += [name + " " * 5, add1 + " " * 30, add2 + " " * 30, add3, DASH,
                 " " * 33 + "Basic Details ".ljust(14) + " " * 33, DASH,
                 "Account ID         :" + acct_id + " " * 40, "Current Balance    :" + bal + " " * 47,
                 "FICO Score         :" + fico + " " * 40, DASH,
                 " " * 30 + "TRANSACTION SUMMARY " + " " * 30, DASH,
                 "Tran ID         " + "Tran Details    ".ljust(51) + "  Tran Amount", DASH]
        # 4000-TRNXFILE-GET
        # TRACE: COBOL L416-L456 (4000-TRNXFILE-GET)
        total, card = Decimal(0), x[:16]
        for c in range(1, cr + 1):
            base = (c - 1) * SLOT
            if base + CARD > len(mem) or "".join(mem[base:base + CARD]) > card:
                break
            if "".join(mem[base:base + CARD]) != card:
                continue
            for t in range(1, (counts[c] if c <= CARDS else 0) + 1):
                # TRACE: COBOL L675-L723 (6000-WRITE-TRANS)
                at = base + CARD + (t - 1) * TRAN
                rest = "".join(mem[at:at + TRAN])
                tid, desc, amt = rest[:16], rest[32:81], num(rest, 132, 11, 2, True)
                shown = amount(amt, False)
                stmt.append(tid + " " + desc + "$" + shown)
                html += [TRS, td(25, "f2f2f2", "left"), f"<p>{tid}</p>", TDE, td(55, "f2f2f2", "left"),
                         f"<p>{desc}</p>", TDE, td(20, "f2f2f2", "right"), f"<p>{shown}</p>", TDE, TRE]
                total += amt
        stmt += [DASH, "Total EXP:" + " " * 56 + "$" + amount(total, False),
                 "*" * 32 + "END OF STATEMENT" + "*" * 32]
        html += FOOT
    res["STMTFILE"] = [s.ljust(80)[:80] for s in stmt]
    res["HTMLFILE"] = [h.ljust(100)[:100] for h in html]
    return {"rc": 0, "stdout": "", **res}
