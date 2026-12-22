"""Buggy translation of CBIMPORT: records of an unknown type are counted but never written to ERROUT,
so the error log stays empty. Only an input with an unknown record type shows it."""
from translations import cbimport


def run(files: dict) -> dict:
    res = cbimport.run(files)
    if "ERROUT" in res:
        res["ERROUT"] = []  # BUG
    return res
