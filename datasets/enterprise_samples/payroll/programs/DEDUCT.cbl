       IDENTIFICATION DIVISION.
       PROGRAM-ID. DEDUCT.
      * Fictional demonstration program. Not a real company's rules.
      * Deductions of one period. Reads employee type, basic salary
      * and the deduction for unpaid leave, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY EMPLOYEE.
           COPY SALARYREC.
           COPY DEDUCTION.
           COPY PAYCONST.
       01  IN-SALARY                   PIC X(15).
       01  IN-UNPAID                   PIC X(15).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT EMPLOYEE-TYPE
           ACCEPT IN-SALARY
           ACCEPT IN-UNPAID
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-SALARY)
           COMPUTE UNPAID-LEAVE-DEDUCTION = FUNCTION NUMVAL(IN-UNPAID)
           MOVE 0 TO RETIREMENT-DEDUCTION INSURANCE-DEDUCTION
           PERFORM 1000-ADD-SCHEMES
           COMPUTE TOTAL-DEDUCTIONS = RETIREMENT-DEDUCTION
               + INSURANCE-DEDUCTION + UNPAID-LEAVE-DEDUCTION
           MOVE RETIREMENT-DEDUCTION TO SHOWN-AMOUNT
           DISPLAY "RETIREMENT: " SHOWN-AMOUNT
           MOVE INSURANCE-DEDUCTION TO SHOWN-AMOUNT
           DISPLAY "INSURANCE: " SHOWN-AMOUNT
           MOVE TOTAL-DEDUCTIONS TO SHOWN-AMOUNT
           DISPLAY "TOTAL: " SHOWN-AMOUNT
           GOBACK.
       1000-ADD-SCHEMES.
           IF EMPLOYEE-TYPE = "P"
               COMPUTE RETIREMENT-DEDUCTION ROUNDED =
                   BASIC-SALARY * RETIREMENT-RATE
               MOVE INSURANCE-AMOUNT TO INSURANCE-DEDUCTION
           END-IF.
