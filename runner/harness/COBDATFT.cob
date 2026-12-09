       IDENTIFICATION DIVISION.
       PROGRAM-ID. COBDATFT.
      *> Stub for IBM COBDATFT assembler date formatter.
      *> CBACT01C calls this to reformat a date string.
      *> This stub accepts any argument and returns without modifying it,
      *> so CBACT01C's date reformatting becomes a no-op.
       DATA DIVISION.
       LINKAGE SECTION.
       01 LS-DATE-REC PIC X(100).
       PROCEDURE DIVISION USING LS-DATE-REC.
           EXIT PROGRAM.
