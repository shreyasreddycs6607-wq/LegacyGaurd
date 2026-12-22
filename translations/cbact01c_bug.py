"""Buggy translation of CBACT01C: it "tidies" the legacy quirk and writes the account's own cycle debit
when it is not zero, instead of the value left over from the previous record. Only inputs with a non-zero
debit show the difference."""
from translations import cbact01c
from translations._cobol import num, pack


def run(files: dict) -> dict:
    res = cbact01c.run(files)
    if res["rc"] or not res.get("OUTFILE"):
        return res
    accts = cbact01c.indexed(cbact01c.records(cbact01c.MID, "ACCTFILE", files, 300), 11).values()
    res["OUTFILE"] = [o[:90] + (pack(num(r, 90, 12, 2, True), "SCOMP3", 7, 2) if num(r, 90, 12, 2, True) else o[90:97]) + o[97:]  # BUG
                      for o, r in zip(res["OUTFILE"], accts)]
    return res
