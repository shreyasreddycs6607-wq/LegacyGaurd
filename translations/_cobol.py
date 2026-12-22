"""Shared by the translations of CBACT02C, CBACT03C and CBCUS01C: programs that read an indexed file
in key order and DISPLAY every record. Written to match GnuCOBOL's output line for line."""
from runner.paths import MISSING


def records(mid: str, key: str, files: dict, reclen: int):
    """The records the program reads from key (the bundled sample when the test leaves it out), padded."""
    from runner import programs
    recs = (files or {}).get(key)
    if recs is None:
        recs = programs.sample_records(mid, key)
    return recs if recs == MISSING else [r.ljust(reclen)[:reclen] for r in recs]


def indexed(recs: list[str], keylen: int) -> dict[str, str]:
    """An indexed file keeps the first record for each key and reads back in key order."""
    by_key: dict[str, str] = {}
    for r in recs:
        by_key.setdefault(r[:keylen], r)
    return dict(sorted(by_key.items()))


def open_abend(mid: str, message: str, status: str = "35") -> dict:
    """OPEN of a missing input fails with status 35 (an output whose folder is missing: 30), and the
    program abends through CEE3ABD (code 999)."""
    return {"rc": 16, "stdout": "\n".join([f"START OF EXECUTION OF PROGRAM {mid}", message, f"FILE STATUS IS: NNNN00{status}",
                                            "ABENDING PROGRAM", "CEE3ABD: ABEND CODE +000000999"])}


def display_file(mid: str, key: str, reclen: int, keylen: int, files: dict, times: int = 1, show=None) -> dict:
    """times: how often the program DISPLAYs each record. show: turns a record into its displayed line."""
    recs = records(mid, key, files, reclen)
    if recs == MISSING:
        return open_abend(mid, f"ERROR OPENING {key}")
    out = [f"START OF EXECUTION OF PROGRAM {mid}"]
    for r in indexed(recs, keylen).values():
        out += [(show or (lambda x: x))(r)] * times
    out.append(f"END OF EXECUTION OF PROGRAM {mid}")
    return {"rc": 0, "stdout": "\n".join(out)}


def field(layout, name):
    return next(f for f in layout if f.name == name)


def get(rec: str, layout, name: str):
    from runner.codec import decode
    return decode([field(layout, name)], rec)[name]


def trunc(value, length: int, decimals: int):
    """A COBOL result without ON SIZE ERROR keeps only the low-order digits that fit the field."""
    from decimal import Decimal
    scaled = int(abs(Decimal(value)) * 10 ** decimals) % 10 ** length
    return (-1 if value < 0 else 1) * Decimal(scaled).scaleb(-decimals)


def put(rec: str, layout, name: str, value) -> str:
    from runner.codec import encode
    f = field(layout, name)
    return rec[:f.offset] + encode([f], {name: trunc(value, f.length, f.decimals)}) + rec[f.offset + f.length:]
