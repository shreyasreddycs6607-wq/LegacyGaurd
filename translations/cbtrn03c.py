"""Python translation of CBTRN03C: the daily transaction report. Reads TRANFILE (350-byte CVTRA05Y, in file
order) and writes TRANREPT (133-byte lines) for the date range in DATEPARM, with headers every 20 lines,
account totals when the card changes, then page and grand totals.

Legacy behaviour kept on purpose, all confirmed against GnuCOBOL:
- A transaction whose processing date is outside the range ends the whole report (the IF ... ELSE NEXT
  SENTENCE jumps past the loop): no totals are written after it.
- At end of file the last transaction's amount is added to the page total a second time, and the last
  account's total is never written.
- An empty TRANFILE writes nothing (its blank record fails the date test)."""
from decimal import Decimal

from runner.paths import MISSING
from translations._cobol import indexed, num, open_abend, records, trunc

MID = "CBTRN03C"
W = 133
DASHES = "-" * W
HEADER_1 = ("Transaction ID".ljust(17) + "Account ID".ljust(12) + "Transaction Type".ljust(19)
            + "Tran Category".ljust(35) + "Tran Source".ljust(14) + " " + "        Amount".ljust(16))
OPENS = [("TRANFILE", 350, "ERROR OPENING TRANFILE"), ("TRANREPT", 0, "ERROR OPENING REPTFILE"),
         ("CARDXREF", 50, "ERROR OPENING CROSS REF FILE"), ("TRANTYPE", 60, "ERROR OPENING TRANSACTION TYPE FILE"),
         ("TRANCATG", 60, "ERROR OPENING TRANSACTION CATG FILE"), ("DATEPARM", 80, "ERROR OPENING DATE PARM FILE")]


# TRACE: COBOL L293-L304 (1110-WRITE-PAGE-TOTALS), L306-L316 (1120-WRITE-ACCOUNT-TOTALS), L318-L322 (1110-WRITE-GRAND-TOTALS)
# TRACE: COBOL L361-L374 (1120-WRITE-DETAIL)
def edited(value: Decimal, sign: str) -> str:
    """PIC -ZZZ,ZZZ,ZZZ.ZZ (sign "-") or +ZZZ,ZZZ,ZZZ.ZZ (sign "+"): 15 characters, all spaces for zero."""
    cents = int(abs(value) * 100) % 10 ** 11
    if cents == 0:
        return " " * 15
    lead = ("-" if value < 0 else " ") if sign == "-" else ("-" if value < 0 else "+")
    body = f"{cents // 100:011,d}"[-11:] + f".{cents % 100:02d}"
    i = 0
    while i < 11 and body[i] in "0,":
        i += 1
    return lead + " " * i + body[i:]


def shown(value: Decimal) -> str:  # DISPLAY of a PIC S9(9)V99 field
    return f"{int(abs(value) * 100):011d}{'-' if value < 0 else '+'}"


def total(so_far: Decimal, amount: Decimal) -> Decimal:  # each total is PIC S9(9)V99: higher digits are lost
    return trunc(so_far + amount, 11, 2)


# TRACE: COBOL L173-L178 (PROCEDURE DIVISION)
def in_range(date: str, start: str, end: str) -> bool:
    return start <= date <= end


def line(text: str) -> str:
    return text.ljust(W)[:W]


def run(files: dict) -> dict:
    out = [f"START OF EXECUTION OF PROGRAM {MID}"]
    got, rep = {}, None
    # TRACE: COBOL L376-L392 (0000-TRANFILE-OPEN), L394-L410 (0100-REPTFILE-OPEN), L412-L428 (0200-CARDXREF-OPEN)
    # TRACE: COBOL L430-L446 (0300-TRANTYPE-OPEN), L448-L464 (0400-TRANCATG-OPEN), L466-L482 (0500-DATEPARM-OPEN)
    for key, reclen, msg in OPENS:
        if (files or {}).get(key) == MISSING:
            res = open_abend(MID, msg, "30" if key == "TRANREPT" else "35")
            return {**res, **({"TRANREPT": []} if rep is not None else {})}
        if key == "TRANREPT":
            rep = []
        else:
            got[key] = records(MID, key, files, reclen)
    xref, types, cats = indexed(got["CARDXREF"], 16), indexed(got["TRANTYPE"], 2), indexed(got["TRANCATG"], 6)
    # TRACE: COBOL L220-L243 (0550-DATEPARM-READ)
    if not got["DATEPARM"]:
        out.append(f"END OF EXECUTION OF PROGRAM {MID}")
        return {"rc": 0, "stdout": "\n".join(out), "TRANREPT": rep}
    start, end = got["DATEPARM"][0][:10], got["DATEPARM"][0][11:21]
    out.append(f"Reporting from {start} to {end}")
    first, counter, page, account, grand, card = True, 0, Decimal(0), Decimal(0), Decimal(0), " " * 16
    xrec, trans = " " * 50, iter(got["TRANFILE"])
    tran = " " * 350

    # TRACE: COBOL L343-L359 (1111-WRITE-REPORT-REC)
    def write(text):
        nonlocal counter
        rep.append(line(text))
        counter += 1

    def abend(message, status):
        return {"rc": 16, "TRANREPT": rep, "stdout": "\n".join(
            out + [message, f"FILE STATUS IS: NNNN00{status}", "ABENDING PROGRAM", "CEE3ABD: ABEND CODE +000000999"])}

    # TRACE: COBOL L170-L206 (PROCEDURE DIVISION), L248-L272 (1000-TRANFILE-GET-NEXT)
    while True:
        nxt = next(trans, None)
        eof = nxt is None
        if not eof:
            tran = nxt
        if not in_range(tran[304:314], start, end):
            break  # NEXT SENTENCE: past the end of the loop
        amt = num(tran, 132, 11, 2, True) if tran[132:143].strip() else Decimal(0)
        # TRACE: COBOL L197-L204 (PROCEDURE DIVISION), L318-L322 (1110-WRITE-GRAND-TOTALS)
        if eof:
            out += [f"TRAN-AMT {shown(amt)}", f"WS-PAGE-TOTAL{shown(page)}"]
            page = total(page, amt)
            account = total(account, amt)
            rep.append(line("Page Total".ljust(11) + "." * 86 + edited(page, "+")))
            grand = total(grand, page)
            rep += [DASHES, line("Grand Total".ljust(11) + "." * 86 + edited(grand, "+"))]
            break
        # TRACE: COBOL L179-L188 (PROCEDURE DIVISION)
        out.append(tran)
        if tran[262:278] != card:
            if not first:
                # TRACE: COBOL L306-L316 (1120-WRITE-ACCOUNT-TOTALS)
                write("Account Total".ljust(13) + "." * 84 + edited(account, "+"))
                write(DASHES)
                account = Decimal(0)
            card = tran[262:278]
            # TRACE: COBOL L484-L492 (1500-A-LOOKUP-XREF)
            if card not in xref:
                return abend(f"INVALID CARD NUMBER : {card}", "23")
            xrec = xref[card]
        # TRACE: COBOL L494-L502 (1500-B-LOOKUP-TRANTYPE)
        if tran[16:18] not in types:
            return abend(f"INVALID TRANSACTION TYPE : {tran[16:18]}", "23")
        # TRACE: COBOL L504-L512 (1500-C-LOOKUP-TRANCATG)
        if tran[16:22] not in cats:
            return abend(f"INVALID TRAN CATG KEY : {tran[16:22]}", "23")
        # TRACE: COBOL L324-L341 (1120-WRITE-HEADERS), L274-L290 (1100-WRITE-TRANSACTION-REPORT)
        if first:
            first = False
            write("DALYREPT".ljust(38) + "Daily Transaction Report".ljust(41) + "Date Range: " + start + " to " + end)
            write("")
            write(HEADER_1)
            write(DASHES)
        # TRACE: COBOL L293-L304 (1110-WRITE-PAGE-TOTALS), L282-L285 (1100-WRITE-TRANSACTION-REPORT)
        if counter % 20 == 0:
            write("Page Total".ljust(11) + "." * 86 + edited(page, "+"))
            grand = total(grand, page)
            page = Decimal(0)
            write(DASHES)
            write("DALYREPT".ljust(38) + "Daily Transaction Report".ljust(41) + "Date Range: " + start + " to " + end)
            write("")
            write(HEADER_1)
            write(DASHES)
        page = total(page, amt)
        account = total(account, amt)
        write(tran[0:16] + " " + xrec[25:36] + " " + tran[16:18] + "-" + types[tran[16:18]][2:17] + " "
              + tran[18:22] + "-" + cats[tran[16:22]][6:35] + " " + tran[22:32] + "    " + edited(amt, "-") + "  ")
    out.append(f"END OF EXECUTION OF PROGRAM {MID}")
    return {"rc": 0, "stdout": "\n".join(out), "TRANREPT": rep}
