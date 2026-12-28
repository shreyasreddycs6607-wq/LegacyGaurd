       IDENTIFICATION DIVISION.
       PROGRAM-ID. OVERTIME.
      * Fictional demonstration program. Not a real company's rules.
      * Pay for extra hours. Reads basic salary, working days and
      * overtime hours, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY SALARYREC.
           COPY ATTENDANCE.
           COPY PAYCONST.
       01  IN-SALARY                   PIC X(15).
       01  IN-DAYS                     PIC X(15).
       01  IN-HOURS                    PIC X(15).
       01  OT-STATUS                   PIC X(16).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT IN-SALARY
           ACCEPT IN-DAYS
           ACCEPT IN-HOURS
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-SALARY)
           COMPUTE WORKING-DAYS = FUNCTION NUMVAL(IN-DAYS)
           COMPUTE OVERTIME-HOURS = FUNCTION NUMVAL(IN-HOURS)
           MOVE 0 TO OVERTIME-AMOUNT
           PERFORM 1000-CHECK-HOURS
           MOVE OVERTIME-AMOUNT TO SHOWN-AMOUNT
           DISPLAY "STATUS: " OT-STATUS
           DISPLAY "OVERTIME: " SHOWN-AMOUNT
           GOBACK.
       1000-CHECK-HOURS.
           IF WORKING-DAYS = 0
               MOVE "DAYS-INVALID" TO OT-STATUS
           ELSE
               IF OVERTIME-HOURS < 0
                   MOVE "HOURS-INVALID" TO OT-STATUS
               ELSE
                   IF OVERTIME-HOURS > MAX-OVERTIME-HOURS
                       MOVE "MANUAL-REVIEW" TO OT-STATUS
                   ELSE
                       PERFORM 2000-PAY-HOURS
                   END-IF
               END-IF
           END-IF.
       2000-PAY-HOURS.
           COMPUTE OVERTIME-AMOUNT ROUNDED =
               BASIC-SALARY * OVERTIME-HOURS * OVERTIME-MULTIPLIER
               / (WORKING-DAYS * HOURS-PER-DAY)
           MOVE "PAID" TO OT-STATUS.
