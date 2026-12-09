       IDENTIFICATION DIVISION.
       PROGRAM-ID. UNLOADSIMPLE.
      *> Reads an indexed file specified by DD_IDXFILE (env) and writes
      *> each record as a line to DD_TXTOUT. Used for CBACT01C output.
      *> This is a generic unloader for any indexed file with 300-byte records.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IDX-FILE ASSIGN TO IDXFILE
                  ORGANIZATION IS INDEXED ACCESS MODE IS SEQUENTIAL
                  RECORD KEY IS IF-KEY FILE STATUS IS WS-ST.
           SELECT TXT-FILE ASSIGN TO TXTOUT
                  ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD IDX-FILE.
       01 IF-REC.
          05 IF-KEY PIC X(11).
          05 FILLER PIC X(289).
       FD TXT-FILE.
       01 TF-REC PIC X(300).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT IDX-FILE OUTPUT TXT-FILE
           PERFORM UNTIL WS-EOF = 'Y'
              READ IDX-FILE NEXT
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END WRITE TF-REC FROM IF-REC
              END-READ
           END-PERFORM
           CLOSE IDX-FILE TXT-FILE
           STOP RUN.
