       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYCALC.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT EMP-FILE ASSIGN TO EMPFILE
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS EMP-STATUS.
           SELECT PAY-FILE ASSIGN TO PAYFILE
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS PAY-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD  EMP-FILE.
       01  EMP-REC.
           05 EMP-ID          PIC 9(5).
           05 EMP-BASIC       PIC 9(7)V99.
           05 EMP-OT-HOURS    PIC 9(3).
           05 EMP-TAX-RATE    PIC 9(2)V99.
       FD  PAY-FILE.
       01  PAY-REC.
           05 PAY-ID          PIC 9(5).
           05 PAY-GROSS       PIC 9(7)V99.
           05 PAY-TAX         PIC 9(7)V99.
           05 PAY-NET         PIC 9(7)V99.
           05 PAY-BAND        PIC X(6).
       WORKING-STORAGE SECTION.
       01  EMP-STATUS         PIC XX.
       01  PAY-STATUS         PIC XX.
       01  WS-EOF             PIC X VALUE 'N'.
       01  WS-OT-RATE         PIC 9(3)V99 VALUE 150.75.
       01  WS-GROSS           PIC 9(7)V99.
       01  WS-TAX             PIC 9(7)V99.
       01  WS-COUNT           PIC 9(3) VALUE 0.
       PROCEDURE DIVISION.
       0000-MAIN.
           OPEN INPUT EMP-FILE
           OPEN OUTPUT PAY-FILE
           PERFORM 1000-READ
           PERFORM 2000-PROCESS UNTIL WS-EOF = 'Y'
           DISPLAY 'EMPLOYEES PAID: ' WS-COUNT
           CLOSE EMP-FILE PAY-FILE
           STOP RUN.
       1000-READ.
           READ EMP-FILE
               AT END MOVE 'Y' TO WS-EOF
           END-READ.
       2000-PROCESS.
           IF EMP-OT-HOURS > 60
               MOVE 60 TO EMP-OT-HOURS
           END-IF
           COMPUTE WS-GROSS = EMP-BASIC + EMP-OT-HOURS * WS-OT-RATE
           COMPUTE WS-TAX = WS-GROSS * EMP-TAX-RATE / 100
           EVALUATE TRUE
               WHEN WS-GROSS >= 100000
                   MOVE 'HIGH' TO PAY-BAND
               WHEN WS-GROSS >= 30000
                   MOVE 'MIDDLE' TO PAY-BAND
               WHEN OTHER
                   MOVE 'LOW' TO PAY-BAND
           END-EVALUATE
           MOVE EMP-ID TO PAY-ID
           MOVE WS-GROSS TO PAY-GROSS
           MOVE WS-TAX TO PAY-TAX
           SUBTRACT WS-TAX FROM WS-GROSS GIVING PAY-NET
           ADD 1 TO WS-COUNT
           WRITE PAY-REC
           PERFORM 1000-READ.
