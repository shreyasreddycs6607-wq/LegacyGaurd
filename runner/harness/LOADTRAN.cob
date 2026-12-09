       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOADTRAN.
      *> Loads line-sequential daily transaction text into indexed TRANFILE.
      *> Key = first 16 bytes (TRAN-ID). Used by CBTRN01C, CBTRN02C.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TRAN-IN  ASSIGN TO TRANIN   ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TRAN-OUT ASSIGN TO TRANFILE
                  ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
                  RECORD KEY IS TR-KEY FILE STATUS IS WS-ST.
       DATA DIVISION.
       FILE SECTION.
       FD TRAN-IN.
       01 TRI-REC PIC X(350).
       FD TRAN-OUT.
       01 TR-REC.
          05 TR-KEY PIC X(16).
          05 FILLER PIC X(334).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT TRAN-IN OUTPUT TRAN-OUT
           PERFORM UNTIL WS-EOF = 'Y'
              READ TRAN-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE TR-REC FROM TRI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADTRAN SKIP ' WS-ST ' ' TRI-REC(1:16)
                    END-IF
              END-READ
           END-PERFORM
           CLOSE TRAN-IN TRAN-OUT
           STOP RUN.
