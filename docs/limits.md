# Limits

What LegacyGuard does not do, or has not been checked for.

- CICS, DB2, IMS and MQ are a stand-in written for the bundled programs, not the IBM products. It keeps their documented
  rules and return codes for the commands those programs use, and has not been compared with a real mainframe.
- ASCII sample data, not EBCDIC binary files.
- GnuCOBOL is not the mainframe runtime.
- The translations are checked on field values that are valid for their PIC. On letters in a numeric field, where a
  mainframe program would normally abend, six of them behave differently from GnuCOBOL.
- Uploaded programs that use CICS, DB2, IMS or MQ do not run yet.
- The 30 online, DB2, IMS and MQ translations follow the COBOL paragraph by paragraph and call the same stand-in as the
  original, so a mistake in the stand-in would not show in parity. They are not idiomatic Python. On some fields that
  hold no valid number, random probes still found moves and comparisons where our Python rules differ from GnuCOBOL.
- We made the translations in other languages too. Those of the interest calculator are by hand. The others are written by
  rule from one source, so they read like COBOL, and a mistake in those rules would be in all seven. Files are read and
  written by LegacyGuard on their behalf.
- `/api/translate` takes one source file in its language's standard library. COBOL can bring copybooks, and works on files or
  on what is typed and printed; the 31 CardDemo programs that use CICS, DB2, IMS or MQ, or run only inside another
  program, are recognised but not converted. Missing files and failing file operations are not part of its tests.
- On unmodified code the pass rate is 100% by construction. The useful numbers are coverage and how many planted bugs the suite catches.
