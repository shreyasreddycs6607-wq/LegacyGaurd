"""Python translation of CSUTLDTC (date validation) together with its test driver DRVDTC and the CEEDAYS
stand-in it calls (runner/harness/CEEDAYS.c). One RESULTS record per CALLS record (date 10 + format 10).
Keeps the original's quirk: TstDate shows the 2-byte length prefix and only 8 characters of the date."""
from runner.paths import MISSING
from translations._cobol import records

MDAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
RESULT = {0: "Date is valid", 2507: "Insufficient", 2508: "Datevalue error", 2513: "Unsupp. Range",
          2517: "Invalid month", 2518: "Bad Pic String", 2520: "Nonnumeric data"}


def leap(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or y % 400 == 0


def _civil(y, m, d):  # days since 1970-01-01, as in CEEDAYS.c
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def ceedays(date: str, pic: str) -> int:
    """The feedback message number: 0 when the date is valid."""
    d, p = date.rstrip(" \0"), pic.rstrip(" \0")
    if not p:
        return 2518
    if len(d) < len(p):
        return 2507
    f = {}
    i = 0
    while i < len(p):
        for tok, key in (("YYYY", "y"), ("DDD", "ddd"), ("YY", "yy"), ("MM", "m"), ("DD", "dd")):
            if p.startswith(tok, i):
                break
        else:
            if p[i].isascii() and p[i].isalpha():
                return 2518
            i += 1
            continue
        part = d[i:i + len(tok)]
        if not (part.isascii() and part.isdigit()):
            return 2520
        v = int(part)
        if key == "yy":
            key, v = "y", v + (2000 if v < 50 else 1900)
        f[key] = v
        i += len(tok)
    y, m, dd, ddd = f.get("y"), f.get("m"), f.get("dd"), f.get("ddd")
    if y is None or (m is None and ddd is None) or (m is not None and dd is None):
        return 2518
    if ddd is not None:
        if not 1 <= ddd <= 365 + leap(y):
            return 2508
        out = _civil(y, 1, 1) + ddd - 1
    else:
        if not 1 <= m <= 12:
            return 2517
        if not 1 <= dd <= MDAYS[m - 1] + (m == 2 and leap(y)):
            return 2508
        out = _civil(y, m, dd)
    if out - _civil(1582, 10, 14) < 1:
        return 2513
    return 0


# TRACE: COBOL L103-L151 (A000-MAIN), L88-L102 (PROCEDURE DIVISION)
def run(files: dict) -> dict:
    calls = records("CSUTLDTC", "CALLS", files, 20)
    if calls == MISSING:
        return {"rc": 12, "stdout": "DRVDTC: CANNOT OPEN CALLS, STATUS 35", "RESULTS": []}
    out, results = [], []
    for c in calls:
        date, fmt = c[:10], c[10:20]
        msg = ceedays(date, fmt)
        sev = 3 if msg else 0
        rec = (f"{sev:04d}Mesg Code: {msg:04d} {RESULT.get(msg, 'Date is invalid'):<15} TstDate: "
               f"\x00\n{date[:8]} Mask used:{fmt} " + " " * 3)
        results.append(rec)
        out.append(f"CSUTLDTC RC +{sev:09d}: {rec}")
    return {"rc": 0, "stdout": "\n".join(out), "RESULTS": results}
