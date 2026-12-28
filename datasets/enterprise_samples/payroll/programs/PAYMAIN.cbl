       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYMAIN.
      * Fictional demonstration program. Not a real company's rules.
      * Entry program of the payroll. Service N works out the net pay
      * from basic, allowances, overtime, bonus and deductions. Reads
      * a service code, then the lines of that service.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY EMPLOYEE.
           COPY SALARYREC.
           COPY DEDUCTION.
       01  SERVICE-CODE                PIC X.
       01  IN-BASIC                    PIC X(15).
       01  IN-ALLOWANCES               PIC X(15).
       01  IN-OVERTIME                 PIC X(15).
       01  IN-BONUS                    PIC X(15).
       01  IN-DEDUCTIONS               PIC X(15).
       01  ALLOWANCES                  PIC S9(7)V99.
       01  NET-STATUS                  PIC X(16).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT SERVICE-CODE
           EVALUATE SERVICE-CODE
               WHEN "S"
                   CALL "SALARY"
               WHEN "O"
                   CALL "OVERTIME"
               WHEN "B"
                   CALL "BONUS"
               WHEN "L"
                   CALL "LEAVE"
               WHEN "D"
                   CALL "DEDUCT"
               WHEN "N"
                   PERFORM 1000-NET-PAY
               WHEN OTHER
                   DISPLAY "STATUS: UNKNOWN-SERVICE"
           END-EVALUATE
           GOBACK.
       1000-NET-PAY.
           ACCEPT IN-BASIC
           ACCEPT IN-ALLOWANCES
           ACCEPT IN-OVERTIME
           ACCEPT IN-BONUS
           ACCEPT IN-DEDUCTIONS
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-BASIC)
           COMPUTE ALLOWANCES = FUNCTION NUMVAL(IN-ALLOWANCES)
           COMPUTE OVERTIME-AMOUNT = FUNCTION NUMVAL(IN-OVERTIME)
           COMPUTE BONUS-AMOUNT = FUNCTION NUMVAL(IN-BONUS)
           COMPUTE TOTAL-DEDUCTIONS = FUNCTION NUMVAL(IN-DEDUCTIONS)
           COMPUTE GROSS-SALARY = BASIC-SALARY + ALLOWANCES
               + OVERTIME-AMOUNT + BONUS-AMOUNT
           COMPUTE NET-SALARY = GROSS-SALARY - TOTAL-DEDUCTIONS
           IF NET-SALARY < 0
               MOVE "MANUAL-REVIEW" TO NET-STATUS
           ELSE
               MOVE "PAID" TO NET-STATUS
           END-IF
           DISPLAY "STATUS: " NET-STATUS
           MOVE GROSS-SALARY TO SHOWN-AMOUNT
           DISPLAY "GROSS: " SHOWN-AMOUNT
           MOVE NET-SALARY TO SHOWN-AMOUNT
           DISPLAY "NET: " SHOWN-AMOUNT.
