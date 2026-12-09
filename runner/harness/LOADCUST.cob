       IDENTIFICATION DIVISION.
       PROGRAM-ID. LOADCUST.
      *> Loads line-sequential text into indexed CUSTFILE (key=9-char cust ID).
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT CUST-IN  ASSIGN TO CUSTIN  ORGANIZATION IS LINE SEQUENTIAL.
           SELECT CUST-OUT ASSIGN TO CUSTFILE
                  ORGANIZATION IS INDEXED ACCESS MODE IS RANDOM
                  RECORD KEY IS CU-KEY FILE STATUS IS WS-ST.
       DATA DIVISION.
       FILE SECTION.
       FD CUST-IN.
       01 UI-REC PIC X(500).
       FD CUST-OUT.
       01 CU-REC.
          05 CU-KEY PIC X(09).
          05 FILLER PIC X(491).
       WORKING-STORAGE SECTION.
       01 WS-ST  PIC XX.
       01 WS-EOF PIC X VALUE 'N'.
       PROCEDURE DIVISION.
           OPEN INPUT CUST-IN OUTPUT CUST-OUT
           PERFORM UNTIL WS-EOF = 'Y'
              READ CUST-IN
                 AT END MOVE 'Y' TO WS-EOF
                 NOT AT END
                    WRITE CU-REC FROM UI-REC
                    IF WS-ST NOT = '00'
                       DISPLAY 'LOADCUST SKIP ' WS-ST ' ' UI-REC(1:9)
                    END-IF
              END-READ
           END-PERFORM
           CLOSE CUST-IN CUST-OUT
           STOP RUN.
