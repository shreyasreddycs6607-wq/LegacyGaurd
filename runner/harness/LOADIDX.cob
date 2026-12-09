       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOADIDX.
      *> Loads line-sequential text (TCATIN, XREFIN, DISCIN, ACCTIN)
      *> into the GnuCOBOL indexed files CBACT04C reads.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TCAT-IN ASSIGN TO TCATIN
                  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT XREF-IN ASSIGN TO XREFIN
                  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT DISC-IN ASSIGN TO DISCIN
                  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT ACCT-IN ASSIGN TO ACCTIN
                  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TCAT-OUT ASSIGN TO TCATBALF
                  ORGANIZATION IS INDEXED
                  ACCESS MODE IS SEQUENTIAL
                  RECORD KEY IS TO-KEY
                  FILE STATUS IS WS-ST.
           SELECT XREF-OUT ASSIGN TO XREFFILE
                  ORGANIZATION IS INDEXED
                  ACCESS MODE IS RANDOM
                  RECORD KEY IS XO-CARD
                  ALTERNATE RECORD KEY IS XO-ACCT
                  FILE STATUS IS WS-ST.
           SELECT DISC-OUT ASSIGN TO DISCGRP
                  ORGANIZATION IS INDEXED
                  ACCESS MODE IS RANDOM
                  RECORD KEY IS DO-KEY
                  FILE STATUS IS WS-ST.
           SELECT ACCT-OUT ASSIGN TO ACCTFILE
                  ORGANIZATION IS INDEXED
                  ACCESS MODE IS RANDOM
                  RECORD KEY IS AO-KEY
                  FILE STATUS IS WS-ST.
       DATA DIVISION.
       FILE SECTION.
       FD TCAT-IN.
       01 TI-REC PIC X(50).
       FD XREF-IN.
       01 XI-REC PIC X(50).
       FD DISC-IN.
       01 DI-REC PIC X(50).
       FD ACCT-IN.
       01 AI-REC PIC X(300).
       FD TCAT-OUT.
       01 TO-REC.
          05 TO-KEY  PIC X(17).
          05 FILLER  PIC X(33).
       FD XREF-OUT.
       01 XO-REC.
          05 XO-CARD PIC X(16).
          05 FILLER  PIC X(09).
          05 XO-ACCT PIC X(11).
          05 FILLER  PIC X(14).
       FD DISC-OUT.
       01 DO-REC.
          05 DO-KEY  PIC X(16).
          05 FILLER  PIC X(34).
       FD ACCT-OUT.
       01 AO-REC.
          05 AO-KEY  PIC X(11).
          05 FILLER  PIC X(289).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X.
       PROCEDURE DIVISION.
           OPEN INPUT TCAT-IN OUTPUT TCAT-OUT
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ TCAT-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE TO-REC FROM TI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADIDX TCATBALF SKIP ' WS-ST ' ' TI-REC
                    END-IF
              END-READ
           END-PERFORM
           CLOSE TCAT-IN TCAT-OUT

           OPEN INPUT XREF-IN OUTPUT XREF-OUT
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ XREF-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE XO-REC FROM XI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADIDX XREFFILE SKIP ' WS-ST ' ' XI-REC
                    END-IF
              END-READ
           END-PERFORM
           CLOSE XREF-IN XREF-OUT

           OPEN INPUT DISC-IN OUTPUT DISC-OUT
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ DISC-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE DO-REC FROM DI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADIDX DISCGRP SKIP ' WS-ST ' ' DI-REC
                    END-IF
              END-READ
           END-PERFORM
           CLOSE DISC-IN DISC-OUT

           OPEN INPUT ACCT-IN OUTPUT ACCT-OUT
           MOVE 'N' TO WS-EOF
           PERFORM UNTIL WS-EOF = 'Y'
              READ ACCT-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE AO-REC FROM AI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADIDX ACCTFILE SKIP ' WS-ST
                    END-IF
              END-READ
           END-PERFORM
           CLOSE ACCT-IN ACCT-OUT
           STOP RUN.
