       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOADCARD.
      *> Loads line-sequential text into indexed CARDFILE (key=16-char card num).
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CARD-IN  ASSIGN TO CARDIN  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT CARD-OUT ASSIGN TO CARDFILE
                  ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
                  RECORD KEY IS CO-KEY FILE STATUS IS WS-ST.
       DATA DIVISION.
       FILE SECTION.
       FD CARD-IN.
       01 CI-REC PIC X(150).
       FD CARD-OUT.
       01 CO-REC.
          05 CO-KEY PIC X(16).
          05 FILLER PIC X(134).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT CARD-IN OUTPUT CARD-OUT
           PERFORM UNTIL WS-EOF = 'Y'
              READ CARD-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE CO-REC FROM CI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADCARD SKIP ' WS-ST ' ' CI-REC(1:16)
                    END-IF
              END-READ
           END-PERFORM
           CLOSE CARD-IN CARD-OUT
           STOP RUN.
