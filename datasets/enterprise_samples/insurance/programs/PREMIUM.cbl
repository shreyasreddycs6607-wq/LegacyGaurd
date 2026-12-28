       IDENTIFICATION DIVISION.
       PROGRAM-ID. PREMIUM.
      * Fictional demonstration program. Not a real company's rules.
      * Yearly premium. Reads risk category and number of previous
      * claims, one per line.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
           COPY CUSTOMER.
           COPY INSCONST.
       01  IN-CLAIMS                   PIC X(15).
       01  RISK-FACTOR                 PIC 9V99.
       01  PRM-AMT                     PIC S9(7)V99.
       01  RESULT-STATUS               PIC X(16).
       01  SHOWN-AMOUNT                PIC -(8)9.99.
       PROCEDURE DIVISION.
       0000-MAIN.
           ACCEPT RISK-CATEGORY
           ACCEPT IN-CLAIMS
           COMPUTE PREVIOUS-CLAIMS = FUNCTION NUMVAL(IN-CLAIMS)
           MOVE "OK" TO RESULT-STATUS
           PERFORM 1000-SET-FACTOR
           PERFORM 2000-CALCULATE
           MOVE PRM-AMT TO SHOWN-AMOUNT
           DISPLAY "STATUS: " RESULT-STATUS
           DISPLAY "PREMIUM: " SHOWN-AMOUNT
           GOBACK.
       1000-SET-FACTOR.
           EVALUATE RISK-CATEGORY
               WHEN "L"
                   MOVE 1 TO RISK-FACTOR
               WHEN "M"
                   MOVE MEDIUM-RISK-FACTOR TO RISK-FACTOR
               WHEN "H"
                   MOVE HIGH-RISK-FACTOR TO RISK-FACTOR
               WHEN OTHER
                   MOVE 0 TO RISK-FACTOR
                   MOVE "RISK-INVALID" TO RESULT-STATUS
           END-EVALUATE.
       2000-CALCULATE.
           COMPUTE PRM-AMT ROUNDED = BASE-PREMIUM * RISK-FACTOR
           IF PREVIOUS-CLAIMS = 0
               COMPUTE PRM-AMT ROUNDED =
                   PRM-AMT * (1 - NO-CLAIM-DISCOUNT)
           END-IF.
