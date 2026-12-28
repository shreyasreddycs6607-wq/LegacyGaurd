       IDENTIFICATION DIVISION.
       PROGRAM-ID. LEAVE.
      * Fictional demonstration program. Not a real company's rules.
      * Paid and unpaid leave. Reads basic salary, working days and
      * leave days, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY SALARYREC.
           COPY ATTENDANCE.
           COPY DEDUCTION.
           COPY PAYCONST.
       01  IN-SALARY                   PIC X(15).
       01  IN-DAYS                     PIC X(15).
       01  IN-LEAVE                    PIC X(15).
       01  LEAVE-STATUS                PIC X(16).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT IN-SALARY
           ACCEPT IN-DAYS
           ACCEPT IN-LEAVE
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-SALARY)
           COMPUTE WORKING-DAYS = FUNCTION NUMVAL(IN-DAYS)
           COMPUTE LEAVE-DAYS = FUNCTION NUMVAL(IN-LEAVE)
           MOVE 0 TO PAID-LEAVE UNPAID-LEAVE UNPAID-LEAVE-DEDUCTION
           PERFORM 1000-SPLIT-LEAVE
           MOVE UNPAID-LEAVE-DEDUCTION TO SHOWN-AMOUNT
           DISPLAY "STATUS: " LEAVE-STATUS
           DISPLAY "PAID: " PAID-LEAVE
           DISPLAY "UNPAID: " UNPAID-LEAVE
           DISPLAY "DEDUCTION: " SHOWN-AMOUNT
           GOBACK.
       1000-SPLIT-LEAVE.
           IF WORKING-DAYS = 0
               MOVE "DAYS-INVALID" TO LEAVE-STATUS
           ELSE
               MOVE "OK" TO LEAVE-STATUS
               IF LEAVE-DAYS > MAX-PAID-LEAVE
                   MOVE MAX-PAID-LEAVE TO PAID-LEAVE
                   COMPUTE UNPAID-LEAVE = LEAVE-DAYS - MAX-PAID-LEAVE
                   COMPUTE UNPAID-LEAVE-DEDUCTION ROUNDED =
                       BASIC-SALARY * UNPAID-LEAVE / WORKING-DAYS
               ELSE
                   MOVE LEAVE-DAYS TO PAID-LEAVE
               END-IF
           END-IF.
