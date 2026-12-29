       IDENTIFICATION DIVISION.
       PROGRAM-ID. PREMCALC.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT POL-FILE ASSIGN TO POLFILE
               ORGANIZATION IS SEQUENTIAL.
           SELECT OUT-FILE ASSIGN TO QUOTEOUT
               ORGANIZATION IS SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  POL-FILE.
       01  POL-REC.
           05 POL-ID          PIC 9(5).
           05 POL-AGE         PIC 9(3).
           05 POL-COVER       PIC 9(7)V99.
           05 POL-CLAIM       PIC 9(7)V99.
           05 POL-CLAIMS      PIC 9(2).
       FD  OUT-FILE.
       01  OUT-REC            PIC X(40).
       WORKING-STORAGE SECTION.
       01  WS-EOF             PIC X VALUE 'N'.
       01  WS-QUOTE.
           05 WS-ID           PIC 9(5).
           05 WS-PREMIUM      PIC 9(7)V99.
           05 WS-PAYOUT       PIC 9(7)V99.
           05 WS-AVERAGE      PIC 9(7)V99.
           05 WS-DECISION     PIC X(8).
       01  WS-DEDUCTIBLE      PIC 9(5)V99 VALUE 500.00.
       01  WS-FEE             PIC 9(3)V99 VALUE 12.34.
       01  WS-RATE            PIC V9(4) VALUE .0175.
       01  WS-LOAD            PIC 9V99.
       01  WS-BASE            PIC 9(7)V99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT POL-FILE OUTPUT OUT-FILE
           PERFORM UNTIL WS-EOF = 'Y'
               READ POL-FILE
                   AT END MOVE 'Y' TO WS-EOF
                   NOT AT END PERFORM QUOTE-PARA
               END-READ
           END-PERFORM
           CLOSE POL-FILE OUT-FILE
           GOBACK.
       QUOTE-PARA.
           MOVE POL-ID TO WS-ID
           MOVE 1.00 TO WS-LOAD
           IF POL-AGE > 65 OR POL-AGE < 25
               MOVE 1.35 TO WS-LOAD
           END-IF
           MULTIPLY POL-COVER BY WS-RATE GIVING WS-BASE ROUNDED
           MULTIPLY WS-LOAD BY WS-BASE
           ADD WS-BASE TO WS-FEE GIVING WS-PREMIUM
           IF POL-CLAIM > WS-DEDUCTIBLE AND POL-CLAIM <= POL-COVER
               SUBTRACT WS-DEDUCTIBLE FROM POL-CLAIM GIVING WS-PAYOUT
               MOVE 'APPROVED' TO WS-DECISION
           ELSE
               MOVE 0 TO WS-PAYOUT
               MOVE 'REJECTED' TO WS-DECISION
           END-IF
           DIVIDE POL-CLAIM BY POL-CLAIMS GIVING WS-AVERAGE ROUNDED
           WRITE OUT-REC FROM WS-QUOTE.
