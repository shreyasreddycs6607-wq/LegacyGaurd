       IDENTIFICATION DIVISION.
       PROGRAM-ID. UNLOADACCT.
      *> Writes the indexed ACCTFILE, in key order, as line-sequential ACCTOUT.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCT-IDX ASSIGN TO ACCTFILE
                  ORGANIZATION IS INDEXED
                  ACCESS MODE IS SEQUENTIAL
                  RECORD KEY IS AX-KEY
                  FILE STATUS IS WS-ST.
           SELECT ACCT-TXT ASSIGN TO ACCTOUT
                  ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD ACCT-IDX.
       01 AX-REC.
          05 AX-KEY PIC X(11).
          05 FILLER PIC X(289).
       FD ACCT-TXT.
       01 AT-REC PIC X(300).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT ACCT-IDX OUTPUT ACCT-TXT
           PERFORM UNTIL WS-EOF = 'Y'
              READ ACCT-IDX NEXT
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END WRITE AT-REC FROM AX-REC
              END-READ
           END-PERFORM
           CLOSE ACCT-IDX ACCT-TXT
           STOP RUN.
