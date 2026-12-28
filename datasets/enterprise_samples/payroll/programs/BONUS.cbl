       IDENTIFICATION DIVISION.
       PROGRAM-ID. BONUS.
      * Fictional demonstration program. Not a real company's rules.
      * Performance bonus. Reads employee type, years of service,
      * rating and basic salary, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY EMPLOYEE.
           COPY SALARYREC.
           COPY PAYCONST.
       01  IN-YEARS                    PIC X(15).
       01  IN-RATING                   PIC X(15).
       01  IN-SALARY                   PIC X(15).
       01  BONUS-STATUS                PIC X(16).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT EMPLOYEE-TYPE
           ACCEPT IN-YEARS
           ACCEPT IN-RATING
           ACCEPT IN-SALARY
           COMPUTE YEARS-OF-SERVICE = FUNCTION NUMVAL(IN-YEARS)
           COMPUTE PERFORMANCE-RATING = FUNCTION NUMVAL(IN-RATING)
           COMPUTE BASIC-SALARY = FUNCTION NUMVAL(IN-SALARY)
           MOVE 0 TO BONUS-AMOUNT
           PERFORM 1000-CHECK-ELIGIBLE
           MOVE BONUS-AMOUNT TO SHOWN-AMOUNT
           DISPLAY "STATUS: " BONUS-STATUS
           DISPLAY "BONUS: " SHOWN-AMOUNT
           GOBACK.
       1000-CHECK-ELIGIBLE.
           IF EMPLOYEE-TYPE = "P"
              AND YEARS-OF-SERVICE >= MIN-BONUS-SERVICE
               MOVE "ELIGIBLE" TO BONUS-STATUS
               EVALUATE PERFORMANCE-RATING
                   WHEN 5
                       COMPUTE BONUS-AMOUNT ROUNDED =
                           BASIC-SALARY * 0.15
                   WHEN 4
                       COMPUTE BONUS-AMOUNT ROUNDED =
                           BASIC-SALARY * 0.10
                   WHEN 3
                       COMPUTE BONUS-AMOUNT ROUNDED =
                           BASIC-SALARY * 0.05
                   WHEN OTHER
                       MOVE 0 TO BONUS-AMOUNT
               END-EVALUATE
           ELSE
               MOVE "NOT-ELIGIBLE" TO BONUS-STATUS
           END-IF.
