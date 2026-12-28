       IDENTIFICATION DIVISION.
       PROGRAM-ID. SALARY.
      * Fictional demonstration program. Not a real company's rules.
      * Basic pay and allowances. Reads employee type, status, basic
      * salary, working days and days present, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY EMPLOYEE.
           COPY SALARYREC.
           COPY ATTENDANCE.
           COPY PAYCONST.
       01  IN-SALARY                   PIC X(15).
       01  IN-DAYS                     PIC X(15).
       01  IN-PRESENT                  PIC X(15).
       01  PAY-STATUS                  PIC X(18).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-READ-EMPLOYEE
           PERFORM 2000-CHECK-EMPLOYEE
           PERFORM 4000-SHOW-PAY
           GOBACK.
       1000-READ-EMPLOYEE.
           ACCEPT EMPLOYEE-TYPE
           ACCEPT EMPLOYEE-STATUS
           ACCEPT IN-SALARY
           ACCEPT IN-DAYS
           ACCEPT IN-PRESENT
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-SALARY)
           COMPUTE WORKING-DAYS = FUNCTION NUMVAL(IN-DAYS)
           COMPUTE DAYS-PRESENT = FUNCTION NUMVAL(IN-PRESENT)
           MOVE 0 TO HOUSE-ALLOWANCE TRAVEL-ALLOWANCE GROSS-SALARY.
       2000-CHECK-EMPLOYEE.
           IF EMPLOYEE-STATUS NOT = "A"
               MOVE "NOT-ACTIVE" TO PAY-STATUS
           ELSE
               IF BASIC-SALARY <= 0
                   MOVE "SALARY-INVALID" TO PAY-STATUS
               ELSE
                   IF WORKING-DAYS = 0
                       MOVE "DAYS-INVALID" TO PAY-STATUS
                   ELSE
                       IF DAYS-PRESENT > WORKING-DAYS
                           MOVE "ATTENDANCE-INVALID" TO PAY-STATUS
                       ELSE
                           PERFORM 3000-ADD-ALLOWANCES
                           MOVE "PAID" TO PAY-STATUS
                       END-IF
                   END-IF
               END-IF
           END-IF.
       3000-ADD-ALLOWANCES.
           IF EMPLOYEE-TYPE = "P"
               COMPUTE HOUSE-ALLOWANCE ROUNDED =
                   BASIC-SALARY * HOUSE-ALLOWANCE-RATE
               MOVE TRAVEL-ALLOWANCE-AMOUNT TO TRAVEL-ALLOWANCE
           END-IF
           COMPUTE GROSS-SALARY =
               BASIC-SALARY + HOUSE-ALLOWANCE + TRAVEL-ALLOWANCE.
       4000-SHOW-PAY.
           DISPLAY "STATUS: " PAY-STATUS
           MOVE HOUSE-ALLOWANCE TO SHOWN-AMOUNT
           DISPLAY "HOUSE: " SHOWN-AMOUNT
           MOVE TRAVEL-ALLOWANCE TO SHOWN-AMOUNT
           DISPLAY "TRAVEL: " SHOWN-AMOUNT
           MOVE GROSS-SALARY TO SHOWN-AMOUNT
           DISPLAY "GROSS: " SHOWN-AMOUNT.
